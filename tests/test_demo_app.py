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

    # The fixture's manifest records no redistribution terms and nobody approved hosting, so a public copy holds nothing.
    with pytest.raises(ValueError, match="No trial can be in a public copy"):
        demo_export.export(bench, out)
    with pytest.raises(ValueError, match="access must be one of"):
        demo_export.export(bench, out, access="anyone")
    assert not out.exists() and not list(tmp_path.glob(".export-*"))

    report = demo_export.export(bench, out, access="restricted")
    assert (report["trials"], report["components"], report["page_images"], report["left_out_as_unverified"]) == (1, 2, 1, [])
    # A restricted copy carries the file that makes the host ask for a password, and says what it is.
    assert report["access"] == "restricted" and "SITE_PASSWORD" in (out / "middleware.js").read_text()
    assert json.loads((out / "package.json").read_text()) == {"private": True, "type": "module"}
    assert json.loads((out / "data/overview.json").read_text())["access"] == "restricted"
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
    assert demo_export.export(bench, out, access="restricted", page_images=False)["page_images"] == 0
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
        demo_export.export(bench, other, access="restricted")
    assert (other / "notes.txt").read_text() == "keep me" and (other / "data" / "overview.json").read_text() == "{}"
    link = tmp_path / "link"
    link.symlink_to(out)
    with pytest.raises(ValueError, match="real folder"):
        demo_export.export(bench, link, access="restricted")

    # A failure part way leaves the earlier export as it was.
    before = (out / "data/overview.json").read_text()
    bench.trial("TEST").keyword_candidates = lambda component: (_ for _ in ()).throw(ValueError("extraction failed"))
    with pytest.raises(ValueError, match="extraction failed"):
        demo_export.export(bench, out, access="restricted")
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

    # Open terms alone do not put a trial in a public copy. A person's approval of every document has to be on record.
    everything_approved = {"OPENFAM-TABLE-1", "SHUTFAM-TABLE-1", families[0]["sap"]["document_id"]}
    with pytest.raises(ValueError, match="No trial can be in a public copy"):
        demo_export.export(bench, tmp_path / "site", approved=set())
    with pytest.raises(ValueError, match="No trial can be in a public copy"):
        demo_export.export(bench, tmp_path / "site", approved={families[0]["sap"]["document_id"]})  # the shell is not approved
    report = demo_export.export(bench, tmp_path / "site", approved=everything_approved)
    assert report["trials"] == 1 and report["left_out_as_unverified"] == ["SHUTFAM"] and report["results_view"] is False
    assert report["access"] == "public" and not (tmp_path / "site/middleware.js").exists()
    overview = json.loads((tmp_path / "site/data/overview.json").read_text())
    assert [trial["family_id"] for trial in overview["trials"]] == ["OPENFAM"] and overview["results"] is None
    assert not (tmp_path / "site/data/SHUTFAM").exists() and not (tmp_path / "site/pages/SHUTFAM").exists()
    everything = "".join(path.read_text(errors="ignore") for path in (tmp_path / "site").rglob("*") if path.suffix in (".json", ".csv"))
    assert "SHUTFAM" not in everything  # no name, count, or result row of the trial that was left out

    full = demo_export.export(bench, tmp_path / "all", access="restricted")
    assert full["trials"] == 2 and full["results_view"] is True and (tmp_path / "all/middleware.js").is_file()
    # Writing a public copy over a restricted one removes the middleware with the rest of the restricted copy.
    again = demo_export.export(bench, tmp_path / "all", approved=everything_approved)
    assert again["trials"] == 1 and not (tmp_path / "all/middleware.js").exists() and not (tmp_path / "all/data/SHUTFAM").exists()

    # The approval list names who approved each document and when. An entry without that is refused.
    listing = tmp_path / "approvals.json"
    listing.write_text(json.dumps({"approved": [{"document_id": "D1", "approved_by": "A. Reviewer", "approved_on": "2026-12-01"}]}))
    assert demo_export.load_approvals(listing) == {"D1"} and demo_export.load_approvals(tmp_path / "missing.json") == set()
    listing.write_text(json.dumps({"approved": [{"document_id": "D1", "approved_by": ""}]}))
    with pytest.raises(ValueError, match="approved_by"):
        demo_export.load_approvals(listing)
    # The list in the repository is empty until a person approves a document.
    assert demo_export.load_approvals(demo_export.APPROVALS) == set()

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


