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
    stream = events(f"{server}/api/run?family=TEST&component={component}")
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


def test_spending_cap_and_unknown_components_stop_a_live_run_inside_the_stream(bench, server):
    assert events(f"{server}/api/run?family=TEST&component=nope")[-1] == ("failed", {"error": "Unknown component"})
    bench.budget.spent = bench.budget.max_usd
    kind, data = events(f"{server}/api/run?family=TEST&component=TEST-TABLE-1:population")[-1]
    assert kind == "failed" and "spending cap" in data["error"]
    bench.client = None
    assert "Live runs are off" in events(f"{server}/api/run?family=TEST&component=TEST-TABLE-1:population")[-1][1]["error"]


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
    for path in ("/static/../demo_app.py", "/static/missing.js", "/nothing"):
        with pytest.raises(urllib.error.HTTPError) as missing:
            get(server + path)
        assert missing.value.code == 404


def test_a_sources_folder_without_a_manifest_pdf_is_refused(tmp_path):
    (tmp_path / "other.pdf").write_bytes(b"not the sap")
    manifest = {"families": [{"family_id": "TEST", "partition": "development", "source_status": "verified_pair",
                              "sap": {"source_pdf_sha256": "0" * 64}, "shells": []}]}
    with pytest.raises(ValueError, match="No development SAP PDF"):
        demo_app.Workbench(manifest, tmp_path)
