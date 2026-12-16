"""The whole-word sensitivity measures, on fictional passages. The published scorer's behavior is pinned beside them."""

import importlib.util
from pathlib import Path

from traceability.quotes import find_whole

from conftest import SAP_ID, SAP_VERSION

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "benchmark" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sensitivity, scorer, retrieval = load("anchor_sensitivity"), load("score_development_mappings"), load("score_development_retrieval")
PASSAGE = "TEST-SAP-v1:p3:1"


def reference(anchor):
    return {"component_id": "TEST-TABLE-1:visit", "sap_id": SAP_ID, "sap_version": SAP_VERSION,
            "evidence_groups": [{"claim": "fictional", "alternatives": [["r1"]]}],
            "assessment": {"status": "supported", "evidence": [{"passage_id": "r1", "page": 3, "quote": anchor}]}}


def link(quote):
    return {"evidence": [{"passage_id": PASSAGE, "page": 3, "quote": quote}]}


def test_the_published_scorer_finds_an_anchor_inside_a_longer_number_and_the_sensitivity_measure_does_not():
    sources = {PASSAGE: "Day 10 only"}
    published = scorer.evidence_facts(link("Day 10"), reference("Day 1"), sources)
    # Pinned: the anchor "Day 1" is a substring of "Day 10", so the published rule finds and quotes it.
    assert published["matched"] == {"r1"} and published["quoted"] == {"r1"}
    whole = sensitivity.whole_word_facts(link("Day 10"), reference("Day 1"), sources)
    assert whole["matched"] == set() and whole["quoted"] == set()


def test_the_published_overlap_counts_an_occurrence_inside_a_word_and_the_whole_word_overlap_does_not():
    text = "non-randomized and randomized"
    assert find_whole("randomized", text) == 19
    # Pinned: places() also returns the occurrence inside "non-randomized", and overlaps() accepts it.
    assert scorer.places("randomized", text) == [(4, 14), (19, 29)]
    assert scorer.overlaps("randomized", "non-randomized", text)
    assert sensitivity.whole_places("randomized", text) == [(19, 29)]
    assert not sensitivity.overlaps_whole("randomized", "non-randomized", text)
    sources = {PASSAGE: text}
    published = scorer.evidence_facts(link("randomized"), reference("non-randomized"), sources)
    whole = sensitivity.whole_word_facts(link("randomized"), reference("non-randomized"), sources)
    assert published["quoted"] == {"r1"}
    # The passage is still found as whole words. Only the quotation level changes.
    assert whole["matched"] == {"r1"} and whole["quoted"] == set()


def test_whole_places_agrees_with_the_quotation_rule():
    for needle, text in (("5 mg", "10.5 mg then 5 mg"), ("opulation", "population"), ("Week 12", "at Week 12, and Week 120")):
        found = sensitivity.whole_places(needle, text)
        assert (found[0][0] if found else -1) == find_whole(needle, text)
    assert sensitivity.whole_places("", "any text") == []


def test_one_shared_word_is_enough_for_the_quotation_level_and_the_share_says_how_little_it_is():
    text = "Participants seen at the visit are counted"
    # Pinned: the one-character rule of overlaps(), stated in its docstring.
    assert scorer.overlaps("at the", "the visit", text)
    assert sensitivity.anchor_share("at the", "the visit", text) == 0.5
    assert sensitivity.anchor_share("seen at the visit are", "the visit", text) == 1.0
    assert sensitivity.anchor_share("Participants seen", "the visit", text) == 0.0


