"""Hosted upload regressions. Set TFL_UPLOAD_SOURCES to run with checksummed original documents."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

import pytest

from test_demo_live import FakeClient, listed, shell_answer, upload
from traceability import demo_live, shell_upload, upload_documents

ROOT = Path(__file__).resolve().parents[1]
SOURCES = os.environ.get("TFL_UPLOAD_SOURCES")


def request(data, query, *outputs):
    client = FakeClient(shell_answer(*outputs))
    status, result = upload(demo_live.make_app(".", client), data, "do=" + query)
    return status, result, client


def test_ranges_are_checked_before_extraction():
    for query in ("read&shell_first=2&shell_last=3", "read&first=1&last=2&shell_first=2&shell_last=3",
                  "read&first=2&last=1", "shell&first=0", "read&last=2.5"):
        status, _, client = request(b"Plan\fTable\fListing", query)
        assert status == 400 and not client.calls
    status, result, _ = request(b"Plan text on page one\fTable\fListing",
                                "read&first=1&last=1&shell_first=2&shell_last=3")
    assert status == 200 and result["sap"]["pages"] == [[1, 1, "Plan text on page one", "pdf_text"]]


def test_separately_saved_copy_of_a_shell_page_has_the_same_digest():
    _, result, _ = request(b"Plan text on page one\fTable 1 Pain\nBaseline", "read")
    _, shell, _ = request(b"Table 1 Pain  Baseline", "shell", listed(page=1, number="1", title="Pain"))
    digest, = shell["digests"]
    assert result["digests"][digest] == 2


def test_other_outputs_cannot_supply_context_or_labels():
    text = b"Table 1 Pain\nBaseline\nTable 2 Other\nWeek 12\nPlacebo\fListing 3 Patients\nPatient No./Treatment"
    item = listed(page=1, number="1", title="Pain", labels=[
        {"kind": "table_row", "label": "Baseline"}, {"kind": "table_row", "label": "Week 12"},
        {"kind": "table_column", "label": "Patient No./Treatment"}, {"kind": "listing_column", "label": "Baseline"}])
    status, result, _ = request(text, "shell", item, listed(page=9))
    assert status == 200
    output, = result["outputs"]
    assert output["labels"] == item["labels"][:1]
    assert output["visit"] == "" and output["treatment_groups"] == []


def test_docx_tables_and_rejections():
    pytest.importorskip("defusedxml")

    def docx(body):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("word/document.xml", body)
        return stream.getvalue()

    xml = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body><w:p><w:r><w:t>Table 1 Pain</w:t></w:r></w:p><w:tbl><w:tr><w:tc>'
           '<w:p><w:r><w:t>Base</w:t><w:t>line</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
    assert demo_live.read_upload(docx(xml), limits=demo_live.SHELL_LIMITS)[0][0][2].split() == ["Table", "1", "Pain", "Baseline"]
    for data in (b"PK\x03\x04broken", docx("<!DOCTYPE x>" + xml), docx("x" * 8_000_001)):
        status, result, client = request(data, "shell")
        assert status == 400 and "DOCX" in result["error"] and not client.calls


def test_scan_and_figure_suggestions():
    pytest.importorskip("pypdf")
    pytest.importorskip("tesserocr")
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1100, 550), "white")
    ImageDraw.Draw(image).text((80, 150), "Figure 1 Blood pressure", fill="black", font=ImageFont.load_default(size=60))
    stream = io.BytesIO()
    image.save(stream, "PDF", resolution=144)
    data = stream.getvalue()
    status, sap, _ = request(data, "read")
    assert status == 200 and sap["ocr_pages"] == [1] and "pressure" in sap["sap"]["pages"][0][2].lower()
    assert sap["passages"][0]["extraction"] == "ocr"
    visual = {"kind": "figure_error_bar", "label": "Vertical bars"}
    status, result, client = request(data, "shell", listed(type="figure", page=1, number="1", title="Blood pressure",
                                                          labels=[visual]))
    assert status == 200 and result["visual_pages"] == [1]
    output, = result["outputs"]
    assert output["suggestions"] == [visual] and output["labels"] == []
    assert client.calls[0]["messages"][0]["content"][-1]["type"] == "image"


def test_the_ocr_language_data_of_a_copy_comes_first(tmp_path):
    carried, installed = tmp_path / "carried", tmp_path / "installed"
    carried.mkdir(), installed.mkdir()
    (installed / upload_documents.LANGUAGE).write_bytes(b"x")
    assert upload_documents.language_data([carried, installed]) == installed
    (carried / upload_documents.LANGUAGE).write_bytes(b"x")
    assert upload_documents.language_data([carried, installed]) == carried
    with pytest.raises(RuntimeError):
        upload_documents.language_data([tmp_path / "absent"])


def test_a_scan_is_read_with_only_the_language_data_a_copy_carries(tmp_path, monkeypatch):
    """A host that bundles only site-packages has the OCR code and not the data the wheel installs under share/."""
    pytest.importorskip("pypdf")
    pytest.importorskip("tesserocr")
    pytest.importorskip("tessdata")
    from PIL import Image, ImageDraw, ImageFont

    carried = tmp_path / upload_documents.CARRIED.name
    carried.mkdir()
    shutil.copyfile(upload_documents.language_data() / upload_documents.LANGUAGE, carried / upload_documents.LANGUAGE)
    monkeypatch.setitem(sys.modules, "tessdata", None)  # importing the data package now fails
    image = Image.new("RGB", (1100, 550), "white")
    ImageDraw.Draw(image).text((80, 150), "Figure 1 Blood pressure", fill="black", font=ImageFont.load_default(size=60))
    stream = io.BytesIO()
    image.save(stream, "PDF", resolution=144)
    # With neither the package's data nor a copy of it, the scan is refused in the words the page shows.
    monkeypatch.setattr(upload_documents, "CARRIED", tmp_path / "absent")
    status, result, _ = request(stream.getvalue(), "read")
    assert status == 400 and "scanned pages" in result["error"]
    monkeypatch.setattr(upload_documents, "CARRIED", carried)
    status, sap, _ = request(stream.getvalue(), "read")
    assert status == 200 and sap["ocr_pages"] == [1] and "pressure" in sap["sap"]["pages"][0][2].lower()


def source(record, suffix):
    data = (Path(SOURCES) / (record["document_id"] + suffix)).read_bytes()
    assert hashlib.sha256(data).hexdigest() == record.get("source_pdf_sha256", record.get("source_sha256"))
    return data


@pytest.mark.skipif(not SOURCES, reason="Set TFL_UPLOAD_SOURCES to the directory of original documents")
@pytest.mark.parametrize("family", [f for f in json.loads((ROOT / "data/source-manifest.json").read_text())["families"]
                                    if f.get("partition") in ("development", "held_out")], ids=lambda f: f["family_id"])
def test_manifest_uploads(family):
    """Replay inventory labels through the validator. No model calls or reference answers."""
    pdf = source(family["sap"], ".pdf")
    first, last = family["sap"]["pdf_pages"]
    status, result, _ = request(pdf, f"read&first={first}&last={last}")
    assert status == 200 and not result["unread_pages"], result.get("error")
    assert [p[0] for p in result["sap"]["pages"]] == list(range(first, last + 1))
    assert result["passages"] and all(first <= p["page"] <= last for p in result["passages"])
    if family["protocol_id"] == "ANB020-004":
        assert 18 in result["ocr_pages"]
        assert "descriptive statistics" in result["sap"]["pages"][18-first][2].lower()
    inventory = ROOT / "benchmark" / family["partition"] / family["family_id"] / "components.jsonl"
    rows = list(map(json.loads, inventory.read_text().splitlines()))
    for shell in family["shells"]:
        if shell["authenticity"] != "authentic":
            continue
        if "pdf_pages" in shell:
            page, end = shell["pdf_pages"]
            data = pdf
        else:
            data = source(shell, ".docx")
            page = end = 6 if family["family_id"] == "NCT02128555" else 5
        labels = list(dict.fromkeys((r["kind"], r["label"]) for r in rows
                                    if r["shell_id"] == shell["document_id"] and r["kind"] in shell_upload.LABEL_KINDS))
        assert labels
        item = dict(type=shell["type"], page=page, labels=[dict(kind=k, label=v) for k, v in labels])
        status, answer, _ = request(data, f"shell&first={page}&last={end}", item)
        assert status == 200, answer.get("error")
        output, = answer["outputs"]
        print(shell["document_id"], len(output["labels"]), "verified of", len(labels), answer["dropped"])
        if shell["type"] == "figure":
            assert answer["visual_pages"] == [page] and output["labels"]
            assert len(output["labels"]) + len(output["suggestions"]) == len(labels)
        else:
            assert output["labels"] == item["labels"]
