"""Consistency checks on saved evidence, on a fictional two-page SAP. The scorers' own behavior is pinned beside them."""

import copy
import importlib.util
from pathlib import Path

from traceability.sap_text import NOT_FOUND_TEXT

from conftest import SAP_ID, SAP_VERSION, entry

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "benchmark" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validation, scorer, evaluate = load("evidence_validation"), load("score_development_mappings"), load("evaluate")
FIRST, SECOND = "TEST-SAP-v1:p1:1", "TEST-SAP-v1:p1:2"
PAGE_ONE = ("Missing values are imputed by the last observation carried forward.", "Sensitivity analyses repeat the model on observed cases.")
PAGE_TWO = "Visits are scheduled every four weeks, with the last observation carried forward where a visit is missed."
SAP = ({FIRST: PAGE_ONE[0], SECOND: PAGE_ONE[1], "TEST-SAP-v1:p2:1": PAGE_TWO}, {1: " ".join(PAGE_ONE), 2: "Dosing is weekly."})


def run_entry(passage_id, page, quote, candidates=None):
    item = entry("imputation", "footnote", "Missing values: LOCF")
    item["retrieval"]["candidates"] = candidates or [
        {"passage_id": FIRST, "page": 1, "text": PAGE_ONE[0]}, {"passage_id": SECOND, "page": 1, "text": PAGE_ONE[1]}]
    item["mapping"]["assessment"] = {"status": "supported", "rationale": "x", "convention_ids": [], "open_questions": [],
                                     "evidence": [{"passage_id": passage_id, "page": page, "section": "5.1", "quote": quote}]}
    return item


def reference(page):
    return {"component_id": "TEST-TABLE-1:imputation", "sap_id": SAP_ID, "sap_version": SAP_VERSION, "evidence_groups": [],
            "assessment": {"status": "supported", "evidence": [{"passage_id": "r1", "page": page, "quote": "last observation carried forward"}]}}


def test_a_link_that_names_a_passage_of_one_page_and_the_number_of_another_is_listed():
    entries = [run_entry(FIRST, 2, "last observation carried forward")]
    # Pinned: the page check fails and the passage-level scorer still counts the link when the anchor is on page 2.
    assert evaluate.citation_counts(entries, SAP)["verified_citations"] == 0
    facts = scorer.evidence_facts(entries[0]["mapping"]["assessment"], reference(2), scorer.trusted_sources(entries[0]["retrieval"]["candidates"], SAP))
    assert (facts["matched"], facts["quoted"], facts["unverified"]) == ({"r1"}, {"r1"}, 0)
    found = validation.page_passage_disagreements(entries, SAP)
    assert [row["problem"] for row in found] == [validation.PAGE_DIFFERS, validation.PASSAGE_ONLY]
    assert (found[0]["link_page"], found[0]["passage_page"], found[0]["component_id"]) == (2, 1, "TEST-TABLE-1:imputation")
    assert validation.run_warnings(entries, SAP) == {
        "links_whose_page_differs_from_their_passage": 1, "links_verified_in_the_passage_and_not_on_the_page": 1}
    # Without the SAP only the page numbers can be compared.
    assert [row["problem"] for row in validation.page_passage_disagreements(entries)] == [validation.PAGE_DIFFERS]
    consistent = [run_entry(FIRST, 1, "last observation carried forward")]
    assert validation.page_passage_disagreements(consistent, SAP) == [] and validation.run_warnings(consistent, SAP) == {}


def test_the_page_of_a_passage_comes_from_its_id_or_else_from_its_candidate_record():
    assert validation.passage_page("TEST-SAP-v1:p12:ocr:3") == 12
    assert validation.passage_page("fictional-id", [{"passage_id": "fictional-id", "page": 7}]) == 7
    assert validation.passage_page("fictional-id") is None


def test_a_quotation_of_another_passage_on_the_same_page_passes_the_page_check_only():
    """The two verified-quotation counts differ: evaluate.py checks the page, the comparison checks the passage."""
    entries = [run_entry(FIRST, 1, "repeat the model on observed cases")]
    assert evaluate.citation_counts(entries, SAP)["verified_citations"] == 1
    facts = scorer.evidence_facts(entries[0]["mapping"]["assessment"], reference(1), scorer.trusted_sources(entries[0]["retrieval"]["candidates"], SAP))
    assert facts["unverified"] == 1
    assert validation.page_passage_disagreements(entries, SAP) == []


