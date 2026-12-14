"""The audit of supported answers: it sees the cited passages and not the SAP, and it can only lower a status."""

import json
from types import SimpleNamespace

from traceability.audit import FORMAT, INSTRUCTIONS, audit_entry, read, task
from traceability.llm_baseline import run_baseline
from traceability.rubric import RUBRIC

from conftest import METHOD, entry, findings
from test_agent import FAMILY, METHOD_QUOTE, PAGES, RULES

COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]


def reply(body, stop="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(body))], stop_reason=stop, model="claude-opus-5-5",
                           usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 700, "output_tokens": 90}))


class Client:
    def __init__(self, *bodies):
        self.bodies, self.calls = list(bodies), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.calls.append(request)
        body = self.bodies.pop(0)
        return body if isinstance(body, SimpleNamespace) else reply(body)


def recorded(status="supported"):
    """A run-file entry as the one-pass baseline writes it, from a stand-in answer."""
    first = {**findings(status), "rationale": "The SAP prescribes LS means and standard errors.",
             "evidence": [{"page": METHOD[1], "quote": METHOD_QUOTE}] if status != "not_found_in_supplied_sap" else [],
             "open_questions": ["Is SE planned?"] if status == "partially_supported" else [], "convention_ids": []}
    return list(run_baseline(FAMILY, [COMPONENT], PAGES, RULES, Client(first), "claude-opus-5-5", "medium"))[0]


def part(detail, passage):
    return {"detail": detail, "passage": passage, "why": "As quoted." if passage else "No cited passage names it."}


def test_the_auditor_is_shown_the_cited_passages_and_the_rule_and_not_the_sap():
    before = recorded()
    client = Client({"details": [part("LS mean", 1), part("SE", 1)], "item_parts": [], "verdict": "every_detail_specified"})
    after = audit_entry(before, "table", client, "claude-opus-5-5", "medium")
    request = client.calls[0]
    assert RUBRIC in request["system"] == INSTRUCTIONS and request["output_config"] == {"effort": "medium", "format": FORMAT}
    sent = json.loads(request["messages"][0]["content"])
    assert sent == task(before, "table") and sent["component"]["label"] == COMPONENT["label"]
    assert [(cited["number"], cited["page"], cited["quoted"]) for cited in sent["cited_passages"]] == [(1, METHOD[1], METHOD_QUOTE)]
    assert METHOD_QUOTE in sent["cited_passages"][0]["passage"] and sent["reviewer"]["claim"] == "What the label states."
    # Only the cited passage is sent: nothing from the other pages of the SAP.
    assert "Full Analysis Set (FAS) includes" not in request["messages"][0]["content"]
    assert after["mapping"]["assessment"]["status"] == "supported" and after["audit"]["lowered"] is False
    assert before["mapping"]["assessment"]["status"] == "supported" and "audit" not in before  # the entry given is left as it was


def test_a_detail_with_no_passage_lowers_the_status_and_becomes_an_open_question():
    client = Client({"details": [part("LS mean", 1), part("SE", 0)], "item_parts": [part("Week 12", 7)], "verdict": "a_detail_is_not_specified"})
    after = audit_entry(recorded(), "table", client, "claude-opus-5-5", "medium")
    assessment = after["mapping"]["assessment"]
    assert assessment["status"] == "partially_supported"
    # A passage number that was not cited counts as no passage.
    assert assessment["open_questions"] == ["The cited passages do not specify: SE.", "The cited passages do not specify: Week 12."]
    assert after["audit"]["findings_after"] == {"claim_finding": "partly_established", "applies_to_finding": "not_established"}
    assert after["audit"]["status_before"] == "supported" and after["audit"]["usage"] == {"input_tokens": 700, "output_tokens": 90}


def test_an_answer_that_was_not_supported_is_not_sent_and_an_unusable_audit_changes_nothing():
    for status in ("partially_supported", "not_found_in_supplied_sap", "needs_review"):
        client = Client()
        after = audit_entry(recorded(status), "table", client, "claude-opus-5-5", "medium")
        assert client.calls == [] and after["audit"] == {"ran": False} and after["mapping"]["assessment"]["status"] == status
    for body in (reply({"details": [part("SE", 0)], "item_parts": [], "verdict": "a_detail_is_not_specified"}, stop="max_tokens"),
                 reply({"other": 1}), {"details": [], "item_parts": [part("Week 12", 0)], "verdict": "a_detail_is_not_specified"}):
        after = audit_entry(recorded(), "table", Client(body), "claude-opus-5-5", "medium")
        assert after["mapping"]["assessment"]["status"] == "supported" and after["audit"]["usable"] is False
    assert read(reply({"details": [part("SE", 1)], "item_parts": [], "verdict": "every_detail_specified"}), 1)["missing"] == []


