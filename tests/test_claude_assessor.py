import json
from types import SimpleNamespace

from traceability.claude_assessor import assess, problems
from traceability.rubric import split_checks

from conftest import METHOD, OTHER_VISIT, POPULATION, findings


def request():
    return {
        "instructions": "Assess whether the supplied SAP evidence supports this shell component.",
        "component": {"kind": "table_row", "label": "Change from baseline, LS mean (SE)", "context": {}},
        "sap_version": "1", "constructed_shell": False, "display_conventions": [],
        "candidates": [{"passage_id": item[0], "page": item[1], "section": item[2], "text": item[3],
                        "extraction": "pdf_text"} for item in (METHOD, POPULATION, OTHER_VISIT)],
    }


def answer(status="supported", evidence=(), questions=(), conventions=()):
    return {**findings(status), "rationale": "Checked population, endpoint, visit, and statistic.",
            "evidence": [{"passage_id": pid, "quote": quote} for pid, quote in evidence],
            "open_questions": list(questions), "convention_ids": list(conventions)}


class FakeClient:
    """Stands in for anthropic.Anthropic. Returns queued answers and records each call."""

    def __init__(self, *outputs, stop_reason="end_turn"):
        self.outputs, self.calls, self.stop_reason = list(outputs), [], stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        text = json.dumps(self.outputs.pop(0))
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=self.stop_reason,
                               model=kwargs["model"], usage=SimpleNamespace(model_dump=lambda: {"output_tokens": 1}))


def decided(model_answer):
    """The record the pipeline receives: the answer without its findings, with the derived status."""
    return split_checks(model_answer)[0]


GOOD = answer(evidence=[(METHOD[0], "Least squares means and standard errors will be presented by treatment group, using the FAS.")])
WRONG_VISIT_QUOTE = answer(evidence=[(METHOD[0], "Change from baseline at Week 24 will be summarized")])


def test_problems_catches_what_the_pipeline_would_reject():
    req = request()
    assert problems(decided(GOOD), req) == []
    assert "not an exact continuous substring" in problems(decided(WRONG_VISIT_QUOTE), req)[0]
    assert "whole words" in problems(decided(answer(evidence=[(METHOD[0], "NCOVA model")])), req)[0]  # starts inside a word
    assert "too short" in problems(decided(answer(evidence=[(METHOD[0], "FAS")])), req)[0]
    assert "not one of the supplied candidates" in problems(decided(answer(evidence=[("unknown", "x")])), req)[0]
    assert "needs at least one quotation" in problems(decided(answer()), req)[0]
    assert "needs at least one open question" in problems(decided(answer("needs_review")), req)[0]
    assert "must have empty evidence" in problems(decided(answer("not_found_in_supplied_sap", [(METHOD[0], "ANCOVA model")])), req)[0]
    assert "was not supplied" in problems(decided(answer("not_found_in_supplied_sap", conventions=["not-applicable-em-dash"])), req)[0]


def test_valid_answer_returns_after_one_call_and_logs_prompt_and_model(tmp_path):
    client, log = FakeClient(GOOD), tmp_path / "log.jsonl"
    assert assess(request(), client, "claude-opus-5-5", "medium", 2, log) == decided(GOOD)
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5" and call["output_config"]["effort"] == "medium"
    assert call["output_config"]["format"]["type"] == "json_schema" and call["fallbacks"] == "default"
    assert "instructions" not in json.loads(call["messages"][0]["content"])
    record = json.loads(log.read_text())
    assert record["requested_model"] == "claude-opus-5-5" and record["check_failures"] == []
    assert record["checks"]["claim_finding"] == "established"
    assert "exact string match" in record["system"] and record["messages"][0]["role"] == "user"


def test_not_found_lists_the_search_and_a_convention_answer_does_not():
    req = request()
    found = assess(req, FakeClient(answer("not_found_in_supplied_sap")), "claude-opus-5-5", "medium", 2)
    assert found["rationale"].endswith("Searches run: keyword retrieval of 3 candidate passages for this component.")
    req["display_conventions"] = [{"convention_id": "not-applicable-em-dash"}]
    convention = assess(req, FakeClient(answer("not_found_in_supplied_sap", conventions=["not-applicable-em-dash"])),
                        "claude-opus-5-5", "medium", 2)
    assert "Searches run" not in convention["rationale"] and convention["convention_ids"] == ["not-applicable-em-dash"]


def test_shared_instructions_allow_not_found_after_a_search():
    from traceability.assessment import INSTRUCTIONS
    assert "for a matching project display convention only" not in INSTRUCTIONS
    assert "lists the searches that were run" in INSTRUCTIONS and "no SAP passage" in INSTRUCTIONS


def test_failed_quote_gets_one_retry_naming_the_failure():
    client = FakeClient(WRONG_VISIT_QUOTE, GOOD)
    assert assess(request(), client, "claude-opus-5-5", "medium", 2) == decided(GOOD)
    retry = client.calls[1]["messages"]
    assert [message["role"] for message in retry] == ["user", "assistant", "user"]
    assert "not an exact continuous substring" in retry[2]["content"]


def test_attempt_limit_hands_the_component_to_a_reviewer():
    client = FakeClient(WRONG_VISIT_QUOTE, WRONG_VISIT_QUOTE, GOOD)
    decision = assess(request(), client, "claude-opus-5-5", "medium", 2)
    assert len(client.calls) == 2
    assert decision["status"] == "needs_review" and decision["evidence"] == []
    assert problems(decision, request()) == []


def test_refusal_is_handed_off_without_retry():
    client = FakeClient(GOOD, GOOD, stop_reason="refusal")
    assert assess(request(), client, "claude-opus-5-5", "medium", 2)["status"] == "needs_review"
    assert len(client.calls) == 1