def test_a_link_verified_against_the_placeholder_of_a_missing_quotation_is_listed():
    placeholder = {"passage_id": "TEST-SAP-v1:p1:unverified:1", "page": 1, "text": NOT_FOUND_TEXT}
    entries = [run_entry(placeholder["passage_id"], 1, "SAP page", [placeholder])]
    # Pinned: without the SAP the placeholder sentence is trusted like passage text. With it the record is dropped.
    assert evaluate.citation_counts(entries)["verified_citations"] == 1
    assert scorer.trusted_sources([placeholder], SAP) == {}
    assert validation.placeholder_links(entries) == [
        {"component_id": "TEST-TABLE-1:imputation", "passage_id": placeholder["passage_id"], "quote": "SAP page"}]
    assert validation.run_warnings(entries) == {"links_verified_against_a_placeholder_record": 1}
    assert "links_verified_against_a_placeholder_record" not in validation.run_warnings(entries, SAP)
    honest = [run_entry(placeholder["passage_id"], 1, "words the SAP never had", [placeholder])]
    assert validation.placeholder_links(honest) == []


def test_retrieval_candidates_are_compared_with_the_sap():
    record = lambda *candidates: {"TEST-TABLE-1:imputation": {"candidates": list(candidates)}}
    same = {"passage_id": FIRST, "page": 1, "text": PAGE_ONE[0]}
    span = {"passage_id": "TEST-SAP-v1:p1:span:0-4:abc", "page": 1, "text": "repeat the model on observed cases"}
    assert validation.retrieval_text_differences(record(same, span), SAP) == []
    stale = {**same, "text": "zzz last observation carried forward zzz"}
    unknown = {"passage_id": "TEST-SAP-v1:p1:9", "page": 1, "text": "text that is in no SAP"}
    found = validation.retrieval_text_differences(record(stale, unknown), SAP)
    assert [(row["passage_id"], row["problem"]) for row in found] == [
        (FIRST, "the text differs from the rebuilt passage"),
        ("TEST-SAP-v1:p1:9", "the passage ID is unknown and the text is not on the page it names")]
    # Pinned: the retrieval scorer takes the stale text as it is.
    retrieval = load("score_development_retrieval")
    result = {"TEST-TABLE-1:imputation": {"sap_id": SAP_ID, "sap_version": SAP_VERSION, "candidates": [stale]}}
    annotation = copy.deepcopy(reference(1))
    assert retrieval.coverage({"TEST-TABLE-1:imputation": annotation}, result, 1)["matched_citation_anchors"] == 1


def test_the_command_reads_development_families_only_and_prints_each_problem(tmp_path, monkeypatch, capsys):
    import json
    import sys

    import pytest
    (tmp_path / "data").mkdir()
    (tmp_path / "data/source-manifest.json").write_text(json.dumps({"families": [
        {"family_id": "TEST", "partition": "development"}, {"family_id": "TEST-HELD", "partition": "held_out"}]}))
    run = tmp_path / "run.jsonl"
    run.write_text(json.dumps(run_entry(FIRST, 2, "last observation carried forward")) + "\n")
    monkeypatch.setattr(validation, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["evidence_validation.py", "--family", "TEST", "--run", str(run)])
    validation.main()
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert rows[0]["check"] == "page and passage" and rows[0]["problem"] == validation.PAGE_DIFFERS
    assert rows[-1] == {"check": "run summary", "checked_against": "passage text in the run file",
                        "links_whose_page_differs_from_their_passage": 1}
    for arguments, message in ((["--family", "TEST-HELD", "--run", str(run)], "Select a development family"),
                               (["--family", "TEST", "--retrieval", str(run)], "--retrieval needs --pdf")):
        monkeypatch.setattr(sys, "argv", ["evidence_validation.py", *arguments])
        with pytest.raises(SystemExit) as stop:
            validation.main()
        assert stop.value.code == 2 and message in capsys.readouterr().err