def test_the_restricted_copy_refuses_every_request_without_the_password(tmp_path):
    """The middleware Vercel runs before each request, called here as a function with Node."""
    from traceability import demo_export

    if shutil.which("node") is None:
        pytest.skip("Node is not installed")
    (tmp_path / "middleware.mjs").write_text(demo_export.MIDDLEWARE)
    (tmp_path / "check.mjs").write_text('''
import middleware from "./middleware.mjs";
const basic = (user, password) => "Basic " + Buffer.from(user + ":" + password).toString("base64");
const ask = header => middleware(new Request("https://example.test/data/overview.json", header ? { headers: { authorization: header } } : {}));
const seen = response => [response.status, response.headers.get("x-middleware-next"), response.headers.get("www-authenticate") !== null];
const out = {};
out.unset = seen(ask(basic("team", "open sesame")));
process.env.SITE_USER = "team"; process.env.SITE_PASSWORD = "open sesame: 1";
out.none = seen(ask(null));
out.right = seen(ask(basic("team", "open sesame: 1")));
out.wrong_password = seen(ask(basic("team", "open sesame")));
out.longer_password = seen(ask(basic("team", "open sesame: 1x")));
out.wrong_user = seen(ask(basic("teams", "open sesame: 1")));
out.empty = seen(ask(basic("", "")));
out.garbage = seen(ask("Basic %%%"));
out.bearer = seen(ask("Bearer open sesame: 1"));
process.env.SITE_PASSWORD = "";
out.blank_password = seen(ask(basic("team", "")));
console.log(JSON.stringify(out));
''')
    out = json.loads(subprocess.check_output(["node", str(tmp_path / "check.mjs")], text=True))
    assert out.pop("right") == [200, "1", False]  # the one request that is let through to the files
    assert out.pop("unset") == [503, None, False] and out.pop("blank_password") == [503, None, False]
    assert out and all(result == [401, None, True] for result in out.values()), out


def test_a_reviewer_session_has_its_own_folder_no_results_and_tagged_decisions(bench, tmp_path, monkeypatch):
    results = tmp_path / "results.json"
    results.write_text(json.dumps({"failures": [{"label": "names a reference answer"}]}))
    monkeypatch.setattr(demo_app, "RESULTS", results)
    final_test = {"run_on": "2026-12-02", "components": 82, "systems": [{"key": "agent", "status_correct": 73}]}
    monkeypatch.setattr(demo_app, "final_test_summary", lambda: final_test)
    manifest = {"families": [trial.family for trial in bench.trials.values()]}
    sources, runs, state = tmp_path / "sources", tmp_path / "runs", tmp_path / "state"

    def session(**options):
        return demo_app.Workbench(manifest, sources, runs if runs.is_dir() else None, state, ocr=False, **options)

    open_session = session()
    assert open_session.overview()["results"] is not None and open_session.overview()["reviewer"] is None
    assert open_session.overview()["final_test"] == final_test
    first, second = session(reviewer="rev-a", results=True), session(reviewer="rev_b")
    # Asking for results does not show them to a reviewer.
    assert first.overview()["results"] is None and first.overview()["reviewer"] == "rev-a"
    assert first.overview()["final_test"] is None and second.overview()["final_test"] is None
    assert session(results=False).overview()["final_test"] is None
    assert first.state == state / "reviewers" / "rev-a" and second.state == state / "reviewers" / "rev_b"
    for name in ("", "../other", "a b", "x" * 41, "-lead"):
        with pytest.raises(ValueError, match="reviewer name"):
            session(reviewer=name)

    # A decision is saved in the reviewer's own folder and tagged. The other reviewer's folder stays empty.
    for workbench in (open_session, first, second):
        for trial in workbench.trials.values():
            trial.proposals.append(entry("population", "population_label", "Full Analysis Set"))
    mapping_id = entry("population", "population_label", "Full Analysis Set")["mapping"]["mapping_id"]
    first.trial("TEST").review(mapping_id, "accept", None, "ok")
    open_session.trial("TEST").review(mapping_id, "reject", None, "seen with results")
    timing = [json.loads(line) for line in (first.state / "TEST-reviews.jsonl.timing.jsonl").read_text().splitlines()]
    assert timing[-1]["reviewer"] == "rev-a" and timing[-1]["results_visible"] is False and timing[-1]["action"] == "accept"
    assert not second.state.exists() or not list(second.state.iterdir())
    shared = [json.loads(line) for line in (state / "TEST-reviews.jsonl.timing.jsonl").read_text().splitlines()]
    assert shared[-1]["results_visible"] is True and "reviewer" not in shared[-1]


