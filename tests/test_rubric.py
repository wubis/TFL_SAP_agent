import pytest

from traceability.agent import INSTRUCTIONS as AGENT, TOOLS
from traceability.assessment import INSTRUCTIONS as ASSESSOR
from traceability.llm_baseline import ANSWER_FORMAT, INSTRUCTIONS as BASELINE
from traceability.rubric import APPLIES_TO_FINDINGS, CHECK_FIELDS, CLAIM_FINDINGS, RUBRIC, derive_status, split_checks


@pytest.mark.parametrize("claim, item, status", [
    ("established", "established", "supported"),
    ("established", "not_applicable", "supported"),
    ("established", "not_established", "partially_supported"),
    ("partly_established", "established", "partially_supported"),
    ("partly_established", "not_established", "partially_supported"),
    ("not_established", "established", "not_found_in_supplied_sap"),
    ("not_established", "not_established", "not_found_in_supplied_sap"),
    ("conflicting", "established", "needs_review"),
    ("established", "conflicting", "needs_review"),
    ("not_established", "conflicting", "needs_review"),
    ("undetermined", "not_applicable", "needs_review"),
])
def test_status_follows_from_the_two_findings(claim, item, status):
    assert derive_status(claim, item) == status


def test_every_pair_of_findings_gives_one_of_the_four_statuses():
    statuses = {derive_status(claim, item) for claim in CLAIM_FINDINGS for item in APPLIES_TO_FINDINGS}
    assert statuses == {"supported", "partially_supported", "not_found_in_supplied_sap", "needs_review"}
    with pytest.raises(ValueError):
        derive_status("supported", "established")


def test_split_checks_removes_the_findings_and_adds_the_status():
    answer = {"claim": "A median row.", "claim_finding": "established", "applies_to": "Trough concentration",
              "applies_to_finding": "not_established", "rationale": "r", "evidence": [], "open_questions": ["q"],
              "convention_ids": []}
    decision, checks = split_checks(answer)
    assert decision == {"status": "partially_supported", "rationale": "r", "evidence": [], "open_questions": ["q"],
                        "convention_ids": []}
    assert tuple(checks) == CHECK_FIELDS and "status" not in answer
    with pytest.raises(KeyError):
        split_checks({"claim": "x"})


def test_all_three_systems_carry_the_same_rule_and_ask_for_findings_not_a_status():
    from traceability.agent import FULL_INSTRUCTIONS, FULL_TOOLS
    from traceability.claude_assessor import ASSESSMENT_FORMAT as ASSESSOR_FORMAT

    assert all(RUBRIC in text for text in (AGENT, FULL_INSTRUCTIONS, BASELINE, ASSESSOR))
    submit, full = (next(tool for tool in tools if tool["name"] == "submit_assessment")["input_schema"] for tools in (TOOLS, FULL_TOOLS))
    for schema in (submit, full, ANSWER_FORMAT["schema"], ASSESSOR_FORMAT["schema"]):
        assert "status" not in schema["properties"] and set(CHECK_FIELDS) <= set(schema["required"])
        assert schema["properties"]["claim_finding"]["enum"] == CLAIM_FINDINGS


def test_conventions_are_offered_by_scope_and_every_system_is_sent_the_same_ones():
    import json
    from pathlib import Path

    from traceability.rubric import conventions_for

    rules = json.loads((Path(__file__).resolve().parents[1] / "benchmark/display-conventions.json").read_text())["conventions"]
    assert {rule["applies_to"] for rule in rules} == {"constructed_shells", "all_shells"}
    authentic = [rule["convention_id"] for rule in conventions_for(rules, False)]
    assert "not-applicable-em-dash" not in authentic and {"listing-identifier-columns", "figure-styling"} <= set(authentic)
    assert len(conventions_for(rules, True)) == len(rules)
    assert conventions_for([{"convention_id": "old-style"}], False) == []  # no scope recorded: constructed shells only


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
