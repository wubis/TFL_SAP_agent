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
    family = {"family_id": "FAM", "partition": "development",
              "sap": {"document_id": "FAM-SAP", "version": "1", "pdf_pages": [1, 5]},
              "shells": [{"document_id": "FAM-TABLE-1", "version": "1", "linked_sap_id": "FAM-SAP", "authenticity": "authentic"}]}
    (tmp_path / "data/source-manifest.json").write_text(json.dumps({"families": [
        family, {"family_id": "HELD", "partition": "held_out"}]}))
    folder = tmp_path / "benchmark/development/FAM"
    folder.mkdir(parents=True)
    (tmp_path / "benchmark/display-conventions.json").write_text(json.dumps({"conventions": [
        {"convention_id": "approved-rule", "status": "approved", "applies_to": "all_shells"},
        {"convention_id": "waiting-rule", "status": "proposed", "applies_to": "all_shells"}]}))
    context = {"population": None, "endpoint": None, "visit": None, "treatment_groups": [], "surrounding_labels": []}
    (folder / "components.jsonl").write_text("".join(json.dumps({
        "record_type": "component", "component_id": f"FAM-TABLE-1:{key}", "family_id": "FAM", "shell_id": "FAM-TABLE-1",
        "shell_version": "1", "locator": "row", "kind": "table_row", "label": key, "context": context}) + "\n" for key in "abcd"))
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


def test_a_supplement_whose_evidence_and_groups_disagree_is_refused(root):
    """The schema accepts a record whose evidence groups name passages the record does not cite. The script must not."""
    before = (root / "benchmark/development/FAM/reference-annotations.jsonl").read_text()
    path = changes(root, entry("c", "not_found_in_supplied_sap", "needs_review"))
    supplement = root / "supplement.jsonl"

    def supplied(evidence, groups):
        supplement.write_text(json.dumps({"component_id": "FAM-TABLE-1:c", "evidence": evidence, "evidence_groups": groups,
                                          "open_questions": ["May the table leave out a visit?"]}) + "\n")
        return apply_review.apply(root, path, "development", write=True, supplement=supplement)

    other = {**PASSAGE, "passage_id": "p-other"}
    for evidence, groups, expected in (
            ([PASSAGE], [{"claim": "rule", "alternatives": [["p-other"]]}], "inconsistent evidence groups"),   # a group names a passage not cited
            ([PASSAGE, other], [{"claim": "rule", "alternatives": [["p-rule"]]}], "inconsistent evidence groups"),  # a cited passage in no group
            ([PASSAGE], [], "inconsistent evidence groups"),
            ([{**PASSAGE, "page": 9}], [{"claim": "rule", "alternatives": [["p-rule"]]}], "page outside the selected SAP"),
            # The same passage ID with another quote than record a already holds under that ID.
            ([{**PASSAGE, "quote": "another quotation"}], [{"claim": "rule", "alternatives": [["p-rule"]]}], "inconsistent locations or quotes")):
        report = supplied(evidence, groups)
        assert report["written"] is False and expected in report["refused"][0]["problems"][0], expected
        assert (root / "benchmark/development/FAM/reference-annotations.jsonl").read_text() == before
        assert not list((root / "benchmark/development").glob("review-*.json"))
    # The consistent supplement is accepted.
    assert supplied([PASSAGE], [{"claim": "rule", "alternatives": [["p-rule"]]}])["written"] is True

    twice = root / "twice.jsonl"
    twice.write_text((json.dumps({"component_id": "FAM-TABLE-1:c", "open_questions": ["one"]}) + "\n") * 2)
    with pytest.raises(ValueError, match="twice in the supplement"):
        apply_review.apply(root, path, "development", supplement=twice)


def test_a_record_that_uses_a_proposed_convention_is_refused(root):
    path = root / "benchmark/development/FAM/reference-annotations.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[2]["assessment"]["convention_ids"] = ["waiting-rule"]  # record c, which is not found and has no evidence
    path.write_text("".join(json.dumps(item) + "\n" for item in records))
    report = apply_review.apply(root, changes(root, entry("b", "partially_supported", "supported")), "development", write=True)
    assert report["written"] is False and "proposed and not approved" in report["refused"][0]["problems"][0]


def test_a_failed_write_leaves_every_file_as_it_was(root, monkeypatch):
    """Two families change. The second replacement fails, so the first is put back and no review file is left."""
    second = root / "benchmark/development/FAM2"
    second.mkdir()
    first = root / "benchmark/development/FAM"
    for name in ("components.jsonl", "reference-annotations.jsonl"):
        (second / name).write_text((first / name).read_text().replace("FAM-", "FAM2-").replace('"FAM"', '"FAM2"'))
    manifest = json.loads((root / "data/source-manifest.json").read_text())
    manifest["families"].append(json.loads(json.dumps(manifest["families"][0]).replace("FAM-", "FAM2-").replace('"FAM"', '"FAM2"')))
    (root / "data/source-manifest.json").write_text(json.dumps(manifest))
    before = {path: path.read_text() for path in (first / "reference-annotations.jsonl", second / "reference-annotations.jsonl")}
    path = changes(root, entry("b", "partially_supported", "supported"),
                   {**entry("b", "partially_supported", "supported"), "component_id": "FAM2-TABLE-1:b"})
    real, calls = apply_review.os.replace, []

    def failing(source, target):
        calls.append(target)
        if len(calls) == 2:
            raise OSError("No space left on device")
        return real(source, target)

    monkeypatch.setattr(apply_review.os, "replace", failing)
    with pytest.raises(OSError, match="No space left"):
        apply_review.apply(root, path, "development", write=True)
    assert len(calls) == 2 and {target: target.read_text() for target in before} == before
    assert not list((root / "benchmark/development").rglob("*.review-tmp")) and not list((root / "benchmark/development").glob("review-*.json"))
    monkeypatch.setattr(apply_review.os, "replace", real)
    assert apply_review.apply(root, path, "development", write=True)["written"] is True
    assert all(target.read_text() != text for target, text in before.items())