def test_the_fictional_demonstration_trial_needs_nothing_outside_the_repository(tmp_path):
    """The demo and a public export work from data/demonstration/ alone, and name no real trial."""
    from traceability import demo_export, demo_family

    if shutil.which("gs") is None:
        pytest.skip("Ghostscript is not installed")
    family, pdf, components = demo_family.load()
    assert family["partition"] == "demonstration" and len(components) == 19 and family["sap"]["url"] is None
    assert all(demo_export.open_terms(record) for record in (family["sap"], *family["shells"]))
    manifest = json.loads((demo_family.ROOT / "data/source-manifest.json").read_text())
    # No real trial's name, sponsor, registry number, or product is in the fictional documents or their runs.
    real = {family_["family_id"] for family_ in manifest["families"]} | {
        word for family_ in manifest["families"] for word in (family_.get("protocol_id") or "", family_.get("study_name") or "") if word}
    text = "".join(path.read_text(errors="ignore") for path in demo_family.FOLDER.rglob("*") if path.suffix in (".html", ".json", ".jsonl"))
    assert not [name for name in real if name in text]

    bench = demo_app.Workbench(manifest, None, None, tmp_path / "state", ocr=False, results=False, demonstration=True)
    assert list(bench.trials) == ["DEMO-001"]  # with no sources folder, no development trial is served
    detail = bench.trial("DEMO-001").detail()
    assert len(detail["rows"]) == 19 and all(set(row["systems"]) == {"agent", "llm_baseline", "llm_two_pass"} for row in detail["rows"])
    assert sum(row["systems"]["agent"]["assessment"]["status"] == "needs_review" for row in detail["rows"]) >= 3

    # A public copy holds the fictional trial with no approval entry, has no password file, and no Results view.
    report = demo_export.export(bench, tmp_path / "site", approved=set())
    assert (report["access"], report["trials"], report["components"], report["left_out_as_unverified"]) == ("public", 1, 19, [])
    assert report["page_images"] == 7 and report["results_view"] is False and not (tmp_path / "site/middleware.js").exists()
    assert (tmp_path / "site/pages/DEMO-001/sap-1.png").is_file() and (tmp_path / "site/pages/DEMO-001/shell-DEMO-001-TABLE-14.2.1.png").is_file()
    # Marking some other trial as a demonstration does not publish it: only data/demonstration/ is loaded that way.
    other = demo_app.Workbench({"families": [{**family, "family_id": "OTHER"}]}, None, None, tmp_path / "other-state", ocr=False,
                               demonstration=True)
    assert list(other.trials) == ["DEMO-001"]


