"""A hosted copy that can run the agent: the export's function, driven as its host drives it, with a stand-in model."""

import asyncio
import json
import shutil
import subprocess
import sys

import pytest

from test_agent import FakeClient, cite, slots
from traceability import demo_app, demo_export, demo_family, demo_live

QUOTE = "The Full Analysis Set (FAS) includes all randomized participants who received at least one dose of study drug."
POPULATION = "DEMO-001-TABLE-14.2.1:population"


@pytest.fixture
def site(tmp_path):
    """A public copy of the fictional trial, exported with live runs."""
    if shutil.which("gs") is None:
        pytest.skip("Ghostscript is not installed")
    manifest = json.loads((demo_family.ROOT / "data/source-manifest.json").read_text())
    bench = demo_app.Workbench(manifest, None, None, tmp_path / "state", ocr=False, results=False, demonstration=True)
    out = tmp_path / "site"
    return out, demo_export.export(bench, out, approved=set(), live=True), bench


def call(app, query="", method="GET", headers=()):
    """One request to the function, as an ASGI host makes it. Returns the status and the events or the JSON body."""
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(app({"type": "http", "method": method, "query_string": query.encode(), "headers": list(headers)}, receive, send))
    status, body = sent[0]["status"], b"".join(message.get("body", b"") for message in sent[1:]).decode()
    if dict(sent[0]["headers"])[b"content-type"].startswith(b"application/json"):
        return status, json.loads(body)
    blocks = [block for block in body.strip().split("\n\n") if block.startswith("event: ")]
    return status, [(block.split("\n")[0][7:], json.loads(block.split("\n")[1][6:])) for block in blocks]


def run_query(component=POPULATION, family="DEMO-001"):
    return f"family={family}&component={component}"


def test_a_live_copy_holds_the_function_its_code_and_no_key_or_pdf(site, tmp_path):
    out, report, bench = site
    assert report["live_runs"] is True and report["access"] == "public" and report["trials"] == 1
    library = out / "_function"
    assert (out / "api/run.py").is_file() and "make_app" in (out / "api/run.py").read_text()
    # The function imports the same code every run file comes from, copied unchanged, and nothing else of the package.
    assert {"agent", "conflicts", "rubric", "retrieval", "demo_live"} <= set(report["function_modules"])
    assert sorted(path.stem for path in (library / "traceability").iterdir()) == report["function_modules"]
    for name in report["function_modules"]:
        assert (library / "traceability" / f"{name}.py").read_bytes() == (demo_family.ROOT / "traceability" / f"{name}.py").read_bytes()
    assert not {"demo_app", "demo_export", "reviewer_app", "llm_baseline"} & set(report["function_modules"])
    bundle = json.loads((library / "data/live/DEMO-001.json").read_text())
    assert len(bundle["components"]) == 19 and len(bundle["pages"]) == 4 and QUOTE in bundle["pages"][0][2]
    assert set(bundle["characters"]) == set(bundle["sizes"]) == {"1", "2", "3", "4"}
    # No PDF, no reference answer, and no key is part of the copy. The key is set on the host.
    names = [path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()]
    assert not [name for name in names if name.endswith(".pdf") or "reference" in name or "held_out" in name]
    text = "".join(path.read_text(errors="ignore") for path in out.rglob("*") if path.suffix in (".py", ".json", ".js", ".txt", ".html"))
    assert "sk-ant" not in text
    assert (out / "requirements.txt").read_text().split() == ["jsonschema==4.26.0", "anthropic==2.8.0"]
    host = json.loads((out / "vercel.json").read_text())
    assert host["functions"] == {"api/run.py": {"maxDuration": 60}}
    assert host["redirects"] == [{"source": "/_function/(.*)", "destination": "/", "permanent": False}]
    live = json.loads((out / "data/overview.json").read_text())["live"]
    assert live["enabled"] is True and live["static"] is True and live["exhausted"] is False and "token" not in live

    # A copy exported without --live has no function, and a restricted copy can never have one.
    plain = tmp_path / "plain"
    assert demo_export.export(bench, plain, approved=set())["live_runs"] is False
    assert not (plain / "api").exists() and not (plain / "_function").exists() and not (plain / "requirements.txt").exists()
    assert json.loads((plain / "data/overview.json").read_text())["live"]["enabled"] is False
    assert "functions" not in json.loads((plain / "vercel.json").read_text())
    with pytest.raises(ValueError, match="Live runs are for a public copy"):
        demo_export.export(bench, tmp_path / "restricted", access="restricted", live=True)
    # A later export without --live into the same folder takes the function away again.
    assert demo_export.export(bench, out, approved=set())["live_runs"] is False
    assert not (out / "api").exists() and not library.exists()