def test_a_second_look_can_add_a_passage_and_the_audit_of_the_enlarged_evidence_decides():
    from traceability.sap_text import Sap
    from conftest import OTHER_VISIT, SAP_ID, SAP_VERSION
    sap = Sap({"document_id": SAP_ID, "version": SAP_VERSION}, PAGES)
    quote = "will be summarized with means and standard deviations"
    objection = {"details": [part("LS mean", 1), part("SE", 0)], "item_parts": [], "verdict": "a_detail_is_not_specified"}
    look = {"found": [{"detail": "SE", "specified": True, "page": OTHER_VISIT[1], "quote": quote, "why": "The rule names it."}]}
    content = {"details": [part("LS mean", 1), part("SE", 2)], "item_parts": [], "verdict": "every_detail_specified"}
    client = Client(objection, look, content)
    after = audit_entry(recorded(), "table", client, "claude-opus-5-5", "medium", sap=sap, document=sap.document())
    assessment = after["mapping"]["assessment"]
    assert assessment["status"] == "supported" and after["audit"]["lowered"] is False
    assert [(item["page"], item["quote"]) for item in assessment["evidence"]] == [(METHOD[1], METHOD_QUOTE), (OTHER_VISIT[1], quote)]
    assert after["audit"]["second_look"]["passages_added"] == 1 and after["audit"]["second_look"]["found"][0]["quotation"] == "verified"
    # The second reader is the one call that is sent the whole SAP, with the details the auditor found missing.
    second = client.calls[1]
    assert sap.document() == second["system"][1]["text"] and "SE" in second["messages"][0]["content"]
    assert len(json.loads(client.calls[2]["messages"][0]["content"])["cited_passages"]) == 2
    # The second audit still finds the detail missing: the status is lowered, and the added passage stays for the reviewer.
    still = audit_entry(recorded(), "table", Client(objection, look, objection), "claude-opus-5-5", "medium", sap=sap, document=sap.document())
    assert still["mapping"]["assessment"]["status"] == "partially_supported" and len(still["mapping"]["assessment"]["evidence"]) == 2
    # Nothing found, or a quotation that is not on its page: no second audit, and the status is lowered.
    for found in ({"found": [{"detail": "SE", "specified": False, "page": 0, "quote": "", "why": "Not in the SAP."}]},
                  {"found": [{"detail": "SE", "specified": True, "page": METHOD[1], "quote": quote, "why": "Wrong page."}]}):
        client = Client(objection, found)
        lowered = audit_entry(recorded(), "table", client, "claude-opus-5-5", "medium", sap=sap, document=sap.document())
        assert lowered["mapping"]["assessment"]["status"] == "partially_supported" and len(client.calls) == 2
        assert "audit_again" not in lowered["audit"]["second_look"]
    # A run audited earlier without a second look can be given one: the first audit is not paid for again.
    first = audit_entry(recorded(), "table", Client(objection), "claude-opus-5-5", "medium")
    assert first["mapping"]["assessment"]["status"] == "partially_supported"
    client = Client(look, content)
    resumed = audit_entry(first, "table", client, "claude-opus-5-5", "medium", sap=sap, document=sap.document())
    assert resumed["mapping"]["assessment"]["status"] == "supported" and len(client.calls) == 2
    assert resumed["mapping"]["assessment"]["open_questions"] == [] and resumed["audit"]["status_before"] == "supported"


def test_with_flag_only_the_answer_stands_and_the_objection_is_kept_for_the_reviewer():
    objection = {"details": [part("LS mean", 1), part("SE", 0)], "item_parts": [], "verdict": "a_detail_is_not_specified"}
    before = recorded()
    after = audit_entry(before, "table", Client(objection), "claude-opus-5-5", "medium", flag_only=True)
    assert after["mapping"] == before["mapping"]  # the status, the evidence, and the open questions are as they were recorded
    assert after["audit"]["flagged"] is True and after["audit"]["lowered"] is False and after["audit"]["missing"] == ["SE"]
    assert "findings_after" not in after["audit"]
    # An audit that finds nothing missing flags nothing, in either mode.
    fine = {"details": [part("LS mean", 1), part("SE", 1)], "item_parts": [], "verdict": "every_detail_specified"}
    for flag_only in (True, False):
        clean = audit_entry(recorded(), "table", Client(fine), "claude-opus-5-5", "medium", flag_only=flag_only)
        assert clean["audit"]["flagged"] is False and clean["audit"]["lowered"] is False and "missing" not in clean["audit"]
    # Without it the same objection lowers the status, as before, and is counted as a flag too.
    lowered = audit_entry(recorded(), "table", Client(objection), "claude-opus-5-5", "medium")
    assert lowered["mapping"]["assessment"]["status"] == "partially_supported" and lowered["audit"]["flagged"] and lowered["audit"]["lowered"]
