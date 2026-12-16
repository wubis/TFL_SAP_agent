"""The element ledger: code lowers a finding the entries do not bear out, never raises one, and records why."""

import json
from types import SimpleNamespace

import pytest

from traceability.ledger import ANSWER_FORMAT, INSTRUCTIONS, checked, from_ledger, run_ledger, settle
from traceability.rubric import RUBRIC
from traceability.sap_text import Sap

from conftest import METHOD, POPULATION, SAP_ID, SAP_VERSION, entry
from test_agent import FAMILY, METHOD_QUOTE, PAGES, POPULATION_QUOTE, RULES

SAP = Sap({"document_id": SAP_ID, "version": SAP_VERSION}, PAGES)
COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]


def item(detail, finding, page=0, quote="", kind="statistic", says="as quoted"):
    return {"detail": detail, "kind": kind, "sap_says": says, "finding": finding, "page": page, "quote": quote}


def answer(claim_entries, claim_finding, item_entries=(), item_finding="not_applicable", questions=(), further=()):
    return {"claim": "LS mean and SE are shown.", "claim_entries": list(claim_entries), "claim_finding": claim_finding,
            "applies_to": "Change from baseline at Week 12", "applies_to_entries": list(item_entries),
            "applies_to_finding": item_finding, "rationale": "Checked each detail.", "evidence": list(further),
            "open_questions": list(questions), "convention_ids": []}


LS_MEAN = item("LS mean", "specified", METHOD[1], METHOD_QUOTE)
SE_MISSING = item("SE", "not_specified")
POPULATION_ITEM = item("Full Analysis Set", "specified", POPULATION[1], POPULATION_QUOTE, kind="population")


def test_the_instructions_keep_the_shared_rubric_and_ask_for_the_entries_before_each_finding():
    assert RUBRIC in INSTRUCTIONS and "Keep a ledger, and write it before the finding it belongs to." in INSTRUCTIONS
    names = list(ANSWER_FORMAT["schema"]["properties"])
    assert names.index("claim_entries") < names.index("claim_finding") < names.index("applies_to_entries") < names.index("applies_to_finding")
    assert set(ANSWER_FORMAT["schema"]["required"]) == set(names)


def test_a_finding_the_ledger_does_not_bear_out_is_lowered_and_the_missing_detail_becomes_an_open_question():
    settled, record = settle(answer([LS_MEAN, SE_MISSING], "established"), SAP)
    assert settled["claim_finding"] == "partly_established" and record["lowered"] == ["claim_finding"]
    assert record["model_findings"]["claim_finding"] == "established" and record["ledger_findings"]["claim_finding"] == "partly_established"
    assert settled["open_questions"] == ["The SAP passages quoted do not specify: SE."]
    assert settled["evidence"] == [{"page": METHOD[1], "quote": METHOD_QUOTE}]
    # Nothing a label states is specified: the claim is not established, and no quotation is carried.
    settled, _ = settle(answer([SE_MISSING], "established", [POPULATION_ITEM], "established"), SAP)
    assert settled["claim_finding"] == "not_established" and settled["evidence"] == []
    # The item: one part not specified means the SAP does not provide for it.
    settled, record = settle(answer([LS_MEAN], "established", [POPULATION_ITEM, item("Week 12", "not_specified", kind="visit_or_window")],
                                    "established"), SAP)
    assert (settled["claim_finding"], settled["applies_to_finding"]) == ("established", "not_established")
    assert record["lowered"] == ["applies_to_finding"] and "Week 12" in settled["open_questions"][0]
    assert [piece["page"] for piece in settled["evidence"]] == [METHOD[1], POPULATION[1]]