def test_the_function_runs_the_agent_and_streams_each_step(site):
    out, _, _ = site
    client = FakeClient([cite("supported", [(1, QUOTE)])], slots())
    app = demo_live.make_app(out / "_function", client)
    status, events = call(app, run_query())
    assert status == 200 and [kind for kind, _ in events][-1] == "done"
    steps = [data["type"] for kind, data in events if kind == "step"]
    assert steps[0] == "started" and "model_call" in steps and "answer_accepted" in steps and steps[-1] == "conflict_check"
    done = events[-1][1]
    agent = done["agent"]
    assert agent["assessment"]["status"] == "supported" and agent["assessment"]["evidence"][0]["quote"] == QUOTE
    assert agent["model_calls"] == 2 and len(client.calls) == 2  # the model was called now: nothing is replayed
    assert agent["settings"]["source"] == "demo live run" and agent["settings"]["ran_at"].endswith("Z")
    assert agent["mapping_id"].startswith("live-") and [step["type"] for step in agent["steps"]] == steps
    # The quotation is located on its page for the page image, as fractions of the page.
    boxes = done["located"][f"1|{QUOTE}"]
    assert boxes and all(0 <= value <= 1 for box in boxes for value in box)
    assert done["run"]["estimated_usd"] > 0 and done["run"]["model"] == "claude-opus-5-5"
    # The whole SAP the model was sent is the fictional one from the bundle.
    assert "DEMO-001 Statistical Analysis Plan" in json.dumps(client.calls[0]["messages"][0]["content"])


def test_the_function_refuses_what_it_was_not_exported_for(site):
    out, _, _ = site
    client = FakeClient()
    app = demo_live.make_app(out / "_function", client)
    for query, reason in ((run_query(family="NCT03469934"), "no live runs on this copy"),
                          (run_query(family="../../etc/passwd"), "no live runs on this copy"),
                          (run_query(family=""), "no live runs on this copy"),
                          (run_query(component="DEMO-001-TABLE-14.2.1:nothing"), "Unknown component")):
        status, events = call(app, query)
        assert status == 200 and len(events) == 1 and events[0][0] == "failed" and reason in events[0][1]["error"], query
    assert call(app, run_query(), method="POST") == (405, {"error": "Use GET"})
    # Another site's page cannot start a run from a visitor's browser.
    status, body = call(app, run_query(), headers=[(b"sec-fetch-site", b"cross-site")])
    assert status == 403 and "demo page" in body["error"]
    assert client.calls == []


def test_the_function_keeps_its_limits(site):
    out, _, _ = site
    root = out / "_function"
    answer = lambda: [cite("supported", [(1, QUOTE)])]

    # No key on the host, or live runs switched off there: a plain refusal and no call.
    assert "no API key" in call(demo_live.make_app(root, environ={}), run_query())[1][0][1]["error"]
    off = FakeClient(answer(), slots())
    assert "switched off" in call(demo_live.make_app(root, off, environ={"LIVE_RUNS": "off"}), run_query())[1][0][1]["error"]
    assert off.calls == []

    # One run may not cost more than its limit. The limit is checked before each call, so the second call is refused.
    capped = FakeClient(answer(), slots())
    events = call(demo_live.make_app(root, capped, max_usd_per_run=0.0001), run_query())[1]
    assert events[-1][0] == "failed" and "spending limit for one live run" in events[-1][1]["error"] and len(capped.calls) == 1

    # An instance stops when its own estimated spend reaches its limit, and after its number of runs for the hour.
    spent = FakeClient(answer(), slots(), answer(), slots())
    app = demo_live.make_app(root, spent, max_usd_per_instance=0.001)
    assert call(app, run_query())[1][-1][0] == "done"
    assert "spending limit for live runs" in call(app, run_query())[1][-1][1]["error"] and len(spent.calls) == 2
    hourly = FakeClient(answer(), slots(), answer(), slots())
    app = demo_live.make_app(root, hourly, runs_per_hour=1)
    assert call(app, run_query())[1][-1][0] == "done"
    assert "limit of live runs for the hour" in call(app, run_query())[1][-1][1]["error"] and len(hourly.calls) == 2

    # One run at a time for an instance.
    hosted = demo_live.Hosted(root, FakeClient(answer(), slots()))
    assert hosted.running.acquire(blocking=False)
    with pytest.raises(demo_live.Refused, match="Another live run is in progress"):
        hosted.run("DEMO-001", POPULATION)
    hosted.running.release()

    # A failure inside the run reaches the page as a short message that names no detail of the host.
    broken = FakeClient()  # no answer queued, so the first model call raises
    events = call(demo_live.make_app(root, broken), run_query())[1]
    assert events[-1] == ("failed", {"error": "The run failed: IndexError"})


def test_the_exported_function_imports_only_the_code_beside_it(site, tmp_path):
    """Loaded the way the host loads it, in a fresh process outside the repository."""
    out, _, _ = site
    program = ("import importlib.util, sys\n"
               f"spec = importlib.util.spec_from_file_location('hosted_run', {str(out / 'api/run.py')!r})\n"
               "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)\n"
               "import traceability.demo_live as live, traceability.agent as agent\n"
               "print(callable(module.app)); print(live.__file__); print(agent.__file__)\n")
    result = subprocess.run([sys.executable, "-I", "-c", program], cwd=tmp_path, capture_output=True, text=True, check=True)
    ready, live_file, agent_file = result.stdout.split()
    assert ready == "True" and live_file.startswith(str(out / "_function")) and agent_file.startswith(str(out / "_function"))
