"""The development breakdown: equal-trial means, partially supported labels by kind, and pages of evidence needed."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("development_breakdown", ROOT / "benchmark" / "development_breakdown.py")
breakdown = importlib.util.module_from_spec(spec)
spec.loader.exec_module(breakdown)


def component(family, name, kind, label):
    return {"component_id": f"{family}:{name}", "family_id": family, "kind": kind, "label": label}


def reference(family, name, status, evidence=(), groups=()):
    """A fictional reference. Evidence is (anchor, page) pairs, and each group is a list of alternative anchor sets."""
    return {"component_id": f"{family}:{name}",
            "assessment": {"status": status, "evidence": [{"passage_id": anchor, "page": page} for anchor, page in evidence]},
            "evidence_groups": [{"claim": "fictional", "alternatives": alternatives} for alternatives in groups]}


def write_family(folder, family, components, references):
    (folder / family).mkdir(parents=True)
    (folder / family / "components.jsonl").write_text("".join(json.dumps(item) + "\n" for item in components), encoding="utf-8")
    (folder / family / "reference-annotations.jsonl").write_text("".join(json.dumps(item) + "\n" for item in references), encoding="utf-8")


def fictional_report():
    """Two trials of 8 and 2 components, two runs. The second system is ahead when pooled and behind with equal trial weight."""
    def cells(big, small):
        return {"BIG": {"total": 8, "runs": big}, "SMALL": {"total": 2, "runs": small}}
    return {"trial_labels": {"BIG": "Big trial", "SMALL": "Small trial"},
            "by_trial": {"trials": [{"key": "BIG", "label": "Big trial", "components": 8}, {"key": "SMALL", "label": "Small trial", "components": 2}],
                         "systems": [{"label": "First", "cells": cells([6, 6], [2, 2])}, {"label": "Second", "cells": cells([8, 7], [1, 1])}]}}


def fictional_families(tmp_path):
    big = [component("BIG", f"c{number}", "table_row", "Median" if number < 3 else f"Row {number}") for number in range(8)]
    big_references = [reference("BIG", "c0", "partially_supported", [("a", 4)], [[["a"]]]),
                      reference("BIG", "c1", "partially_supported", [("a", 4), ("b", 9)], [[["a"]], [["b"]]]),
                      reference("BIG", "c2", "partially_supported", [("a", 4), ("b", 9), ("c", 4)], [[["a"]], [["b"], ["c"]]]),
                      reference("BIG", "c3", "supported", [("a", 4), ("b", 4)], [[["a", "b"]]]),
                      *(reference("BIG", f"c{number}", "not_found_in_supplied_sap") for number in range(4, 8))]
    small = [component("SMALL", "axis", "figure_axis", "Time | hours"), component("SMALL", "title", "title", "Fictional listing")]
    small_references = [reference("SMALL", "axis", "partially_supported", [("x", 2), ("y", 3), ("z", 5)], [[["x", "y"], ["z"]], [["y"]]]),
                        reference("SMALL", "title", "supported", [("x", 2)], [[["x"]]])]
    write_family(tmp_path, "BIG", big, big_references)
    write_family(tmp_path, "SMALL", small, small_references)
    return breakdown.read_families(tmp_path)


def test_each_trial_counts_the_same_in_the_equal_trial_mean_and_the_pooled_count_is_left_as_it_is():
    first, second = breakdown.status_by_trial(fictional_report())
    assert first["pooled_runs"] == [8, 8] and second["pooled_runs"] == [9, 8]
    assert first["equal_trial_runs"] == [0.875, 0.875] and second["equal_trial_runs"] == [0.75, 0.6875]
    assert (first["pooled_share"], first["equal_trial_mean"]) == (0.8, 0.875)
    assert (second["pooled_share"], second["equal_trial_mean"]) == (0.85, 0.71875)


@pytest.mark.parametrize("change, message", [
    (lambda report: report["by_trial"]["systems"][0]["cells"].pop("SMALL"), "does not give every trial"),
    (lambda report: report["by_trial"]["systems"][0]["cells"]["SMALL"]["runs"].pop(), "same number of runs"),
    (lambda report: report["by_trial"]["systems"][0]["cells"]["SMALL"].update(runs=[3, 2]), "does not fit"),
    (lambda report: report["by_trial"]["systems"][0]["cells"]["SMALL"].update(total=3), "does not fit")])
def test_a_report_whose_counts_do_not_fit_is_refused(change, message):
    report = fictional_report()
    change(report)
    with pytest.raises(ValueError, match=message):
        breakdown.status_by_trial(report)


def test_partially_supported_labels_are_grouped_by_trial_and_kind(tmp_path):
    groups = breakdown.partial_labels(fictional_families(tmp_path))
    assert groups == {("BIG", "table_row"): {"Median": 3}, ("SMALL", "figure_axis"): {"Time | hours": 1}}


def test_pages_needed_takes_the_alternative_that_needs_the_fewest_pages(tmp_path):
    families = fictional_families(tmp_path)
    needed = {item["component_id"]: breakdown.pages_needed(item) for _, references in families.values() for item in references}
    assert needed["BIG:c0"] == 1 and needed["BIG:c1"] == 2
    assert needed["BIG:c2"] == 1   # the second group accepts an anchor on the first group's page
    assert needed["BIG:c3"] == 1   # two anchors on one page
    assert needed["BIG:c4"] == 0   # no reference evidence
    assert needed["SMALL:axis"] == 2  # x and y on pages 2 and 3 serve both groups. z with y would also need two
    assert breakdown.pages_by_trial(families) == {"BIG": {0: 4, 1: 3, 2: 1}, "SMALL": {1: 1, 2: 1}}
    with pytest.raises(ValueError, match="names no anchor, or one the evidence does not hold"):
        breakdown.pages_needed(reference("BIG", "c9", "supported", [("a", 4)], [[["missing"]]]))
    with pytest.raises(ValueError, match="do not go together"):
        breakdown.pages_needed(reference("BIG", "c9", "supported", [("a", 4)]))


def test_the_text_holds_the_three_tables_and_the_folders_must_match_the_report(tmp_path):
    text = breakdown.render(fictional_report(), fictional_families(tmp_path))
    assert "| First | 6, 6 | 2, 2 | 8, 8 | 80.0% | 87.5% |" in text and "| Second | 8, 7 | 1, 1 | 9, 8 | 85.0% | 71.9% |" in text
    assert "| Big trial | table row | Median (3) | 3 |" in text and "| Small trial | figure axis | Time \\| hours | 1 |" in text
    assert "| No reference evidence | 4 | 0 | 4 |" in text and "| 2 | 1 | 1 | 2 |" in text
    assert "6 of 10 components have reference evidence, and 2 of those 6 need more than one page (33.3%)." in text
    report = fictional_report()
    report["by_trial"]["trials"][1]["components"] = 3
    with pytest.raises(ValueError, match="do not hold the same trials and component counts"):
        breakdown.render(report, breakdown.read_families(tmp_path))
    (tmp_path / "SMALL" / "components.jsonl").write_text(json.dumps(component("SMALL", "other", "title", "Other")) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="do not name the same components"):
        breakdown.read_families(tmp_path)


def test_the_committed_output_is_what_the_script_writes_now():
    committed = (ROOT / "results/review-2026-12-16/development-breakdown.md").read_text(encoding="utf-8")
    report = json.loads(breakdown.REPORT.read_text(encoding="utf-8"))
    assert breakdown.render(report, breakdown.read_families(breakdown.DEVELOPMENT)) == committed
    assert breakdown.DEVELOPMENT == ROOT / "benchmark/development"  # the one partition it reads
