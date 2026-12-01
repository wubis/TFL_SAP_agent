"""Applying a reviewer's status changes to reference annotations, on fictional records."""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("apply_review", ROOT / "benchmark/apply_review.py")
apply_review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply_review)

PASSAGE = {"passage_id": "p-rule", "section": "7.1 Summaries", "page": 3, "quote": "summaries comprise the number of observations"}


def record(key, status, evidence=True, questions=(), tags=None):
    found = status == "not_found_in_supplied_sap"
    item = {"record_type": "reference_annotation", "component_id": f"FAM-TABLE-1:{key}", "sap_id": "FAM-SAP", "sap_version": "1",
            "assessment": {"status": status, "rationale": "Earlier reading.", "evidence": [] if found or not evidence else [PASSAGE],
                           "convention_ids": [], "open_questions": list(questions)},
            "evidence_groups": [] if found or not evidence else [{"claim": "rule", "alternatives": [["p-rule"]]}],
            "review_state": "reviewed", "review_note": "Earlier note."}
    if tags:
        item["challenge_cases"] = tags
    return item


@pytest.fixture
def root(tmp_path):
    (tmp_path / "schemas").mkdir()
    shutil.copy(ROOT / "schemas/traceability.schema.json", tmp_path / "schemas")
    (tmp_path / "data").mkdir()
    (tmp_path / "data/source-manifest.json").write_text(json.dumps({"families": [
        {"family_id": "FAM", "partition": "development"}, {"family_id": "HELD", "partition": "held_out"}]}))
    folder = tmp_path / "benchmark/development/FAM"
    folder.mkdir(parents=True)
    records = [record("a", "partially_supported", questions=["What about the percentage?"], tags=["incomplete_specification"]),
               record("b", "partially_supported", questions=["Old question."]),
               record("c", "not_found_in_supplied_sap"),
               record("d", "supported")]
    (folder / "reference-annotations.jsonl").write_text("".join(json.dumps(item) + "\n" for item in records))
    return tmp_path


def changes(tmp_path, *entries):
    path = tmp_path / "changes.json"
    path.write_text(json.dumps({"reviewer": "A. Reviewer", "date": "2026-12-01", "note": "A check.", "changes": list(entries)}))
    return path


def entry(key, before, after, partition="development", **more):
    return {"partition": partition, "component_id": f"FAM-TABLE-1:{key}", "from": before, "to": after,
            "reason": f"Reason for {key}.", "annotator_tags": [], **more}


def records(root):
    path = root / "benchmark/development/FAM/reference-annotations.jsonl"
    return {json.loads(line)["component_id"].split(":")[1]: json.loads(line) for line in path.read_text().splitlines()}


def test_changes_are_applied_with_the_reviewers_reason_and_name(root):
    before = records(root)
    path = changes(root, entry("a", "partially_supported", "not_found_in_supplied_sap", annotator_tags=["similar_analysis_different_population"]),
                   entry("b", "partially_supported", "supported"),
                   {"partition": "held_out", "component_id": "HELD-TABLE-1:x", "from": "supported", "to": "needs_review", "reason": "r"})
    report = apply_review.apply(root, path, "development", write=True)
    assert report["refused"] == [] and report["written"] and [item["component_id"] for item in report["changed"]] == [
        "FAM-TABLE-1:a", "FAM-TABLE-1:b"]
    after = records(root)
    a, b = after["a"], after["b"]
    # Not found drops the evidence and the questions. The judged tag is kept, the old derived one is left for challenge_tags.py.
    assert a["assessment"] == {"status": "not_found_in_supplied_sap", "rationale": "Reason for a.", "evidence": [],
                               "convention_ids": [], "open_questions": []} and a["evidence_groups"] == []
    assert a["challenge_cases"] == ["similar_analysis_different_population", "incomplete_specification"]
    assert a["review_note"] == ("A. Reviewer reviewed this record on 2026-12-01 and changed its status from "
                                "partially_supported to not_found_in_supplied_sap.")
    # Supported keeps its evidence and drops the question written for the old status.
    assert b["assessment"]["status"] == "supported" and b["assessment"]["evidence"] == [PASSAGE] and b["assessment"]["open_questions"] == []
    assert after["c"] == before["c"] and after["d"] == before["d"]  # records not listed are left as they were
    saved = json.loads((root / "benchmark/development/review-2026-12-01.json").read_text())
    assert saved["reviewer"] == "A. Reviewer" and [item["component_id"] for item in saved["changes"]] == ["FAM-TABLE-1:a", "FAM-TABLE-1:b"]


def test_nothing_is_written_when_any_entry_cannot_be_applied(root):
    before = (root / "benchmark/development/FAM/reference-annotations.jsonl").read_text()
    path = changes(root, entry("b", "partially_supported", "supported"),
                   entry("c", "supported", "needs_review"),             # written from another status
                   entry("d", "supported", "partially_supported"),      # needs an open question the record lacks
                   entry("zz", "supported", "needs_review"))            # no such record
    report = apply_review.apply(root, path, "development", write=True)
    refused = {item["component_id"].split(":")[1]: " ".join(item["problems"]) for item in report["refused"]}
    assert "written from supported" in refused["c"] and "needs an open question" in refused["d"] and "no reference record" in refused["zz"]
    assert report["written"] is False and (root / "benchmark/development/FAM/reference-annotations.jsonl").read_text() == before
    assert not (root / "benchmark/development/review-2026-12-01.json").exists()
    bad_tag = changes(root, entry("b", "partially_supported", "supported", annotator_tags=["incomplete_specification"]))
    assert "annotator_tags may hold only" in apply_review.apply(root, bad_tag, "development")["refused"][0]["problems"][0]
    with pytest.raises(ValueError, match="no entry for the held_out partition"):
        apply_review.apply(root, changes(root, entry("b", "partially_supported", "supported")), "held_out")


def test_a_supplement_gives_what_the_new_status_needs(root):
    path = changes(root, entry("c", "not_found_in_supplied_sap", "needs_review"))
    refused = apply_review.apply(root, path, "development")["refused"][0]["problems"]
    assert "needs an open question" in " ".join(refused)
    supplement = root / "supplement.jsonl"
    supplement.write_text(json.dumps({"component_id": "FAM-TABLE-1:c", "evidence": [PASSAGE],
                                      "evidence_groups": [{"claim": "the rule the label departs from", "alternatives": [["p-rule"]]}],
                                      "open_questions": ["May the table leave out a visit?"]}) + "\n")
    report = apply_review.apply(root, path, "development", write=True, supplement=supplement)
    assert report["written"] and records(root)["c"]["assessment"]["evidence"] == [PASSAGE]
    assert records(root)["c"]["assessment"]["open_questions"] == ["May the table leave out a visit?"]
    stray = root / "stray.jsonl"
    stray.write_text(json.dumps({"component_id": "FAM-TABLE-1:d"}) + "\n")
    with pytest.raises(ValueError, match="does not change"):
        apply_review.apply(root, path, "development", supplement=stray)