def test_the_page_is_told_who_signed_off_the_references_from_the_manifest(tmp_path):
    """The method page and the results say what the source manifest records, so they cannot fall behind it."""
    signed = {"annotated_by": "AI annotator", "signed_off_by": "A Reviewer", "signed_off_on": "2026-12-01"}
    unsigned = {"annotated_by": "AI annotator", "signed_off_by": None, "signed_off_on": None}
    families = [{"partition": "development", "annotation_review": signed}, {"partition": "development", "annotation_review": signed},
                {"partition": "held_out", "annotation_review": unsigned}, {"partition": "demonstration"}, {"partition": "development"}]
    review = demo_app.reference_review({"families": families})
    assert review == {"development": {"trials": 3, "signed_off": 2, "signed_off_on": "2026-12-01", "reviewers": 1},
                      "test": {"trials": 1, "signed_off": 0, "signed_off_on": None, "reviewers": 0}}
    assert "A Reviewer" not in json.dumps(review)  # a count, not a name: the page is also written for a public copy
    assert demo_app.reference_review({}) == {}
    # The project's own manifest, as the page is given it.
    manifest = json.loads((demo_app.ROOT / "data/source-manifest.json").read_text())
    bench = demo_app.Workbench(manifest, None, None, tmp_path / "state", ocr=False, results=False, demonstration=True)
    own = bench.overview()["references"]["development"]
    assert own["trials"] == 3 and 0 <= own["signed_off"] <= 3 and (own["signed_off_on"] is None) == (own["signed_off"] == 0)


def test_a_copy_without_the_results_view_gets_the_pooled_scores_and_nothing_else(tmp_path, monkeypatch):
    """A public copy shows how many statuses each system gets right. It names no trial and no component."""
    from traceability import demo_export

    cell = lambda runs, total=82: {"mean": round(sum(runs) / len(runs), 1), "total": total, "runs": runs}
    recorded = {
        "generated_on": "2026-12-01", "summary": "A sentence that names SECRETTRIAL.", "components": 82, "trials": 3,
        "headline": [{"key": "keyword_search", "label": "Keyword search", "runs": 1, "status": None, "anchors": cell([82], 121)},
                     {"key": "llm_baseline", "label": "General-purpose LLM", "runs": 3, "status": cell([74, 74, 73]), "status_range": [73, 74]},
                     {"key": "agent", "label": "Traceability agent", "runs": 3, "status": cell([77, 77, 76]), "status_range": [76, 77],
                      "private": "a field the summary does not know"}],
        "comparisons": [{"first": "Traceability agent", "second": "General-purpose LLM", "run_pairs": 9, "difference_mean": 3.0,
                         "sign_test_p": 0.375, "only_first_right": ["SECRETTRIAL-TABLE-1:row-1"], "by_trial": {"SECRETTRIAL": 3.0}}],
        "by_reference_status": {"statuses": [{"key": "needs_review", "components": 9}],
                                "systems": [{"label": "Traceability agent", "cells": {"needs_review": cell([7, 7, 7], 9)}}]},
        "by_trial": {"trials": [{"key": "SECRETTRIAL", "label": "SECRETTRIAL", "components": 64}], "systems": []},
        "failures": [{"label": "a SECRETTRIAL label", "trial": "SECRETTRIAL", "reference_status": "needs_review", "agent": ["supported"]}],
        "notes": {"headline": "A note that names SECRETTRIAL."}, "history": [{"label": "SECRETTRIAL step"}], "ablations": [],
    }
    summary = demo_export.results_summary(recorded)
    assert summary["scope"] == "summary" and (summary["components"], summary["trials"], summary["generated_on"]) == (82, 3, "2026-12-01")
    assert [system["key"] for system in summary["headline"]] == ["keyword_search", "llm_baseline", "agent"]
    assert summary["headline"][2]["status"]["runs"] == [77, 77, 76] and "private" not in summary["headline"][2]
    assert summary["comparisons"] == [{"first": "Traceability agent", "second": "General-purpose LLM", "run_pairs": 9, "difference_min": None,
                                       "difference_max": None, "difference_mean": 3.0, "run_pairs_where_first_leads": None, "sign_test_p": 0.375}]
    assert set(summary) == {"scope", "generated_on", "components", "trials", "headline", "comparisons", "by_reference_status"}
    assert "SECRETTRIAL" not in json.dumps(summary)
    # With no scores to give there is no summary, and the page then offers no Results tab.
    assert demo_export.results_summary(None) is None and demo_export.results_summary({"failures": []}) is None
    assert demo_export.results_summary({"headline": [{"key": "keyword_search", "status": None}]}) is None

    # In an export: the fictional trial alone, with the pooled scores of the results file.
    results = tmp_path / "results.json"
    results.write_text(json.dumps(recorded))
    monkeypatch.setattr(demo_app, "RESULTS", results)
    final_test = {"run_on": "2026-12-02", "components": 82, "systems": [{"key": "agent", "status_correct": 73}]}
    monkeypatch.setattr(demo_app, "final_test_summary", lambda: final_test)
    manifest = json.loads((demo_app.ROOT / "data/source-manifest.json").read_text())
    bench = demo_app.Workbench(manifest, None, None, tmp_path / "state", ocr=False, results=False, demonstration=True)
    report = demo_export.export(bench, tmp_path / "site", approved=set(), page_images=False)
    assert report["results_view"] is False and report["results_summary"] is True
    overview = json.loads((tmp_path / "site/data/overview.json").read_text())
    assert overview["results"] == summary and overview["references"]["development"]["trials"] == 3
    assert overview["final_test"] == final_test
    everything = "".join(path.read_text(errors="ignore") for path in (tmp_path / "site").rglob("*") if path.is_file())
    assert "SECRETTRIAL" not in everything
    # Asked to leave results out, the export leaves the summary out too.
    bare = demo_export.export(bench, tmp_path / "bare", approved=set(), page_images=False, summary=False)
    bare_overview = json.loads((tmp_path / "bare/data/overview.json").read_text())
    assert bare["results_summary"] is False and bare_overview["results"] is None and bare_overview["final_test"] is None
    reviewer = demo_app.Workbench(manifest, None, None, tmp_path / "reviewer-state", ocr=False,
                                 reviewer="blind", demonstration=True)
    demo_export.export(reviewer, tmp_path / "reviewer-site", approved=set(), page_images=False)
    reviewer_overview = json.loads((tmp_path / "reviewer-site/data/overview.json").read_text())
    assert reviewer_overview["results"] is None and reviewer_overview["final_test"] is None


