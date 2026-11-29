import importlib.util
from pathlib import Path

from traceability.retrieval import trial_name

spec = importlib.util.spec_from_file_location(
    "development_report", Path(__file__).resolve().parents[1] / "benchmark/development_report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def facts(reference, answered, anchors=1, found=1, complete=True, citations=1, unverified=0, quoted=None):
    quoted = found if quoted is None else quoted
    return {"reference_status": reference, "status": answered, "status_correct": reference == answered, "anchors": anchors,
            "anchors_found": found, "has_reference_evidence": anchors > 0, "complete": complete, "citations": citations,
            "unverified": unverified, "citations_where_reference_has_none": 0, "handed_off": False,
            "anchors_quoted": quoted, "citations_quoting": quoted, "complete_quoted": complete and quoted == found}


def test_repeats_are_averaged_and_each_run_is_kept():
    first = {"a": facts("supported", "supported"), "b": facts("needs_review", "supported", found=0, complete=False),
             "c": facts("not_found_in_supplied_sap", "not_found_in_supplied_sap", anchors=0, found=0, complete=False, citations=0)}
    second = {**first, "b": facts("needs_review", "needs_review", unverified=1)}
    summary = report.summarize([first, second])
    assert summary["status"] == {"mean": 2.5, "total": 3, "runs": [2, 3]}
    assert summary["anchors"] == {"mean": 1.5, "total": 2, "runs": [1, 2]}
    assert summary["complete"]["total"] == 2 and summary["unverified"] == {"mean": 0.5, "runs": [0, 1]}
    only_review = report.summarize([first, second], lambda item: item["reference_status"] == "needs_review")
    assert only_review["status"] == {"mean": 0.5, "total": 1, "runs": [0, 1]}
    assert report.cell([4, 4, 4], 8) == {"mean": 4, "total": 8, "runs": [4, 4, 4]}


def test_evidence_is_reported_at_the_passage_level_and_at_the_quotation_level():
    # One component: the reference passage is found, and the quotation sits beside the anchor without touching it.
    beside = {"a": facts("supported", "supported", quoted=0), "b": facts("supported", "supported", citations=2)}
    summary = report.summarize([beside])
    assert summary["anchors"] == {"mean": 2, "total": 2, "runs": [2]}
    assert summary["quoted"] == {"mean": 1, "total": 2, "runs": [1]}
    assert summary["complete"]["mean"] == 2 and summary["complete_quoted"]["mean"] == 1
    # Three quotations, all verified. One overlaps a reference anchor, so two are left for a person to judge.
    assert summary["verified"] == {"runs": ["3/3"]} and summary["unaccounted"]["mean"] == 2


def test_two_systems_are_compared_run_against_run_and_by_majority_without_an_interval():
    def scores(*right):
        return {name: facts("supported", "supported" if name in right else "needs_review") for name in "abcde"}

    agent = [scores("a", "b", "c", "d"), scores("a", "b", "c"), scores("a", "b", "c", "d")]
    baseline = [scores("a", "b", "e"), scores("a", "b", "e"), scores("a", "e")]
    family_of = {"a": "T1", "b": "T1", "c": "T1", "d": "T2", "e": "T2"}
    result = report.paired_repeats(agent, baseline, family_of)
    # Nine run pairs. The agent has 4, 3, 4 right and the baseline 3, 3, 2.
    assert (result["run_pairs"], result["difference_min"], result["difference_max"]) == (9, 0, 2)
    assert result["difference_mean"] == 1.0 and result["run_pairs_where_first_leads"] == 7
    # By majority of runs: the agent alone gets c and d, the baseline alone gets e.
    assert result["only_first_right"] == ["c", "d"] and result["only_second_right"] == ["e"] and result["sign_test_p"] == 1.0
    assert result["by_trial"] == {"T1": 1.3, "T2": -0.3}
    assert "interval" not in " ".join(result)


def test_cells_print_with_their_runs():
    assert report.show(None) == "no judgment"
    assert report.show({"mean": 74, "total": 82, "runs": [74, 74, 74]}) == "74/82 (runs: 74, 74, 74)"
    assert report.show({"mean": 85, "total": 120, "runs": [85]}) == "85/120"


def test_markdown_has_every_section_of_the_results():
    rate = {"mean": 1, "total": 2, "runs": [1]}
    results = {
        "summary": "Summary line.", "components": 2, "trials": 1, "generated_on": "2026-11-29",
        "headline": [{"key": "keyword_search", "label": "Keyword search", "runs": 1, "status": None, "anchors": rate,
                      "complete": rate, "unverified": None},
                     {"key": "llm_baseline", "label": "LLM", "runs": 1, "status": rate, "anchors": rate, "complete": rate,
                      "unverified": {"mean": 0, "runs": [0]}, "status_range": [1, 1], "quoted": rate, "complete_quoted": rate,
                      "verified": {"runs": ["2/2"]}, "unaccounted": {"mean": 1, "total": None, "runs": [1]}},
                     {"key": "agent", "label": "Agent", "runs": 1, "status": rate, "anchors": rate, "complete": rate,
                      "unverified": {"mean": 0, "runs": [0]}, "status_range": [1, 2], "quoted": rate, "complete_quoted": rate,
                      "verified": {"runs": ["3/3"]}, "unaccounted": {"mean": 1, "total": None, "runs": [1]}}],
        "comparisons": [{"first": "Agent", "second": "LLM", "run_pairs": 1, "difference_min": 0, "difference_max": 1,
                         "difference_mean": 0.5, "run_pairs_where_first_leads": 1, "only_first_right": ["a"],
                         "only_second_right": [], "sign_test_p": 1.0, "by_trial": {"T": 0.5}}],
        "trial_labels": {"T": "TRIAL"},
        "by_reference_status": {"statuses": [{"key": "supported", "components": 2}],
                                "systems": [{"label": "Agent", "cells": {"supported": rate}}]},
        "by_trial": {"trials": [{"key": "T", "label": "TRIAL", "components": 2}], "systems": [{"label": "Agent", "cells": {"T": rate}}]},
        "by_output_type": {"types": [{"key": "figure", "components": 2}],
                           "systems": [{"label": "Agent", "status": {"figure": rate}, "anchors": {"figure": rate}}]},
        "ablations": [{"label": "No conflict check", "status": rate, "anchors": rate, "note": "What it shows."}],
        "history": [{"label": "First run", "llm_baseline": "1", "agent": "1", "note": "Start."}],
        "failures": [{"label": "Median", "kind": "table_row", "trial": "TRIAL", "reference_status": "partially_supported",
                      "agent": ["supported"]}],
        "notes": {key: f"Note on {key}." for key in ("headline", "by_reference_status", "by_trial", "by_output_type", "ablations",
                                                         "history", "failures")},
    }
    text = report.markdown(results)
    for expected in ("| Keyword search | 1 | no judgment | 1/2 | 1/2 | none cited |", "| supported | 2 | 1/2 |", "| TRIAL | 2 | 1/2 |", "| figure | 2 | 1/2 | 1/2 |",
                     "| No conflict check | 1/2 | 1/2 | What it shows. |", "| First run | 1 | 1 | Start. |",
                     "| Median | table_row | TRIAL | partially_supported | supported |", "Note on failures.",
                     "| Agent against LLM | 1 to 2 against 1 to 1 | +0 to +1, mean +0.5, first ahead in 1 of 1 pairs | 1 | 0 | 1.00 | TRIAL +0.5 |",
                     "No confidence interval is given.", "| Agent | 1/2 | 1/2 | 1/2 | 3/3 | 1 |"):
        assert expected in text
    assert "95%" not in text


def test_trial_name_prefers_a_one_word_study_name():
    assert trial_name({"family_id": "X1", "study_name": "TARVA", "protocol_id": "ISRCTN60672307"}) == "TARVA"
    assert trial_name({"family_id": "X2", "study_name": "ANB020 in severe eosinophilic asthma", "protocol_id": "ANB020-004"}) == "ANB020-004"
    assert trial_name({"family_id": "X3"}) == "X3"
