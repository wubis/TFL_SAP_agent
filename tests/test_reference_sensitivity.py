"""A reference defect's effect is reported separately; no frozen score is rewritten."""

import copy
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("reference_sensitivity", Path(__file__).resolve().parents[1] / "benchmark/reference_sensitivity.py")
sensitivity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sensitivity)


def test_exclusion_counts_occurrences_and_keeps_valid_alternatives_and_statuses():
    def reference(name, alternatives):
        return {"component_id": name, "assessment": {"evidence": [{"passage_id": key} for key in {p for a in alternatives for p in a}]},
                "evidence_groups": [{"alternatives": alternatives}]}
    references = [reference("F:one", [["bad"]]), reference("F:two", [["bad"], ["good"]]), reference("F:three", [["good"]])]
    score = {"reference_anchors": 4, "matched_anchors": 2, "complete_components": 1, "components_with_citations": 3, "status_correct": 2}
    report = {"systems": {"agent": {"pooled": {"all": score}, "families": {"F": score}}}}
    report["retrieval"] = {"keyword_search": {"pooled": {"10": {"matched_citation_anchors": 1,
        "total_citation_anchors": 4, "complete_components": 1, "components_with_citations": 3}}}}
    original = copy.deepcopy((report, references))
    result = sensitivity.analyze(report, references, "F", ["bad"])
    assert result["anchor_occurrences"] == 2 and result["components_unable_to_complete_under_exclusion"] == 1
    assert result["systems"]["agent"]["all"] == {
        "original": {"anchors": [2, 4], "complete_evidence": [1, 3]},
        "conditional_exclusion": {"anchors": [2, 2], "complete_evidence": [1, 2]},
        "anchor_only_repair_bounds": {"anchors_found": [2, 4], "complete_components": [1, 2]}}
    assert result["systems"]["agent"]["status_correct_unchanged"] == 2
    assert result["retrieval"]["keyword_search"][0]["k"] == 10
    assert result["retrieval"]["keyword_search"][0]["conditional_exclusion"] == {"anchors": [1, 2], "complete_evidence": [1, 2]}
    assert (report, references) == original
    with pytest.raises(ValueError, match="only anchors"):
        sensitivity.analyze(report, references, "F", ["unknown"])
    score["matched_anchors"] = 4
    with pytest.raises(ValueError, match="unchanged numerators"):
        sensitivity.analyze(report, references, "F", ["bad"])
