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


def call(app, query="", method="GET", headers=(), body=b""):
    """One request to the function, as an ASGI host makes it. Returns the status and the events, the JSON body, or the text."""
    sent = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(app({"type": "http", "method": method, "query_string": query.encode(), "headers": list(headers)}, receive, send))
    status, body = sent[0]["status"], b"".join(message.get("body", b"") for message in sent[1:]).decode()
    kind = dict(sent[0]["headers"])[b"content-type"]
    if kind.startswith(b"text/csv") or (kind.startswith(b"application/json") and body.startswith("[")):
        return status, body
    if kind.startswith(b"application/json"):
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
    assert len(bundle["components"]) == 19 and len(bundle["pages"]) == 4 and QUOTE in " ".join(bundle["pages"][0][2].split())
    # The function cuts the SAP into the same passages as the local demo, so a saved run's passages are its own.
    hosted = demo_live.Hosted(library, FakeClient())
    own = {passage["passage_id"]: passage["text"] for passage in hosted.trial("DEMO-001")["index"].passages}
    assert own == {passage["passage_id"]: passage["text"] for passage in bench.trial("DEMO-001").index.passages} and len(own) > 4
    assert set(bundle["characters"]) == set(bundle["sizes"]) == {"1", "2", "3", "4"}
    # No PDF, no reference answer, and no key is part of the copy. The key is set on the host.
    names = [path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()]
    assert not [name for name in names if name.endswith(".pdf") or "reference" in name or "held_out" in name]
    text = "".join(path.read_text(errors="ignore") for path in out.rglob("*") if path.suffix in (".py", ".json", ".js", ".txt", ".html"))
    assert "sk-ant" not in text
    assert (out / "requirements.txt").read_text().split() == ["jsonschema==4.26.0", "anthropic==2.8.0", "pypdf==6.17.0"]
    host = json.loads((out / "vercel.json").read_text())
    assert host["functions"] == {"api/run.py": {"maxDuration": 60}}
    assert host["redirects"] == [{"source": "/_function/(.*)", "destination": "/", "permanent": False}]
    live = json.loads((out / "data/overview.json").read_text())["live"]
    assert live["enabled"] is True and live["static"] is True and live["exhausted"] is False and "token" not in live
    assert live["uploads"] is True and live["upload_bytes"] == demo_live.MAX_UPLOAD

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


def post(app, action, payload, kind=b"application/json"):
    return call(app, f"do={action}", "POST", [(b"content-type", kind)], json.dumps(payload).encode())


def proposal_of(row):
    """The agent's proposal for a row, as the page sends it."""
    agent, assessment = row["systems"]["agent"], row["systems"]["agent"]["assessment"]
    return {"component_id": row["component"]["component_id"], "mapping_id": agent["mapping_id"], "candidates": agent["candidates"],
            "assessment": {**{key: assessment[key] for key in ("status", "rationale", "open_questions", "convention_ids")},
                           "evidence": [{"passage_id": item["passage_id"], "quote": item["quote"]} for item in assessment["evidence"]]}}


