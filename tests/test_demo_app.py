"""The demo server, driven over HTTP with a generated one-page SAP and a stand-in model client."""

import hashlib
import json
import shutil
import subprocess
import threading
import urllib.error
import urllib.request

import pytest

from conftest import entry
from test_agent import FakeClient, cite, slots
from traceability import demo_app

POSTSCRIPT = """%!PS
/Helvetica findfont 12 scalefont setfont
72 760 moveto (4.1 Analysis populations) show
72 730 moveto (The Full Analysis Set includes all randomized) show
72 714 moveto (participants who received at least one dose.) show
72 680 moveto (Listings include excluded participants.) show
showpage
"""
QUOTE = "The Full Analysis Set includes all randomized participants who received at least one dose."


def family(pdf, family_id="TEST", partition="development"):
    return {"family_id": family_id, "partition": partition, "source_status": "verified_pair", "protocol_id": "TEST-001",
            "study_name": "DEMO",
            "sap": {"document_id": "TEST-SAP-v1", "version": "1", "date": "2026-01-01", "pdf_pages": [1, 1], "url": "sap.pdf",
                    "source_pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()},
            "shells": [{"document_id": "TEST-TABLE-1", "type": "table", "label": "Fictional table", "authenticity": "authentic",
                        "version": "1.0", "linked_sap_id": "TEST-SAP-v1"}]}


@pytest.fixture
def bench(tmp_path, monkeypatch):
    if shutil.which("gs") is None:
        pytest.skip("Ghostscript is not installed")
    sources = tmp_path / "sources"
    sources.mkdir()
    (tmp_path / "page.ps").write_text(POSTSCRIPT)
    pdf = sources / "any-name.pdf"
    subprocess.check_call(["gs", "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", f"-sOutputFile={pdf}", str(tmp_path / "page.ps")])
    inventory = tmp_path / "benchmark" / "development" / "TEST"
    inventory.mkdir(parents=True)
    components = [entry(key, kind, label)["component"] for key, kind, label in
                  (("population", "population_label", "Full Analysis Set"), ("dash-note", "footnote", "Em dash note"))]
    (inventory / "components.jsonl").write_text("".join(json.dumps(item) + "\n" for item in components))
    monkeypatch.setattr(demo_app, "ROOT", tmp_path)
    monkeypatch.setattr(demo_app, "RESULTS", tmp_path / "results" / "development-latest.json")
    manifest = {"families": [family(pdf), family(pdf, "HIDDEN", "held_out")]}
    client = FakeClient([cite("supported", [(1, QUOTE)])], slots())
    return demo_app.Workbench(manifest, sources, None, tmp_path / "state", client=client, max_usd=1.0, ocr=False)


@pytest.fixture
def server(bench):
    httpd = demo_app.ThreadingHTTPServer(("127.0.0.1", 0), demo_app.handler_for(bench))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get(url):
    with urllib.request.urlopen(url) as response:
        return response.read(), response.headers


def get_json(url):
    return json.loads(get(url)[0])


def post(url, body):
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def run_url(server, component, family="TEST"):
    """The address the page itself would use: the session token comes from the overview."""
    token = get_json(server + "/api/overview")["live"]["token"]
    return f"{server}/api/run?family={family}&component={component}&token={token}"


def events(url):
    body = get(url)[0].decode()
    return [(block.split("\n")[0][7:], json.loads(block.split("\n")[1][6:])) for block in body.strip().split("\n\n")]


def test_only_development_trials_are_served_and_files_match_by_checksum(bench, server):
    overview = get_json(server + "/api/overview")
    assert [trial["family_id"] for trial in overview["trials"]] == ["TEST"] and overview["trials"][0]["name"] == "DEMO"
    assert overview["trials"][0]["components"] == 2 and overview["live"]["enabled"] and overview["results"] is None
    with pytest.raises(urllib.error.HTTPError) as refused:
        get(server + "/api/trial?family=HIDDEN")
    assert refused.value.code == 400


def test_live_run_streams_steps_then_the_result_can_be_reviewed_and_exported(bench, server):
    component = "TEST-TABLE-1:population"
    stream = events(run_url(server, component))
    kinds = [kind for kind, _ in stream]
    assert kinds[-1] == "done" and set(kinds[:-1]) == {"step"}
    assert [data["type"] for _, data in stream[:-1]] == ["started", "model_call", "answer_accepted", "conflict_check"]
    assert stream[-1][1]["live"]["estimated_usd"] > 0

    detail = get_json(server + "/api/trial?family=TEST")
    row = next(item for item in detail["rows"] if item["component"]["component_id"] == component)
    agent = row["systems"]["agent"]
    assert agent["assessment"]["status"] == "supported" and agent["checks"]["claim_finding"] == "established"
    assert [step["type"] for step in agent["steps"]][-1] == "conflict_check" and row["review"] is None
    assert (bench.state / "live-TEST-run.jsonl").read_text().count("\n") == 1

    status, saved = post(server + "/api/review", {"family": "TEST", "mapping_id": agent["mapping_id"], "action": "accept", "note": "ok"})
    assert status == 200 and saved["summary"]["accept"] == 1
    matrix = get(server + "/export.csv?family=TEST")[0].decode()
    assert "accept" in matrix and QUOTE in matrix
    status, refused = post(server + "/api/review", {"family": "TEST", "mapping_id": "unknown", "action": "accept"})
    assert status == 400 and "Unknown mapping ID" in refused["error"]


def test_live_runs_add_up_to_the_soft_limit_and_then_stop(bench, server):
    component = "TEST-TABLE-1:population"
    kind, data = events(run_url(server, "nope"))[-1]
    assert kind == "failed" and data["error"] == "Unknown component"
    # The stand-in bills $0.0006 a call. The limit is checked before each call: the second call starts below
    # it and passes it, by one call's cost at most, and the next run is refused.
    bench.budget.max_usd = bench.max_usd = 0.001
    bench.client.turns.extend([[cite("supported", [(1, QUOTE)])], slots()])
    assert events(run_url(server, component))[-1][0] == "done"
    assert bench.budget.spent == pytest.approx(0.0012) and len(bench.client.calls) == 2
    kind, data = events(run_url(server, component))[-1]
    assert kind == "failed" and "spending limit" in data["error"] and len(bench.client.calls) == 2
    # Reached between the two calls of one run: the second call is never made and nothing is recorded.
    before = get(server + "/api/trial?family=TEST")[0]
    bench.budget.max_usd = bench.max_usd = 0.0015
    bench.client.turns.extend([[cite("supported", [(1, QUOTE)])], slots()])
    kind, data = events(run_url(server, component))[-1]
    assert kind == "failed" and "nothing was recorded" in data["error"] and len(bench.client.calls) == 3
    assert bench.budget.spent == pytest.approx(0.0018) and get(server + "/api/trial?family=TEST")[0] == before
    bench.client = None
    assert "Live runs are off" in events(run_url(server, component))[-1][1]["error"]


def test_a_run_that_fails_part_way_still_counts_what_it_spent(bench, server):
    bench.client.turns.pop()  # no reply is queued for the conflict check, so the second call fails
    kind, data = events(run_url(server, "TEST-TABLE-1:population"))[-1]
    assert kind == "failed" and data["live"]["estimated_usd"] == pytest.approx(0.0006)
    assert not (bench.state / "live-TEST-run.jsonl").exists()


def test_only_one_live_run_at_a_time(bench, server):
    assert bench.running.acquire(blocking=False)
    try:
        kind, data = events(run_url(server, "TEST-TABLE-1:population"))[-1]
        assert kind == "failed" and "Another live run is in progress" in data["error"] and bench.client.calls == []
    finally:
        bench.running.release()


def test_another_site_cannot_start_a_run_or_read_the_data(bench, server):
    component = "TEST-TABLE-1:population"

    def status(url, headers=None, body=None):
        request = urllib.request.Request(url, body, headers or {})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status
        except urllib.error.HTTPError as error:
            return error.code

    assert status(f"{server}/api/run?family=TEST&component={component}") == 403            # no session token
    assert status(f"{server}/api/run?family=TEST&component={component}&token=guess") == 403
    assert status(run_url(server, component), {"Origin": "http://evil.example"}) == 403     # a page on another site
    assert status(server + "/api/overview", {"Host": "evil.example"}) == 403                # a rebound host name
    assert status(server + "/api/review", {"Origin": "http://evil.example", "Content-Type": "application/json"},
                  json.dumps({"family": "TEST", "mapping_id": "x", "action": "accept"}).encode()) == 403
    assert bench.client.calls == [] and bench.budget.spent == 0


def test_a_decision_on_a_live_result_is_still_there_after_a_restart(bench, server, tmp_path):
    component = "TEST-TABLE-1:population"
    done = events(run_url(server, component))[-1][1]
    status, _ = post(server + "/api/review", {"family": "TEST", "mapping_id": done["mapping_id"], "action": "accept"})
    assert status == 200 and done["replaced_decision"] is None

    manifest = {"families": [family(next((tmp_path / "sources").iterdir()))]}
    again = demo_app.Workbench(manifest, tmp_path / "sources", None, tmp_path / "state", ocr=False)
    row = next(item for item in again.trial("TEST").detail()["rows"] if item["component"]["component_id"] == component)
    assert row["systems"]["agent"]["mapping_id"] == done["mapping_id"] and row["review"]["action"] == "accept"
    assert "accept" in demo_app.matrix_csv(again.trial("TEST").agent_entries(), again.trial("TEST").store.current)

    # A second live result replaces the proposal. The page is told which decision stood on the one it replaced.
    bench.client.turns.extend([[cite("supported", [(1, QUOTE)])], slots()])
    second = events(run_url(server, component))[-1][1]
    assert second["replaced_decision"] == "accept"
    post(server + "/api/review", {"family": "TEST", "mapping_id": second["mapping_id"], "action": "reject"})

    # The live file now has two results for one component, and a stop during a write can leave half a line.
    live = tmp_path / "state" / "live-TEST-run.jsonl"
    assert live.read_text().count("\n") == 2
    with live.open("a") as handle:
        handle.write('{"component": {"component_id": "TEST-TABLE-1:population"}, "mapping": {"mapp')
    third = demo_app.Workbench(manifest, tmp_path / "sources", None, tmp_path / "state", ocr=False)
    row = next(item for item in third.trial("TEST").detail()["rows"] if item["component"]["component_id"] == component)
    assert row["systems"]["agent"]["mapping_id"] == second["mapping_id"] and row["review"]["action"] == "reject"
    assert third.trial("TEST").store.current[done["mapping_id"]]["action"] == "accept"  # the earlier decision is kept


def test_a_state_folder_with_cited_passages_and_no_proposals_still_opens(bench, tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    found = {"passage_id": "TEST-SAP-v1:p1:9", "page": 1, "pdf_page": 1, "section": None, "text": "Listings include excluded participants.",
             "extraction": "pdf_text", "score": 1.0}
    (state / "TEST-reviews.jsonl.passages.jsonl").write_text(json.dumps({"sap_id": "TEST-SAP-v1", "sap_version": "1", "passage": found}) + "\n")
    assert bench.trial("TEST").detail()["rows"]


def test_responses_cannot_be_framed_and_odd_requests_get_an_answer(bench, server):
    headers = get(server + "/")[1]
    assert headers["X-Frame-Options"] == "DENY" and "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert get(server + "/api/overview")[1]["Cross-Origin-Resource-Policy"] == "same-origin"
    with pytest.raises(urllib.error.HTTPError) as refused:
        get(f"{server}/api/run?family=TEST&component=TEST-TABLE-1:population&token=%C3%A9")
    assert refused.value.code == 403
    request = urllib.request.Request(server + "/api/review", b"[" * 200_000 + b"]" * 200_000, {"Content-Type": "application/json"})
    with pytest.raises(urllib.error.HTTPError) as nested:
        urllib.request.urlopen(request)
    assert nested.value.code == 400 and bench.client.calls == []


def test_malformed_review_requests_get_an_answer(bench, server):
    for body in ({"family": "TEST", "mapping_id": "x", "action": "accept", "note": 5}, {"family": 3}, []):
        status, refused = post(server + "/api/review", body)
        assert status == 400 and refused["error"]


def test_results_can_be_left_out(bench, tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "development-latest.json").write_text('{"failures": []}')
    assert bench.overview()["results"] == {"failures": []}
    bench.show_results = False
    assert bench.overview()["results"] is None


def test_page_image_quote_location_search_and_static_files(bench, server):
    image, headers = get(server + "/sap-page.png?family=TEST&page=1")
    assert image[:8] == b"\x89PNG\r\n\x1a\n" and headers["Content-Type"] == "image/png"
    found = get_json(server + "/api/locate?family=TEST&page=1&quote=" + urllib.request.quote(QUOTE))
    assert len(found["boxes"]) == 2 and all(0 <= value <= 1 for box in found["boxes"] for value in box)
    assert get_json(server + "/api/locate?family=TEST&page=1&quote=absent%20words")["boxes"] == []
    passages = get_json(server + "/api/search?family=TEST&q=listings")["passages"]
    assert passages and "Listings include excluded participants." in passages[0]["text"]
    keyword = get_json(server + "/api/keyword?family=TEST&component=TEST-TABLE-1:population")["passages"]
    assert keyword and keyword[0]["page"] == 1
    page, headers = get(server + "/")
    assert b"TFL to SAP traceability" in page and headers["Content-Type"].startswith("text/html")
    assert get(server + "/static/app.js")[1]["Content-Type"].startswith("text/javascript")
    # reviewer.html has an allowed suffix and sits one folder up, so only the parent-folder check stops it.
    assert (demo_app.STATIC.parent / "reviewer.html").is_file()
    for path in ("/static/../reviewer.html", "/static/%2e%2e/reviewer.html", "/static/../demo_app.py", "/static/missing.js", "/nothing"):
        with pytest.raises(urllib.error.HTTPError) as missing:
            get(server + path)
        assert missing.value.code == 404


def test_a_sources_folder_without_a_manifest_pdf_is_refused(tmp_path):
    (tmp_path / "other.pdf").write_bytes(b"not the sap")
    manifest = {"families": [{"family_id": "TEST", "partition": "development", "source_status": "verified_pair",
                              "sap": {"source_pdf_sha256": "0" * 64}, "shells": []}]}
    with pytest.raises(ValueError, match="No development SAP PDF"):
        demo_app.Workbench(manifest, tmp_path)


def test_static_export_is_read_only_and_holds_no_review_state(bench, server, tmp_path):
    from traceability import demo_export

    component = "TEST-TABLE-1:population"
    done = events(run_url(server, component))[-1][1]
    post(server + "/api/review", {"family": "TEST", "mapping_id": done["mapping_id"], "action": "accept", "note": "private note"})
    out = tmp_path / "site"

    # The fixture's manifest records no redistribution terms, which counts as unverified.
    with pytest.raises(ValueError, match="No trial can be exported"):
        demo_export.export(bench, out)
    assert not out.exists() and not list(tmp_path.glob(".export-*"))

    report = demo_export.export(bench, out, acknowledge_unverified=True)
    assert (report["trials"], report["components"], report["page_images"], report["left_out_as_unverified"]) == (1, 2, 1, [])
    assert report["quotations_located"] == 1 and report["quotations_not_located"] == 0
    page = (out / "index.html").read_text()
    assert "TRACEABILITY_STATIC = true" in page and "/static/" not in page and "noindex" in page
    overview = json.loads((out / "data/overview.json").read_text())
    assert overview["live"] == {**overview["live"], "enabled": False, "static": True} and "token" not in overview["live"]
    assert [trial["family_id"] for trial in overview["trials"]] == ["TEST"]  # the held-out family is never exported
    assert overview["trials"][0]["reviews"] is None
    detail = json.loads((out / "data/TEST/trial.json").read_text())
    row = next(item for item in detail["rows"] if item["component"]["component_id"] == component)
    assert row["systems"]["agent"]["assessment"]["status"] == "supported"
    assert row["review"] is None and row["reviewer_passages"] == [] and detail["summary"] is None
    assert len(json.loads((out / "data/TEST/locate.json").read_text())[f"1|{QUOTE}"]) == 2
    for name in ("matrix.csv", "matrix.json"):  # decisions and notes stay on the reviewer's machine
        matrix = (out / "data/TEST" / name).read_text()
        assert QUOTE in matrix and "private note" not in matrix and '"accept"' not in matrix and ",accept," not in matrix
    assert (out / "pages/TEST/sap-1.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert json.loads((out / "data/TEST/passages.json").read_text())[0]["page"] == 1
    assert json.loads((out / "data/TEST/keyword.json").read_text())[component]
    everything = "".join(path.read_text(errors="ignore") for path in out.rglob("*") if path.suffix in (".json", ".html", ".js", ".csv"))
    assert bench.token not in everything and "HIDDEN" not in everything and "reference-annotations" not in everything

    # A re-export replaces the export's own files and keeps whatever else was put in the folder for hosting.
    (out / ".vercel").mkdir()
    (out / ".vercel" / "project.json").write_text("{}")
    (out / "README.md").write_text("hosting notes")
    assert demo_export.export(bench, out, acknowledge_unverified=True, page_images=False)["page_images"] == 0
    detail = json.loads((out / "data/TEST/trial.json").read_text())
    assert not (out / "pages").exists() and detail["page_images"] is False
    assert not any(shell["has_image"] for shell in detail["shells"].values())
    assert json.loads((out / "data/TEST/locate.json").read_text()) == {}
    assert (out / ".vercel" / "project.json").read_text() == "{}" and (out / "README.md").read_text() == "hosting notes"

    # A folder that only looks like an export, or any other non-empty folder, is refused and left alone.
    other = tmp_path / "other"
    (other / "data").mkdir(parents=True)
    (other / "data" / "overview.json").write_text("{}")
    (other / "notes.txt").write_text("keep me")
    with pytest.raises(ValueError, match="not empty"):
        demo_export.export(bench, other, acknowledge_unverified=True)
    assert (other / "notes.txt").read_text() == "keep me" and (other / "data" / "overview.json").read_text() == "{}"
    link = tmp_path / "link"
    link.symlink_to(out)
    with pytest.raises(ValueError, match="real folder"):
        demo_export.export(bench, link, acknowledge_unverified=True)

    # A failure part way leaves the earlier export as it was.
    before = (out / "data/overview.json").read_text()
    bench.trial("TEST").keyword_candidates = lambda component: (_ for _ in ()).throw(ValueError("extraction failed"))
    with pytest.raises(ValueError, match="extraction failed"):
        demo_export.export(bench, out, acknowledge_unverified=True)
    assert (out / "data/overview.json").read_text() == before and not list(tmp_path.glob(".export-*"))


def test_static_export_follows_the_recorded_terms_of_the_sap_and_of_every_shell(tmp_path, monkeypatch):
    from traceability import demo_export

    if shutil.which("gs") is None:
        pytest.skip("Ghostscript is not installed")
    sources = tmp_path / "sources"
    sources.mkdir()
    (tmp_path / "page.ps").write_text(POSTSCRIPT)
    pdf = sources / "sap.pdf"
    subprocess.check_call(["gs", "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", f"-sOutputFile={pdf}", str(tmp_path / "page.ps")])
    families = []
    for family_id in ("OPENFAM", "SHUTFAM"):
        record = json.loads(json.dumps(family(pdf, family_id)).replace("TEST-TABLE-1", f"{family_id}-TABLE-1"))
        components = [json.loads(json.dumps(entry("population", "population_label", "Full Analysis Set")["component"])
                                 .replace("TEST-TABLE-1", f"{family_id}-TABLE-1").replace('"family_id": "TEST"', f'"family_id": "{family_id}"'))]
        inventory = tmp_path / "benchmark" / "development" / family_id
        inventory.mkdir(parents=True)
        (inventory / "components.jsonl").write_text("".join(json.dumps(item) + "\n" for item in components))
        families.append(record)
    for record in families[0], *families[0]["shells"]:
        record["redistribution"] = "CC BY 4.0 (published article)"
    families[0]["sap"]["redistribution"] = "CC BY 4.0 (published article)"
    families[1]["sap"]["redistribution"] = "CC BY 4.0"
    families[1]["shells"][0]["redistribution"] = "unverified"  # an open SAP is not enough: the shell's text is published too
    monkeypatch.setattr(demo_app, "ROOT", tmp_path)
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "development-latest.json").write_text(json.dumps({"failures": [{"label": "a SHUTFAM label"}]}))
    monkeypatch.setattr(demo_app, "RESULTS", tmp_path / "results" / "development-latest.json")
    bench = demo_app.Workbench({"families": families}, sources, None, tmp_path / "state", ocr=False)

    report = demo_export.export(bench, tmp_path / "site")
    assert report["trials"] == 1 and report["left_out_as_unverified"] == ["SHUTFAM"] and report["results_view"] is False
    overview = json.loads((tmp_path / "site/data/overview.json").read_text())
    assert [trial["family_id"] for trial in overview["trials"]] == ["OPENFAM"] and overview["results"] is None
    assert not (tmp_path / "site/data/SHUTFAM").exists() and not (tmp_path / "site/pages/SHUTFAM").exists()
    everything = "".join(path.read_text(errors="ignore") for path in (tmp_path / "site").rglob("*") if path.suffix in (".json", ".csv"))
    assert "SHUTFAM" not in everything  # no name, count, or result row of the trial that was left out

    full = demo_export.export(bench, tmp_path / "all", acknowledge_unverified=True)
    assert full["trials"] == 2 and full["results_view"] is True

    # Terms are recognised from an allowlist. Anything else is unverified, a missing or odd value included.
    for terms, is_open in (("CC BY 4.0", True), ("cc-by 4.0", True), ("CC0", True), ("Public domain", True),
                           ("project-authored fixture", True), ("unverified", False), ("Unverified ", False), ("", False),
                           (None, False), ("not permitted", False), ("see publisher", False), (5, False)):
        assert demo_export.open_terms({"redistribution": terms}) is is_open, terms
    assert demo_export.open_terms({}) is False
    assert demo_export.safe("A/B C:1") == "A_B_C_1"


def test_a_run_file_entry_for_another_component_is_not_shown_or_counted(bench, tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    mine = entry("population", "population_label", "Full Analysis Set")
    stray = json.loads(json.dumps(mine).replace("TEST-TABLE-1:population", "OTHER-TABLE-9:row"))
    (runs / "agent-TEST-run.jsonl").write_text(json.dumps(mine) + "\n" + json.dumps(stray) + "\n")
    manifest = {"families": [family(next((tmp_path / "sources").iterdir()))]}
    again = demo_app.Workbench(manifest, tmp_path / "sources", runs, tmp_path / "state2", ocr=False)
    assert list(again.trial("TEST").runs["agent"]) == ["TEST-TABLE-1:population"]
    assert sum(again.overview()["trials"][0]["statuses"]["agent"].values()) == 1
