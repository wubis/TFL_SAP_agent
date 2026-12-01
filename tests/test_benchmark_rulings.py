"""The benchmark revision of November 29, 2026: the rulings, the proposed conventions, and the texts that carry them.

These tests tie the shared rule text and the conflict instruction to the amended annotation guide and
the proposed display conventions. They belong to the benchmark revision, not to the agent's code.
"""

from traceability.rubric import RUBRIC


def conventions():
    import json
    from pathlib import Path

    return json.loads((Path(__file__).resolve().parents[1] / "benchmark/display-conventions.json").read_text())["conventions"]


def test_a_proposed_convention_is_not_in_force_anywhere():
    """The two conventions the revision proposes wait for the team's approval. Until then no system is given
    them, no reviewer can record them, and no reference annotation may use them."""
    import pytest

    from traceability.mapping import assessment_for
    from traceability.review import load_conventions
    from traceability.rubric import approved, conventions_for

    rules = conventions()
    status = {rule["convention_id"]: rule["status"] for rule in rules}
    assert status == {"not-applicable-em-dash": "approved", "listing-identifier-columns": "proposed", "figure-styling": "proposed"}
    assert [rule["convention_id"] for rule in approved(rules)] == ["not-applicable-em-dash"]
    # What every system is sent: nothing for an authentic shell, the em dash rule for a constructed one.
    assert conventions_for(rules, False) == []
    assert [rule["convention_id"] for rule in conventions_for(rules, True)] == ["not-applicable-em-dash"]
    # What a reviewer is offered, in the reviewer interface and in the demo.
    assert [rule["convention_id"] for rule in load_conventions()] == ["not-applicable-em-dash"]
    # A proposed convention cannot be recorded in a mapping, on any shell.
    for constructed in (True, False):
        result = {"component_id": "c", "constructed_shell": constructed, "candidates": []}
        decision = {"status": "not_found_in_supplied_sap", "rationale": "Styling only.", "convention_ids": ["figure-styling"]}
        with pytest.raises(ValueError, match="only proposed"):
            assessment_for(result, decision, rules)
    # Approval puts a convention in force for the shells it applies to.
    agreed = [{**rule, "status": "approved"} for rule in rules]
    assert {rule["convention_id"] for rule in conventions_for(agreed, False)} == {"listing-identifier-columns", "figure-styling"}
    assert len(conventions_for(agreed, True)) == 3


def test_no_reference_annotation_uses_a_proposed_convention():
    import json
    from pathlib import Path

    proposed = {rule["convention_id"] for rule in conventions() if rule["status"] != "approved"}
    root = Path(__file__).resolve().parents[1] / "benchmark" / "development"
    used = {convention for path in root.glob("*/reference-annotations.jsonl") for line in path.read_text().splitlines()
            for convention in json.loads(line)["assessment"]["convention_ids"]}
    assert used and not used & proposed


def test_the_shared_rule_states_the_rulings_on_recurring_cases():
    """Each ruling the team received is in the one rule text all three systems are given, in the ruling's own terms."""
    text = " ".join(RUBRIC.split())
    for phrase in ("an unfilled slot in a label", "is the layout and not a missing detail", "Trace what the slot promises",
                   "whether the SAP says which population count heads that column", "names the measure and its units",
                   "statistic row that never names the statistic",
                   "one passage can be linked to several columns", "The listing passage names the variable, or the SAP defines it for that endpoint",
                   "an identifier or layout column, such as subject ID, site, or visit date",
                   "a derived value, a flag, or population membership that the SAP never mentions",
                   "The SAP specifies the listing but not how that column is derived",
                   "would change the numbers shown or which data appear", "what the error bars mean",
                   "colours, line styles, symbols, and offsets for readability",
                   "a passage exists, applies to this output, and leaves no room for", "search for an endpoint-specific exception",
                   "do not call it a violation", "cannot be read", "Silence is an absence"):
        assert phrase in text, phrase


def test_the_guide_and_the_shared_rule_carry_the_same_interpretations():
    """Where the texts decide something the rulings leave open, the annotator's text and the systems' text use the same words."""
    from pathlib import Path

    from traceability.conflicts import CONFLICT_INSTRUCTIONS

    root = Path(__file__).resolve().parents[1]
    guide = " ".join((root / "benchmark/annotation-guide.md").read_text(encoding="utf-8").split())
    rule = " ".join(RUBRIC.split())
    for sentence in ("A rule that prescribes all, every, or only something leaves no room for a label that departs from it. "
                     "A list that omits an item is silent about that item.",
                     "The last line is for a column whose variable the SAP does provide for. A column whose variable the SAP never "
                     "mentions falls under the line before it. A definition the SAP gives for another output or analysis is a "
                     "relevant mention: it does not put the variable in this listing."):
        assert sentence in guide and sentence in rule, sentence
    assert "Points these texts decide that the rulings leave open" in guide
    assert "An unfilled placeholder such as (N=XX) or (units) states no value" in " ".join(CONFLICT_INSTRUCTIONS.split())
    conventions = __import__("json").loads((root / "benchmark/display-conventions.json").read_text(encoding="utf-8"))["conventions"]
    assert {rule["convention_id"]: rule["status"] for rule in conventions} == {
        "not-applicable-em-dash": "approved", "listing-identifier-columns": "proposed", "figure-styling": "proposed"}
