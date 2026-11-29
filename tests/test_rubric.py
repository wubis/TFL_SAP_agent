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
    """Each ruling the team received is in the one rule text all three systems are given."""
    for phrase in ("an unfilled slot in a label", "is the layout and not a", "For a listing column, one passage can cover several columns", "defines the variable for this endpoint",
                   "is a mention: it does not put the variable in this listing",
                   "would change the numbers shown or which", "leaves no room for", "more specific statement in the SAP that backs the",
                   "do not call it a violation", "cannot be read", "Silence is an absence"):
        assert phrase in " ".join(RUBRIC.split()), phrase

