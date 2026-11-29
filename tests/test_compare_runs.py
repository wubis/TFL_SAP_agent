import copy
import importlib.util
from pathlib import Path

import pytest

from conftest import METHOD, cited
from test_score_mappings import references

spec = importlib.util.spec_from_file_location(
    "compare_runs", Path(__file__).resolve().parents[1] / "benchmark/compare_runs.py")
compare_runs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare_runs)


def test_component_scores_match_the_reference_rules(entries):
    scores = compare_runs.component_scores(entries, references())
    row = scores["TEST-TABLE-1:ls-mean"]
    assert row["status_correct"] and row["complete"]
    assert (row["anchors"], row["anchors_found"], row["citations"], row["citations_matched"]) == (2, 2, 2, 2)
    assert (row["anchors_quoted"], row["citations_quoting"], row["complete_quoted"]) == (2, 2, True)
    pending = scores["TEST-TABLE-1:population"]
    assert not pending["status_correct"] and not pending["complete"] and pending["anchors_found"] == 0
    no_evidence = scores["TEST-TABLE-1:dash-note"]
    assert not no_evidence["has_reference_evidence"] and not no_evidence["complete"]


def test_totals_report_accuracy_by_reference_status_with_an_interval(entries):
    result = compare_runs.totals(compare_runs.component_scores(entries, references()))
    assert (result["components"], result["status_correct"], result["complete"], result["with_reference_evidence"]) == (3, 1, 1, 2)
    low, high = result["status_interval_95"]
    assert 0 <= low < 1 / 3 < high <= 1
    assert result["by_reference_status"]["supported"]["status_correct"] == 1
    assert result["by_reference_status"]["not_found_in_supplied_sap"]["answered:needs_review"] == 1


def test_paired_comparison_lists_fixed_and_broken_components(entries):
    after = copy.deepcopy(entries)
    after[2]["mapping"]["assessment"] = {"status": "not_found_in_supplied_sap", "rationale": "x", "evidence": [],
                                         "convention_ids": [], "open_questions": []}
    after[0]["mapping"]["assessment"] = {"status": "partially_supported", "rationale": "x", "convention_ids": [],
                                         "open_questions": ["y"], "evidence": [cited(METHOD, "ANCOVA model")]}
    base = compare_runs.component_scores(entries, references())
    other = compare_runs.component_scores(after, references())
    result = compare_runs.paired(base, other)
    assert result["fixed"] == ["TEST-TABLE-1:dash-note"] and result["broken"] == ["TEST-TABLE-1:ls-mean"]
    assert (result["net"], result["sign_test_p"], result["complete_change"]) == (0, 1.0, -1)


def test_sign_test_and_interval_handle_the_edges():
    assert compare_runs.sign_test(0, 0) == 1.0
    assert compare_runs.sign_test(8, 0) == pytest.approx(2 / 2 ** 8)
    assert compare_runs.sign_test(3, 3) == 1.0
    assert compare_runs.wilson(0, 0) == (None, None)
    low, high = compare_runs.wilson(50, 82)
    assert low == pytest.approx(0.502, abs=0.005) and high == pytest.approx(0.708, abs=0.005)


def test_an_incomplete_duplicated_or_padded_run_file_is_refused(entries):
    refs = references()
    compare_runs.require_complete(entries, refs, "run.jsonl")
    for broken in (entries[:1], [*entries, entries[0]]):
        with pytest.raises(ValueError, match="cannot be scored"):
            compare_runs.require_complete(broken, refs, "run.jsonl")
    with pytest.raises(ValueError, match="cannot be scored"):
        compare_runs.require_complete(entries, {**refs, "TEST:another": {}}, "run.jsonl")


def test_unknown_component_and_held_out_family_are_refused(entries):
    with pytest.raises(ValueError, match="No development reference"):
        compare_runs.component_scores(entries, {})
    manifest = {"families": [{"family_id": "HELD", "partition": "held_out"}]}
    with pytest.raises(ValueError, match="not a development family"):
        compare_runs.compare(manifest, [("a", "HELD", Path("x.jsonl"))])


def test_a_run_cut_by_another_extractor_is_not_rescored_against_rebuilt_passages(entries):
    from traceability.retrieval import EXTRACTOR

    scorer = compare_runs.same_extractor
    scorer(entries, "run.jsonl")  # a run that recorded no version is not checked
    scorer([{**item, "run_settings": {"extractor": EXTRACTOR}} for item in entries], "run.jsonl")
    with pytest.raises(ValueError, match="Score the run with the code that made it"):
        scorer([{**item, "run_settings": {"extractor": "an-earlier-version/1"}} for item in entries], "run.jsonl")



def test_the_report_keeps_three_evidence_measures_apart_and_says_what_the_interval_ignores(entries):
    beside = copy.deepcopy(entries)
    beside[0]["mapping"]["assessment"]["evidence"][1]["quote"] = "will be analyzed with an ANCOVA model"
    scores = compare_runs.component_scores(beside, references())
    row = scores["TEST-TABLE-1:ls-mean"]
    # The passage is found, so the passage level is unchanged. The quotation no longer touches the anchor.
    assert (row["anchors_found"], row["anchors_quoted"], row["complete"], row["complete_quoted"]) == (2, 1, True, False)
    results = {"systems": {"run": compare_runs.totals(scores)}, "comparisons": {}}
    text = compare_runs.markdown(results)
    assert "| run | 2/3 (67%) | 1/3 (33%) | 2/2 (100%) | 1 |" in text
    assert "95% interval, one run" in text and "treats the components as independent" in text
    assert "a person has to decide which" in text


def test_majority_needs_more_than_half_of_the_runs():
    right, wrong = {"a": {"status_correct": True}}, {"a": {"status_correct": False}}
    assert compare_runs.majority([right, right, wrong]) == {"a": True}
    assert compare_runs.majority([right, wrong]) == {"a": False}  # a tie is not a majority