def test_the_final_test_is_summarized_only_once_it_has_been_run(tmp_path):
    """The Results view shows the pooled scores of the final test, and nothing of it before the run is complete."""
    assert demo_app.final_test_summary(tmp_path) is None
    (tmp_path / "benchmark").mkdir()
    record = tmp_path / "benchmark" / "final-evaluation-record.json"
    record.write_text(json.dumps({"status": "started"}))
    report = tmp_path / "results" / "held-out-2026-12-02" / "report.json"
    report.parent.mkdir(parents=True)
    group = lambda right, total: {"components": total, "status_correct": right, "reference_anchors": 10, "matched_anchors": 6}
    report.write_text(json.dumps({"partition_families": ["SECRET-A", "SECRET-B"], "families_scored": {"agent": ["SECRET-A", "SECRET-B"]},
                                  "systems": {"agent": {"families": {"SECRET-A": {"status_correct": 3}},
                                                        "pooled": {"all": group(7, 9), "answers exposed to development": group(2, 3),
                                                                   "answers not directly exposed": group(5, 6), "table": group(4, 5)},
                                                        "citation_accuracy": {"citations": 12, "verified": 12}}}}))
    assert demo_app.final_test_summary(tmp_path) is None  # a run that did not complete is not a result
    record.write_text(json.dumps({"status": "completed"}))
    summary = demo_app.final_test_summary(tmp_path)
    assert summary == {"run_on": "2026-12-02", "components": 9, "trials": 2, "systems": [
        {"key": "agent", "components": 9, "status_correct": 7, "anchors": 10, "anchors_found": 6, "quotations": 12,
         "quotations_verified": 12, "groups": {"seen": [2, 3], "not_seen": [5, 6]}}]}
    assert "SECRET" not in json.dumps(summary)  # counts only: no trial is named
