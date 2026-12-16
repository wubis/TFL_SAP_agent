import copy
import importlib.util
import json
from pathlib import Path

import pytest

from conftest import METHOD, POPULATION, cited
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


def development_folder(tmp_path, monkeypatch, families=("TEST", "TEST-2")):
    """A fictional manifest and reference files for compare(), in a temporary folder."""
    for family_id in families:
        folder = tmp_path / "benchmark/development" / family_id
        folder.mkdir(parents=True)
        (folder / "reference-annotations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in references().values()))
    monkeypatch.setattr(compare_runs, "ROOT", tmp_path)
    return {"families": [{"family_id": family_id, "partition": "development"} for family_id in families]}


def test_the_same_label_and_family_twice_is_refused_whatever_the_order(entries, tmp_path, monkeypatch):
    manifest = development_folder(tmp_path, monkeypatch)
    wrong = copy.deepcopy(entries)
    wrong[0]["mapping"]["assessment"] = {"status": "needs_review", "rationale": "x", "evidence": [], "convention_ids": [],
                                         "open_questions": ["y"]}
    good, bad = tmp_path / "good.jsonl", tmp_path / "bad.jsonl"
    for path, items in ((good, entries), (bad, wrong)):
        path.write_text("".join(json.dumps(item) + "\n" for item in items))
    for order in ((good, bad), (bad, good)):
        with pytest.raises(ValueError, match="Two runs were given for agent on TEST"):
            compare_runs.compare(manifest, [("agent", "TEST", order[0]), ("agent", "TEST", order[1])])
    # One label on two families, and two labels on one family, are what the comparison is for.
    results = compare_runs.compare(manifest, [("agent", "TEST", good), ("agent", "TEST-2", good), ("other", "TEST", bad),
                                              ("other", "TEST-2", bad)])
    assert results["systems"]["agent"]["components"] == 3 and results["comparisons"]["other"]["broken"] == ["TEST-TABLE-1:ls-mean"]
    assert "families_by_system" not in results and "did not run the same components" not in compare_runs.markdown(results)


def test_systems_that_ran_different_components_are_compared_with_a_note(entries, tmp_path, monkeypatch):
    manifest = development_folder(tmp_path, monkeypatch)
    # The second family's components carry other IDs, as two real trials would.
    other_ids = lambda text: text.replace("TEST-TABLE-1", "TEST-TABLE-2")
    path = tmp_path / "benchmark/development/TEST-2/reference-annotations.jsonl"
    path.write_text(other_ids(path.read_text()))
    first, second = tmp_path / "first.jsonl", tmp_path / "second.jsonl"
    first.write_text("".join(json.dumps(item) + "\n" for item in entries))
    second.write_text(other_ids(first.read_text()))
    results = compare_runs.compare(manifest, [("base", "TEST", first), ("base", "TEST-2", second), ("new", "TEST", first)])
    assert (results["systems"]["base"]["components"], results["systems"]["new"]["components"]) == (6, 3)
    assert results["comparisons"]["new"]["shared_components"] == 3
    assert results["families_by_system"] == {"base": ["TEST", "TEST-2"], "new": ["TEST"]}
    text = compare_runs.markdown(results)
    assert "These systems did not run the same components" in text and "uses only the components both systems ran" in text


def test_the_verified_quotation_column_is_named_for_the_passage_level_check_it_reports(entries):
    """A link cites one passage and quotes another passage of the same page. The page holds the words. The cited passage does not."""
    crossed = copy.deepcopy(entries)
    crossed[0]["retrieval"]["candidates"].append(
        {"passage_id": "TEST-SAP-v1:p9:2", "page": 9, "text": "Sensitivity analyses repeat the model on observed cases."})
    crossed[0]["mapping"]["assessment"]["evidence"][1] = {"passage_id": METHOD[0], "page": 9, "section": "7.2",
                                                          "quote": "repeat the model on observed cases"}
    scores = compare_runs.component_scores(crossed, references())
    assert (scores["TEST-TABLE-1:ls-mean"]["citations"], scores["TEST-TABLE-1:ls-mean"]["unverified"]) == (2, 1)
    text = compare_runs.markdown({"systems": {"run": compare_runs.totals(scores)}, "comparisons": {}})
    assert "| Quotations verified in the cited passage |" in text and "on the cited page |" not in text
    assert "| 1/2 (50%) | 0 |" in text
    assert "`benchmark/evaluate.py` reports the page-level check" in text
    # The page-level check of evaluate.py accepts the same link, so the two counts are different measures.
    spec = importlib.util.spec_from_file_location("evaluate", Path(__file__).resolve().parents[1] / "benchmark/evaluate.py")
    evaluate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluate)
    page_text = {4: POPULATION[3], 9: METHOD[3] + " Sensitivity analyses repeat the model on observed cases."}
    assert evaluate.citation_counts(crossed, ({}, page_text)) == {"citations": 2, "verified_citations": 2}