def test_the_function_checks_a_decision_as_the_local_demo_does_and_keeps_nothing(site):
    out, _, bench = site
    app = demo_live.make_app(out / "_function", FakeClient())
    trial = bench.trial("DEMO-001")
    rows = [row for row in trial.detail()["rows"] if row["systems"]["agent"]["assessment"]["evidence"]]
    proposal, mapping_id = proposal_of(rows[0]), rows[0]["systems"]["agent"]["mapping_id"]
    ask = lambda **changes: post(app, "review", {"family": "DEMO-001", "proposal": proposal, "action": "accept", "note": "", **changes})

    status, answer = ask(note="  looks right  ")
    assert status == 200 and answer == {"review": {"record_type": "review", "component_id": proposal["component_id"],
                                                   "mapping_id": mapping_id, "action": "accept", "note": "looks right"}}
    # A correction may cite a passage the reviewer found by search. Its words must be whole words of that passage.
    shown = {passage["passage_id"] for passage in proposal["candidates"]}
    found = next(passage for passage in trial.index.passages if passage["passage_id"] not in shown and len(passage["text"].split()) > 12)
    quote = " ".join(found["text"].split()[:10])
    correction = {"status": "partially_supported", "rationale": "The population is defined. The table is not named.",
                  "open_questions": ["Which set does this table use?"], "convention_ids": [],
                  "evidence": [*proposal["assessment"]["evidence"], {"passage_id": found["passage_id"], "quote": quote}]}
    status, answer = ask(action="correct", correction=correction, passages=[found])
    assert status == 200 and answer["review"]["action"] == "correct"
    corrected = answer["review"]["corrected_assessment"]
    assert corrected["status"] == "partially_supported" and corrected["evidence"][-1]["quote"] == quote
    # The refusals are the local demo's own, word for word.
    assert ask(action="correct", correction={**correction, "open_questions": []}, passages=[found]) == (
        400, {"error": "Partially supported and needs review require an open question"})
    assert "Quote does not match" in ask(action="correct", correction=correction)[1]["error"]  # the found passage was not sent
    assert ask(action="approve")[1] == {"error": "Unknown review action"}

    # Only this SAP's own text is taken as a passage, and only this copy's components can be reviewed.
    forged = {"passage_id": "DEMO-001-SAP:p1:forged", "page": 1, "text": "The plan says whatever a visitor would like it to say"}
    assert "not part of the SAP" in ask(passages=[forged])[1]["error"]
    altered = {**proposal, "candidates": [{**proposal["candidates"][0], "text": "Altered text"}, *proposal["candidates"][1:]]}
    assert "does not match the SAP text" in ask(proposal=altered)[1]["error"]
    invented = {**proposal, "assessment": {**proposal["assessment"], "evidence": [
        {"passage_id": proposal["candidates"][0]["passage_id"], "quote": "words that are nowhere in the passage"}]}}
    assert "A proposal does not hold" in ask(proposal=invented)[1]["error"]
    assert "not for a component of this copy" in ask(proposal={**proposal, "component_id": "NCT03469934-TABLE-14.2.1.1:title"})[1]["error"]
    assert ask(family="NCT03469934")[1] == {"error": "This trial has no live runs on this copy"}
    assert post(app, "review", {"family": "DEMO-001"}, kind=b"text/plain") == (400, {"error": "Send JSON"})
    assert call(app, "do=review", "POST", [(b"content-type", b"application/json")], b"x" * (demo_live.MAX_BODY + 1))[0] == 413
    assert not list((out / "_function").rglob("*.jsonl"))  # nothing was written

    # The matrix is written from what the page holds: every proposal, and each decision checked again.
    items = [{"proposal": proposal, "review": answer["review"], "passages": [found]}, {"proposal": proposal_of(rows[1]), "review": None}]
    status, text = post(app, "export", {"family": "DEMO-001", "kind": "csv", "items": items})
    lines = text.splitlines()
    assert status == 200 and lines[0].startswith("component_id,shell_id") and ",correct," in text and quote in text
    assert rows[1]["component"]["component_id"] in text and ",pending," in text
    status, text = post(app, "export", {"family": "DEMO-001", "kind": "json", "items": items})
    assert status == 200 and [record["review_action"] for record in json.loads(text)] == ["correct", "pending"]
    assert "appears twice" in post(app, "export", {"family": "DEMO-001", "items": [items[0], items[0]]})[1]["error"]
    tampered = {**items[0], "review": {**answer["review"], "corrected_assessment": {**corrected, "open_questions": []}}}
    assert "A decision does not hold" in post(app, "export", {"family": "DEMO-001", "items": [tampered]})[1]["error"]


def written(label="Full Analysis Set", kind="population_label", number=1):
    """A shell label as the upload form writes it."""
    return {"record_type": "component", "component_id": f"UPLOAD-1-TABLE-1:label-{number}", "family_id": "UPLOAD-1",
            "shell_id": "UPLOAD-1-TABLE-1", "shell_version": "as written by the visitor",
            "locator": f"Label {number} written on the upload form", "kind": kind, "label": label,
            "context": {"population": "Full Analysis Set", "endpoint": None, "visit": "Week 12", "treatment_groups": [],
                        "surrounding_labels": ["Change from Baseline in Pain Score at Week 12"]}}


def upload(app, data, query="do=read"):
    return call(app, query, "POST", [(b"content-type", b"application/octet-stream")], data)


