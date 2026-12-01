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


def test_conventions_are_offered_by_scope():
    from traceability.rubric import conventions_for

    rules = [{"convention_id": "constructed-only", "applies_to": "constructed_shells"},
             {"convention_id": "everywhere", "applies_to": "all_shells"}, {"convention_id": "old-style"}]
    assert [rule["convention_id"] for rule in conventions_for(rules, False)] == ["everywhere"]
    assert len(conventions_for(rules, True)) == 3  # no scope recorded: constructed shells only
    # Only an approved convention is in force. One with no status recorded counts as approved.
    waiting = [*rules, {"convention_id": "waiting", "applies_to": "all_shells", "status": "proposed"}]
    assert [rule["convention_id"] for rule in conventions_for(waiting, False)] == ["everywhere"]
    assert len(conventions_for(waiting, True)) == 3