def test_the_ledger_never_raises_a_finding_and_leaves_conflicts_and_undetermined_alone():
    # The model doubts the claim although every entry is specified: its finding stands.
    settled, record = settle(answer([LS_MEAN], "partly_established", questions=["Is SE planned?"]), SAP)
    assert settled["claim_finding"] == "partly_established" and record["lowered"] == []
    for said in ("conflicting", "undetermined"):
        assert settle(answer([LS_MEAN, SE_MISSING], said), SAP)[0]["claim_finding"] == said
    # In ledger mode the entries decide, both ways. In model mode they decide nothing.
    assert settle(answer([LS_MEAN], "partly_established"), SAP, "ledger")[0]["claim_finding"] == "established"
    assert settle(answer([LS_MEAN, SE_MISSING], "established"), SAP, "model")[0]["claim_finding"] == "established"
    # An entry that differs makes the finding conflicting, with the other side as a question.
    differs = item("SE", "differs", METHOD[1], METHOD_QUOTE, says="standard deviations")
    settled, _ = settle(answer([LS_MEAN, differs], "established"), SAP)
    assert settled["claim_finding"] == "conflicting" and "standard deviations" in settled["open_questions"][0]
    # Further passages the model names are carried after the entries' quotations, once each.
    more = [{"page": POPULATION[1], "quote": POPULATION_QUOTE}, {"page": METHOD[1], "quote": METHOD_QUOTE}, {"page": 0, "quote": ""}]
    assert settle(answer([LS_MEAN], "established", further=more), SAP)[0]["evidence"] == [
        {"page": METHOD[1], "quote": METHOD_QUOTE}, {"page": POPULATION[1], "quote": POPULATION_QUOTE}]
    assert settle(answer([SE_MISSING], "not_established", further=more), SAP)[0]["evidence"] == []
    # No entries, as for a label that rests on a display convention: nothing changes.
    plain = answer([], "not_established")
    assert settle(plain, SAP)[0]["claim_finding"] == "not_established" and from_ledger([], False) is None
    with pytest.raises(ValueError):
        settle(answer([LS_MEAN], "certain"), SAP)


def test_a_quotation_that_is_not_on_its_page_does_not_count():
    wrong_page = item("LS mean", "specified", POPULATION[1], METHOD_QUOTE)
    entries = checked([wrong_page, item("SE", "specified", METHOD[1], "")], SAP)
    assert [piece["counts_as"] for piece in entries] == ["not_shown", "not_shown"]
    assert entries[0]["quotation"] == "on_another_page"
    settled, record = settle(answer([wrong_page], "established"), SAP)
    assert settled["claim_finding"] == "not_established" and "is not on SAP page" in settled["open_questions"][0]


def test_a_quotation_that_failed_the_check_is_kept_out_of_the_evidence_and_listed_in_the_record():
    wrong = item("SE", "specified", METHOD[1], "standard errors will be omitted")
    settled, record = settle(answer([LS_MEAN, wrong], "established"), SAP)
    assert settled["claim_finding"] == "partly_established" and settled["evidence"] == [{"page": METHOD[1], "quote": METHOD_QUOTE}]
    assert record["quotations_not_shown"] == [[METHOD[1], "standard errors will be omitted"]]
    assert settle(answer([LS_MEAN], "established"), SAP)[1]["quotations_not_shown"] == []
    # In model mode the ledger decides nothing, and the quotation is carried for the citation check as before.
    carried, record = settle(answer([LS_MEAN, wrong], "established"), SAP, "model")
    assert [piece["quote"] for piece in carried["evidence"]] == [METHOD_QUOTE, "standard errors will be omitted"]
    assert record["quotations_not_shown"] == [[METHOD[1], "standard errors will be omitted"]] and record["lowered_by_quotation_only"] is False
    # Through a run, the failed quotation is no evidence item and no citation, so the record shows no unverified link for it.
    result = list(run_ledger(FAMILY, [COMPONENT], PAGES, RULES, Client(answer([LS_MEAN, wrong], "established")), "claude-opus-5-5", "medium"))[0]
    assert [piece["quote"] for piece in result["mapping"]["assessment"]["evidence"]] == [METHOD_QUOTE]
    assert [check["outcome"] for check in result["baseline"]["citations"]] == ["verified"]