def test_a_run_report_names_the_measure_and_lists_the_anchors_that_differ(entries):
    from test_score_mappings import references
    assert sensitivity.run_sensitivity(entries, references())["anchors_found_only_as_part_of_a_word"] == []
    entry = entries[0]
    entry["component"]["component_id"] = entry["mapping"]["component_id"] = entry["retrieval"]["component_id"] = "TEST-TABLE-1:visit"
    entry["retrieval"]["candidates"] = [{"passage_id": PASSAGE, "page": 3, "text": "Day 10 only"}]
    entry["mapping"]["assessment"] = link("Day 10")
    result = sensitivity.run_sensitivity([entry], {"TEST-TABLE-1:visit": reference("Day 1")})
    assert result["measure"] == "whole-word anchor match (sensitivity)"
    assert (result["reference_anchors"], result["anchors_found_published"], result["anchors_found_whole_word"]) == (1, 1, 0)
    assert (result["anchors_quoted_published"], result["anchors_quoted_whole_word"]) == (1, 0)
    assert result["anchors_found_only_as_part_of_a_word"] == [["TEST-TABLE-1:visit", "r1"]]
    assert result["share_of_anchor_words_covered_by_the_quotation"] == {"quoted_anchors": 0}
    covered = sensitivity.run_sensitivity(
        [{**entry, "retrieval": {**entry["retrieval"], "candidates": [{"passage_id": PASSAGE, "page": 3, "text": "Day 1 and Day 10"}]},
          "mapping": {**entry["mapping"], "assessment": link("Day 1 and")}}], {"TEST-TABLE-1:visit": reference("Day 1")})
    assert covered["anchors_quoted_whole_word"] == 1
    assert covered["share_of_anchor_words_covered_by_the_quotation"] == {
        "quoted_anchors": 1, "lowest": 1.0, "under_a_quarter": 0, "a_quarter_to_a_half": 0, "a_half_to_all": 0, "all_words": 1}


def test_retrieval_coverage_keeps_its_published_count_beside_the_whole_word_one():
    annotations = {"TEST-TABLE-1:visit": reference("Day 1")}
    results = {"TEST-TABLE-1:visit": {"sap_id": SAP_ID, "sap_version": SAP_VERSION,
                                      "candidates": [{"passage_id": PASSAGE, "page": 3, "text": "Day 10 only"},
                                                     {"passage_id": "TEST-SAP-v1:p3:2", "page": 3, "text": "Dosing starts on Day 1."}]}}
    # Pinned: the published retrieval rule finds "Day 1" in "Day 10 only".
    assert retrieval.coverage(annotations, results, 1)["matched_citation_anchors"] == 1
    first = sensitivity.retrieval_sensitivity(annotations, results, 1)
    assert (first["anchors_found_published"], first["anchors_found_whole_word"]) == (1, 0)
    assert first["anchors_found_only_as_part_of_a_word"] == [["TEST-TABLE-1:visit", "r1"]]
    both = sensitivity.retrieval_sensitivity(annotations, results, 2)
    assert (both["anchors_found_published"], both["anchors_found_whole_word"], both["anchors_found_only_as_part_of_a_word"]) == (1, 1, [])


def test_the_command_reads_development_families_only(entries, tmp_path, monkeypatch, capsys):
    import json
    import sys

    import pytest
    from test_score_mappings import references
    (tmp_path / "data").mkdir()
    (tmp_path / "data/source-manifest.json").write_text(json.dumps({"families": [
        {"family_id": "TEST", "partition": "development"}, {"family_id": "TEST-HELD", "partition": "held_out"}]}))
    folder = tmp_path / "benchmark/development/TEST"
    folder.mkdir(parents=True)
    (folder / "reference-annotations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in references().values()))
    run = tmp_path / "run.jsonl"
    run.write_text("".join(json.dumps(item) + "\n" for item in entries))
    monkeypatch.setattr(sensitivity, "ROOT", tmp_path)
    monkeypatch.setattr(sys.modules["benchmark.score_development_mappings"], "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["anchor_sensitivity.py", "--family", "TEST", "--run", str(run)])
    sensitivity.main()
    result = json.loads(capsys.readouterr().out)
    assert (result["anchors_found_published"], result["anchors_found_whole_word"], result["reference_anchors"]) == (2, 2, 3)
    monkeypatch.setattr(sys, "argv", ["anchor_sensitivity.py", "--family", "TEST-HELD", "--run", str(run)])
    with pytest.raises(SystemExit) as stop:
        sensitivity.main()
    assert stop.value.code == 2 and "Select a development family" in capsys.readouterr().err