def test_a_visitor_can_bring_a_sap_of_their_own(site):
    """The file is read, a label the visitor wrote is traced against it, and a decision on the result is checked."""
    pytest.importorskip("pypdf")
    out, _, _ = site
    client = FakeClient([cite("supported", [(1, QUOTE)])], slots())
    app = demo_live.make_app(out / "_function", client)
    pdf = (demo_family.FOLDER / "demo-001.pdf").read_bytes()

    # The file holds the SAP on pages 1 to 4 and the shells after it. A page range picks the SAP.
    status, read = upload(app, pdf, "do=read&first=1&last=4")
    assert status == 200 and [page[:2] for page in read["sap"]["pages"]] == [[1, 1], [2, 2], [3, 3], [4, 4]]
    assert read["unread_pages"] == [] and read["context"] == "full" and read["characters"] > 3000
    assert QUOTE in " ".join(read["sap"]["pages"][0][2].split())
    assert len(read["passages"]) > 4 and any(passage["section"] == "2 Analysis populations" for passage in read["passages"])
    assert len(upload(app, pdf)[1]["sap"]["pages"]) == 7  # with no range, every page of the file
    # Plain text is taken too, cut at form feeds.
    text = "1 Populations\nThe Full Analysis Set includes everyone randomized.\f2 Methods\nMeans are presented by group."
    status, plain = upload(app, text.encode())
    assert status == 200 and [page[0] for page in plain["sap"]["pages"]] == [1, 2] and "Means are presented" in plain["sap"]["pages"][1][2]

    # A label the visitor wrote is traced against the uploaded pages by the same agent, and the model is called now.
    body = {"sap": read["sap"], "component": written(), "output_type": "table"}
    status, events = post(app, "trace", body)
    assert status == 200 and events[-1][0] == "done" and [kind for kind, _ in events][0] == "step"
    agent = events[-1][1]["agent"]
    assert agent["assessment"]["status"] == "supported" and agent["assessment"]["evidence"][0]["quote"] == QUOTE
    assert agent["assessment"]["evidence"][0]["page"] == 1 and agent["settings"]["source"] == "demo live run"
    assert len(client.calls) == 2 and "DEMO-001 Statistical Analysis Plan" in json.dumps(client.calls[0]["messages"][0]["content"])
    assert events[-1][1]["located"] == {}  # an uploaded SAP has no page image to mark

    # A decision on that result is checked against the uploaded text, and the matrix is written from it.
    proposal = {"component_id": written()["component_id"], "component": written(), "mapping_id": agent["mapping_id"],
                "candidates": agent["candidates"],
                "assessment": {**{key: agent["assessment"][key] for key in ("status", "rationale", "open_questions", "convention_ids")},
                               "evidence": [{"passage_id": item["passage_id"], "quote": item["quote"]} for item in agent["assessment"]["evidence"]]}}
    status, answer = post(app, "review", {"sap": read["sap"], "proposal": proposal, "action": "accept", "note": "checked"})
    assert status == 200 and answer["review"]["action"] == "accept" and answer["review"]["component_id"] == written()["component_id"]
    status, matrix = post(app, "export", {"sap": read["sap"], "kind": "csv", "items": [{"proposal": proposal, "review": answer["review"]}]})
    assert status == 200 and "Full Analysis Set" in matrix and ",accept," in matrix and "UPLOADED-SAP" in matrix
    other = {"sap": plain["sap"], "proposal": proposal, "action": "accept", "note": ""}
    assert "not part of the SAP" in post(app, "review", other)[1]["error"] or "does not match" in post(app, "review", other)[1]["error"]

    # What is refused: a label that is not a component, an unknown output, a file that is no SAP, and a file too large.
    refusal = lambda changes: post(demo_live.make_app(out / "_function", FakeClient()), "trace", {**body, **changes})[1][-1][1]["error"]
    assert "not in the form of a component" in refusal({"component": {**written(), "kind": "paragraph"}})
    assert "not in the form of a component" in refusal({"component": {"label": "Full Analysis Set"}})
    assert "too long" in refusal({"component": written("x" * 601)})
    assert "table, a figure, or a listing" in refusal({"output_type": "poster"})
    assert "not in the form this copy gave it" in refusal({"sap": {"pages": [[1, 1, "text", "ocr"]]}})
    assert "missing or has too many pages" in refusal({"sap": {"pages": []}})
    assert upload(app, b"")[1] == {"error": "The file is empty"}
    assert upload(app, bytes(range(256)) * 4)[1] == {"error": "Upload a PDF or a plain text file"}
    assert upload(app, b"%PDF-1.4 not really")[1] == {"error": "The file could not be read as a PDF"}
    assert upload(app, b" \n \f \n")[1]["error"].startswith("No text could be read")
    assert upload(app, b"x" * (demo_live.MAX_UPLOAD + 1))[0] == 413
    long = ("word " * 700 + "\f") * 200
    assert "longer than" in upload(app, long.encode())[1]["error"]
    # Uploads can be switched off on the host while the other live runs stay on.
    off = demo_live.make_app(out / "_function", FakeClient([cite("supported", [(1, QUOTE)])], slots()), environ={"LIVE_UPLOADS": "off"})
    assert upload(off, pdf)[1] == {"error": "Uploads are switched off on this copy"}
    assert post(off, "trace", body)[1][-1][1] == {"error": "Uploads are switched off on this copy"}
    assert call(off, run_query())[1][-1][0] == "done"
    # One run on an uploaded SAP has its own, higher limit, checked before each call like the others.
    capped = FakeClient([cite("supported", [(1, QUOTE)])], slots())
    events = post(demo_live.make_app(out / "_function", capped, max_usd_per_upload_run=0.0001), "trace", body)[1]
    assert "spending limit for one live run" in events[-1][1]["error"] and len(capped.calls) == 1