def test_a_finding_lowered_only_because_a_quotation_failed_is_marked():
    wrong = item("LS mean", "specified", METHOD[1], "least squares means will be omitted")
    # A lone wrong quotation ends as a statement that the SAP does not have it. The mark says the ledger named nothing as missing.
    client = Client(answer([wrong], "established"))
    result = list(run_ledger(FAMILY, [COMPONENT], PAGES, RULES, client, "claude-opus-5-5", "medium"))[0]
    assert result["mapping"]["assessment"]["status"] == "not_found_in_supplied_sap"
    assert result["ledger"]["lowered"] == ["claim_finding"] and result["ledger"]["lowered_by_quotation_only"] is True
    # A detail the ledger itself calls not specified is the other case, alone or beside a failed quotation.
    assert settle(answer([SE_MISSING], "established"), SAP)[1]["lowered_by_quotation_only"] is False
    assert settle(answer([wrong, SE_MISSING], "established"), SAP)[1]["lowered_by_quotation_only"] is False
    assert settle(answer([LS_MEAN, wrong], "established"), SAP)[1]["lowered_by_quotation_only"] is True
    # Nothing lowered: no mark, though the quotation failed.
    assert settle(answer([LS_MEAN, wrong], "partly_established", questions=["Is SE planned?"]), SAP)[1]["lowered_by_quotation_only"] is False
    # The mark follows the finding that was lowered, here the item.
    week = item("Week 12", "specified", METHOD[1], "at Week 13", kind="visit_or_window")
    settled, record = settle(answer([LS_MEAN], "established", [week], "established"), SAP)
    assert record["lowered"] == ["applies_to_finding"] and record["lowered_by_quotation_only"] is True


def test_a_detail_the_ledger_leaves_out_is_not_caught():
    # Known limit: code checks the entries the model wrote. The label also states SE, and this ledger does not list it.
    settled, record = settle(answer([LS_MEAN], "established"), SAP)
    assert settled["claim_finding"] == "established" and record["lowered"] == [] and settled["open_questions"] == []
    # The same answer with the detail listed as not specified is lowered.
    assert settle(answer([LS_MEAN, SE_MISSING], "established"), SAP)[0]["claim_finding"] == "partly_established"


class Client:
    """Stands in for anthropic.Anthropic: the first call is the assessment, the second the conflict check."""

    def __init__(self, first):
        self.first, self.calls = first, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.calls.append(request)
        text = json.dumps(self.first) if len(self.calls) == 1 else json.dumps({"slots": [], "question": ""})
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn", model=request["model"],
                               usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 10}))


def test_a_run_writes_the_two_pass_record_with_the_ledger_beside_it():
    client = Client(answer([LS_MEAN, SE_MISSING], "established", [POPULATION_ITEM], "established"))
    result = list(run_ledger(FAMILY, [COMPONENT], PAGES, RULES, client, "claude-opus-5-5", "medium"))[0]
    assessment = result["mapping"]["assessment"]
    assert assessment["status"] == "partially_supported" and result["baseline"]["rule_failures"] == []
    assert "The SAP passages quoted do not specify: SE." in assessment["open_questions"]
    assert [piece["page"] for piece in assessment["evidence"]] == [METHOD[1], POPULATION[1]]
    assert result["ledger"]["lowered"] == ["claim_finding"] and result["ledger"]["status_before_conflict_check"] == "partially_supported"
    assert client.calls[0]["output_config"] == {"effort": "medium", "format": ANSWER_FORMAT}
    assert len(client.calls) == 2 and result["baseline"]["model_calls"] == 2  # the second call is the frozen conflict check
    # An answer that cannot be read is handed to the reviewer, as in the baseline.
    broken = list(run_ledger(FAMILY, [COMPONENT], PAGES, RULES, Client({"claim": "x"}), "claude-opus-5-5", "medium"))[0]
    assert broken["mapping"]["assessment"]["status"] == "needs_review" and broken["ledger"] is None
