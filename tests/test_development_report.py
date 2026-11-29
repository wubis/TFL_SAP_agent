import importlib.util
from pathlib import Path

from traceability.retrieval import trial_name

spec = importlib.util.spec_from_file_location(
    "development_report", Path(__file__).resolve().parents[1] / "benchmark/development_report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def facts(reference, answered, anchors=1, found=1, complete=True, citations=1, unverified=0):
    return {"reference_status": reference, "status": answered, "status_correct": reference == answered, "anchors": anchors,
            "anchors_found": found, "has_reference_evidence": anchors > 0, "complete": complete, "citations": citations,
            "unverified": unverified, "citations_where_reference_has_none": 0, "handed_off": False}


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
                     {"key": "agent", "label": "Agent", "runs": 1, "status": rate, "anchors": rate, "complete": rate,
                      "unverified": {"mean": 0, "runs": [0]}}],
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
                     "| Median | table_row | TRIAL | partially_supported | supported |", "Note on failures."):
        assert expected in text


def test_trial_name_prefers_a_one_word_study_name():
    assert trial_name({"family_id": "X1", "study_name": "TARVA", "protocol_id": "ISRCTN60672307"}) == "TARVA"
    assert trial_name({"family_id": "X2", "study_name": "ANB020 in severe eosinophilic asthma", "protocol_id": "ANB020-004"}) == "ANB020-004"
    assert trial_name({"family_id": "X3"}) == "X3"
