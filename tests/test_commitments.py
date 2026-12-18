"""The commitment check: one reader lists what a label commits to from the component alone, a second judges each against the SAP.

Every label and SAP sentence here is fictional.
"""

import json
import sys

import pytest

from traceability import commitments
from traceability.commitments import (JUDGE_FORMAT, JUDGE_INSTRUCTIONS, LIST_FORMAT, LIST_INSTRUCTIONS, check_entry, judge,
                                      list_commitments)
from traceability.rubric import RUBRIC

from conftest import METHOD, OTHER_VISIT, POPULATION, SAP_ID, SAP_VERSION
from test_agent import METHOD_QUOTE, PAGES
from test_audit import COMPONENT, Client, recorded, reply, whole_sap

MODEL = "claude-opus-5-5"
LS_QUOTE = "Least squares means and standard errors will be presented"
WEEK_QUOTE = "Change from baseline at Week 12 will be analyzed with an ANCOVA model"
RATIONALE = "The SAP prescribes LS means and standard errors."


def commitment(detail, part_of="label", needs_sap=True):
    return {"detail": detail, "part_of": part_of, "needs_sap": needs_sap, "why": "The label names it."}


def found(number, page=METHOD[1], quotation=LS_QUOTE):
    return {"number": number, "specified": True, "page": page, "quotation": quotation, "why": "The passage prescribes it."}


def absent(number):
    return {"number": number, "specified": False, "page": 0, "quotation": "", "why": "No passage prescribes it for this visit."}


LISTED = {"commitments": [commitment("LS mean of the change from baseline"), commitment("SE of the LS mean"),
                          commitment("Week 12", "item"), commitment("Statistic row layout", needs_sap=False)]}
ALL_FOUND = {"commitments": [found(1), found(2), found(3, quotation=WEEK_QUOTE)]}
ONE_MISSING = {"commitments": [found(1), absent(2), found(3, quotation=WEEK_QUOTE)]}
ITEM_MISSING = {"commitments": [found(1), found(2), absent(3)]}
NONE_FOUND = {"commitments": [absent(1), absent(2), absent(3)]}


def check(before, *bodies, **options):
    sap, client = whole_sap(), Client(*bodies)
    return check_entry(before, "table", client, MODEL, "medium", sap, sap.document(), **options), client


def test_stage_1_is_sent_the_component_and_the_rule_and_no_sap_and_no_answer():
    before = recorded()
    after, client = check(before, LISTED, ALL_FOUND)
    request = client.calls[0]
    assert request["system"] == LIST_INSTRUCTIONS and RUBRIC in LIST_INSTRUCTIONS
    assert request["output_config"] == {"effort": "medium", "format": LIST_FORMAT}
    sent = json.loads(request["messages"][0]["content"])
    assert sent == {"component": {key: COMPONENT[key] for key in ("kind", "label", "context")}, "output_type": "table"}
    everything = json.dumps(request, ensure_ascii=False)
    for _, _, _, text in (POPULATION, METHOD, OTHER_VISIT):  # no sentence of the SAP
        assert text not in everything
    assert METHOD_QUOTE not in everything and SAP_ID not in everything
    assessment, checks = before["mapping"]["assessment"], before["baseline"]["checks"]
    for words in (RATIONALE, assessment["rationale"], checks["claim"], assessment["evidence"][0]["passage_id"]):
        assert words and words not in everything
    assert "baseline" in before and "commitments" not in before  # the entry given is left as it was
    assert after["commitments"]["listed"] == LISTED["commitments"]


def test_stage_2_is_sent_the_whole_sap_and_the_commitments_and_nothing_the_first_reader_wrote():
    before = recorded()
    sap = whole_sap()
    _, client = check(before, LISTED, ALL_FOUND)
    request = client.calls[1]
    assert request["system"][0] == {"type": "text", "text": JUDGE_INSTRUCTIONS} and RUBRIC in JUDGE_INSTRUCTIONS
    assert request["system"][1] == {"type": "text", "text": sap.document(), "cache_control": {"type": "ephemeral"}}
    assert request["output_config"] == {"effort": "medium", "format": JUDGE_FORMAT}
    message = request["messages"][0]["content"]
    sent = json.loads(message)
    assert set(sent) == {"component", "output_type", "commitments"} and set(sent["component"]) == {"kind", "label", "context"}
    # Only the commitments the SAP has to specify, numbered in the order stage 1 gave them.
    assert sent["commitments"] == [{"number": 1, "detail": "LS mean of the change from baseline", "part_of": "label"},
                                   {"number": 2, "detail": "SE of the LS mean", "part_of": "label"},
                                   {"number": 3, "detail": "Week 12", "part_of": "item"}]
    assessment, checks = before["mapping"]["assessment"], before["baseline"]["checks"]
    assert assessment["evidence"][0]["quote"] == METHOD_QUOTE
    for words in (RATIONALE, checks["claim"], checks["applies_to"], checks["claim_finding"], METHOD_QUOTE,
                  assessment["evidence"][0]["passage_id"], "supported", "rationale", "status", "evidence", "The label names it."):
        assert words not in message
    for words in (RATIONALE, checks["claim"], assessment["evidence"][0]["passage_id"]):
        assert words not in request["system"][0]["text"] and words not in request["system"][1]["text"]


def test_every_commitment_specified_leaves_the_answer_as_recorded():
    before = recorded()
    for flag_only in (False, True):
        after, client = check(before, LISTED, ALL_FOUND, flag_only=flag_only)
        record = after["commitments"]
        assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"] and len(client.calls) == 2
        assert (record["ran"], record["usable"], record["flagged"], record["lowered"], record["all_missing"]) == (True, True, False, False, False)
        assert record["missing"] == [] and "unverified" not in record and "findings_after" not in record
        assert record["status_before"] == "supported" and record["served_models"] == {"list": MODEL, "judge": MODEL}
        assert record["usage"] == {"list": {"input_tokens": 700, "output_tokens": 90}, "judge": {"input_tokens": 700, "output_tokens": 90}}
        assert [item["outcome"] for item in record["judged"]] == ["specified"] * 3
        assert [item["quotation_check"] for item in record["judged"]] == ["verified"] * 3


def test_some_specified_and_some_missing_lowers_the_status_and_asks_about_each_missing_commitment():
    before = recorded()
    before["mapping"]["assessment"]["open_questions"] = ["The SAP does not specify: SE of the LS mean."]  # asked already
    after, _ = check(before, LISTED, ONE_MISSING)
    assessment, record = after["mapping"]["assessment"], after["commitments"]
    assert assessment["status"] == "partially_supported"
    assert assessment["open_questions"] == ["The SAP does not specify: SE of the LS mean."]  # not asked twice
    assert (record["flagged"], record["lowered"], record["all_missing"]) == (True, True, False)
    assert record["missing"] == ["SE of the LS mean"] and record["status_before"] == "supported"
    assert record["findings_after"] == {"claim_finding": "partly_established", "applies_to_finding": None}
    assert [item["outcome"] for item in record["judged"]] == ["specified", "not_specified", "specified"]
    # Everything else in the answer and the retrieval is as recorded.
    assert after["mapping"]["assessment"]["evidence"] == before["mapping"]["assessment"]["evidence"]
    assert after["retrieval"] == before["retrieval"]
    # A missing part of the item leaves the claim established.
    item, _ = check(recorded(), LISTED, ITEM_MISSING)
    assert item["mapping"]["assessment"]["status"] == "partially_supported"
    assert item["mapping"]["assessment"]["open_questions"] == ["The SAP does not specify: Week 12."]
    assert item["commitments"]["findings_after"] == {"claim_finding": "established", "applies_to_finding": "not_established"}


def test_with_flag_only_the_mapping_and_the_retrieval_are_equal_to_the_recorded_ones_in_every_branch():
    for judged in (ALL_FOUND, ONE_MISSING, ITEM_MISSING, NONE_FOUND, {"commitments": [found(1), found(2, page=POPULATION[1]), absent(3)]},
                   {"other": 1}):
        before = recorded()
        after, _ = check(before, LISTED, judged, flag_only=True)
        assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"]
        assert after["component"] == before["component"] and after["commitments"]["lowered"] is False
    flagged, _ = check(recorded(), LISTED, ONE_MISSING, flag_only=True)
    record = flagged["commitments"]
    assert (record["flagged"], record["lowered"], record["missing"]) == (True, False, ["SE of the LS mean"])
    assert "findings_after" not in record


def test_every_commitment_missing_is_not_lowered_and_is_marked_for_a_person():
    for flag_only in (False, True):
        before = recorded()
        after, _ = check(before, LISTED, NONE_FOUND, flag_only=flag_only)
        record = after["commitments"]
        assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"]
        assert (record["flagged"], record["lowered"], record["all_missing"]) == (True, False, True)
        assert record["missing"] == ["LS mean of the change from baseline", "SE of the LS mean", "Week 12"]
        assert record["suggested_evidence"] == [] and "findings_after" not in record


def test_a_quotation_that_is_not_on_its_page_is_unverified_and_the_status_stands():
    # The words are on page 9. The answer names page 4, then words that are on no page, then no words at all.
    for slip, outcome in ((found(2, page=POPULATION[1]), "on_another_page"), (found(2, quotation="Standard errors are shown in brackets"), "not_found"),
                          (found(2, quotation=""), "empty"), (found(2, page=99), "on_another_page")):
        before = recorded()
        after, _ = check(before, LISTED, {"commitments": [found(1), slip, absent(3)]})
        record = after["commitments"]
        assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"]
        assert record["usable"] is True and record["unverified"] == ["SE of the LS mean"]
        assert (record["flagged"], record["lowered"], record["all_missing"]) == (False, False, False)
        assert [item["outcome"] for item in record["judged"]] == ["specified", "unverified", "not_specified"]
        assert record["judged"][1]["quotation_check"] == outcome
        assert record["missing"] == ["Week 12"]  # what the answer said, kept for the reader of the record


def test_verified_quotations_are_kept_as_suggested_evidence_and_never_added_to_the_answer():
    for flag_only in (False, True):
        before = recorded()
        after, _ = check(before, LISTED, ONE_MISSING, flag_only=flag_only)
        assert after["mapping"]["assessment"]["evidence"] == before["mapping"]["assessment"]["evidence"]
        assert after["retrieval"]["candidates"] == before["retrieval"]["candidates"]
        suggested = after["commitments"]["suggested_evidence"]
        assert [(item["page"], item["quote"]) for item in suggested] == [(METHOD[1], LS_QUOTE), (METHOD[1], WEEK_QUOTE)]
        assert all(item["passage_id"].startswith(f"{SAP_ID}:p{METHOD[1]}") and item["extraction"] == "pdf_text" for item in suggested)
    # The same quotation for two commitments is suggested once.
    after, _ = check(recorded(), LISTED, ALL_FOUND)
    assert len(after["commitments"]["suggested_evidence"]) == 2


def test_quotations_are_located_in_a_sap_built_from_pages():
    sap = whole_sap()
    listed = [commitment("LS mean"), commitment("SD"), commitment("Median")]
    sd = "will be summarized with means and standard deviations"
    answer = {"commitments": [found(1, quotation="Least  squares means\nand standard errors"), found(2, page=OTHER_VISIT[1], quotation=sd),
                              found(3, quotation="east squares means and standard errors")]}
    entries, usage, served = judge(COMPONENT, "table", listed, sap, sap.document(), Client(answer), MODEL, "medium")
    assert [item["quotation_check"] for item in entries] == ["verified", "verified", "not_found"]  # a match inside a word does not count
    assert [item["outcome"] for item in entries] == ["specified", "specified", "unverified"]
    assert entries[0]["quotation"] == "Least squares means and standard errors" and entries[1]["passage"]["page"] == OTHER_VISIT[1]
    assert entries[1]["passage"]["quote"] == sd and "passage" not in entries[2]
    assert usage == {"input_tokens": 700, "output_tokens": 90} and served == MODEL


@pytest.mark.parametrize("body", [
    reply(LISTED, stop="max_tokens"),
    reply({"other": 1}),
    reply({"commitments": "none"}),
    reply({"commitments": ["LS mean"]}),
    {"commitments": []},
    {"commitments": [commitment("Week 12", "item")]},                       # no entry for the label itself
    {"commitments": [commitment("LS mean", "label", 1)]},                   # an integer where a boolean belongs
    {"commitments": [commitment("LS mean", "details")]},
    {"commitments": [commitment(" ")]},
    {"commitments": [{"detail": "LS mean", "part_of": "label", "needs_sap": True}]},
])
def test_an_unusable_stage_1_answer_stops_the_check_and_changes_nothing(body):
    before = recorded()
    after, client = check(before, body)
    record = after["commitments"]
    assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"] and len(client.calls) == 1
    assert (record["ran"], record["usable"], record["unusable_stage"]) == (True, False, "list")
    assert (record["flagged"], record["lowered"], record["missing"], record["all_missing"]) == (False, False, [], False)
    assert "judged" not in record and list(record["usage"]) == ["list"]
    assert list_commitments(COMPONENT, "table", Client(body), MODEL, "medium")[0] is None


@pytest.mark.parametrize("body", [
    reply(ONE_MISSING, stop="refusal"),
    reply({"found": []}),
    {"commitments": [found(1), absent(2)]},                                                   # one entry short
    {"commitments": [found(1), absent(2), found(3, quotation=WEEK_QUOTE), absent(4)]},        # one too many
    {"commitments": [absent(2), found(1), found(3, quotation=WEEK_QUOTE)]},                   # another order
    {"commitments": [found(1), {**absent(2), "number": "2"}, absent(3)]},
    {"commitments": [found(1), {**found(2), "page": "9"}, absent(3)]},
    {"commitments": [found(1), {**found(2), "page": 9.0}, absent(3)]},
    {"commitments": [found(1), {**found(2), "page": True}, absent(3)]},
    {"commitments": [found(1), {**found(2), "page": None}, absent(3)]},
    {"commitments": [found(1), {**found(2), "specified": 1}, absent(3)]},
    {"commitments": [found(1), {**absent(2), "specified": 0}, absent(3)]},
    {"commitments": [found(1), {**absent(2), "page": 9}, absent(3)]},                         # not specified, yet it names a page
    {"commitments": [found(1), {**absent(2), "quotation": LS_QUOTE}, absent(3)]},
    {"commitments": [found(1), {**found(2), "quotation": None}, absent(3)]},
])
def test_an_unusable_stage_2_answer_changes_nothing_and_is_no_finding_about_the_sap(body):
    before = recorded()
    after, client = check(before, LISTED, body)
    record = after["commitments"]
    assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"] and len(client.calls) == 2
    assert (record["ran"], record["usable"], record["unusable_stage"]) == (True, False, "judge")
    assert (record["flagged"], record["lowered"], record["missing"], record["all_missing"]) == (False, False, [], False)
    assert "judged" not in record and len(record["listed"]) == 4 and set(record["usage"]) == {"list", "judge"}


def test_an_answer_that_was_not_supported_is_not_sent():
    for status in ("partially_supported", "not_found_in_supplied_sap", "needs_review"):
        before = recorded(status)
        after, client = check(before)
        assert client.calls == [] and after["commitments"] == {"ran": False}
        assert after["mapping"] == before["mapping"] and after["retrieval"] == before["retrieval"]


@pytest.mark.parametrize("judged", [ALL_FOUND, ONE_MISSING, NONE_FOUND, {"commitments": [found(1), found(2, page=POPULATION[1]), absent(3)]}])
def test_a_second_run_on_a_usable_record_makes_no_call_and_returns_the_entry_unchanged(judged):
    first, _ = check(recorded(), LISTED, judged)
    for flag_only in (False, True):
        again, client = check(first, flag_only=flag_only)
        assert again == first and client.calls == []


def test_a_second_run_asks_again_where_the_first_answer_was_unusable():
    # Stage 1 was unusable: both stages run.
    first, _ = check(recorded(), {"other": 1})
    again, client = check(first, LISTED, ONE_MISSING)
    assert len(client.calls) == 2 and again["mapping"]["assessment"]["status"] == "partially_supported"
    # Stage 2 was unusable: the list of stage 1 is kept and only stage 2 is paid for again.
    first, _ = check(recorded(), LISTED, {"other": 1})
    again, client = check(first, ONE_MISSING)
    assert len(client.calls) == 1 and client.calls[0]["output_config"]["format"] == JUDGE_FORMAT
    assert again["commitments"]["usable"] is True and again["commitments"]["lowered"] is True
    assert again["commitments"]["listed"] == first["commitments"]["listed"] and "unusable_stage" not in again["commitments"]


def test_a_label_with_nothing_the_sap_has_to_specify_gets_no_stage_2_call():
    before = recorded()
    after, client = check(before, {"commitments": [commitment("Statistic row layout", needs_sap=False)]})
    record = after["commitments"]
    assert len(client.calls) == 1 and after["mapping"] == before["mapping"]
    assert (record["usable"], record["judged"], record["flagged"], record["lowered"]) == (True, [], False, False)


def test_the_budget_is_checked_before_each_call_and_every_call_reports_its_usage():
    order = []
    check(recorded(), LISTED, ALL_FOUND, before_call=lambda: order.append("check"),
          on_usage=lambda usage, served: order.append((usage["input_tokens"], served)))
    assert order == ["check", (700, MODEL), "check", (700, MODEL)]


def test_the_prompts_name_no_label_of_the_fixtures_and_keep_the_plain_style():
    for prompt in (LIST_INSTRUCTIONS, JUDGE_INSTRUCTIONS, commitments.__doc__):
        for words in ("\u2014", "\u2013", "\u201c", "\u2019", "rather than", "crucial", "robust", "enhance", "highlight", COMPONENT["label"]):
            assert words not in prompt
    assert "mention and does not count" in JUDGE_INSTRUCTIONS and "shown\ntogether" in LIST_INSTRUCTIONS


def write_inputs(tmp_path, monkeypatch, entries, client):
    manifest = {"partition_status": "frozen", "families": [{
        "family_id": "TEST", "source_status": "verified_pair", "sap": {"document_id": SAP_ID, "version": SAP_VERSION},
        "shells": [{"document_id": "TEST-TABLE-1", "type": "table"}]}]}
    (tmp_path / "data").mkdir()
    (tmp_path / "data/source-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    run = tmp_path / "run.jsonl"
    run.write_text("".join(json.dumps(item) + "\n" for item in entries), encoding="utf-8")
    monkeypatch.setattr(commitments, "ROOT", tmp_path)
    monkeypatch.setattr(commitments, "extract_pages", lambda sap, pdf, ocr=False: iter(PAGES))
    monkeypatch.setattr(commitments.anthropic, "Anthropic", lambda: client)
    return run


@pytest.mark.parametrize("flag_only", [False, True])
def test_main_reads_a_run_file_and_writes_the_entries_with_the_record_and_a_summary(tmp_path, monkeypatch, capsys, flag_only):
    entries = [recorded(), recorded("partially_supported"), recorded(), recorded(), recorded()]
    wrong_page = {"commitments": [found(1), found(2, page=POPULATION[1]), absent(3)]}
    client = Client(LISTED, ONE_MISSING, LISTED, NONE_FOUND, LISTED, wrong_page, {"other": 1})
    run = write_inputs(tmp_path, monkeypatch, entries, client)
    summary = tmp_path / "out/summary.json"
    arguments = ["commitments", "--run", str(run), "--family", "TEST", "--pdf", str(tmp_path / "sap.pdf"), "--model", MODEL,
                 "--workers", "1", "--max-usd", "5", "--summary", str(summary), *(["--flag-only"] if flag_only else [])]
    monkeypatch.setattr(sys, "argv", arguments)
    commitments.main()
    written = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [item["component"] for item in written] == [item["component"] for item in entries]
    assert client.calls[0]["output_config"]["format"] == LIST_FORMAT and client.calls[1]["system"][1]["text"] == whole_sap().document()
    assert json.loads(client.calls[0]["messages"][0]["content"])["output_type"] == "table"
    lowered = 0 if flag_only else 1
    assert [item["mapping"]["assessment"]["status"] for item in written] == [
        "supported" if flag_only else "partially_supported", "partially_supported", "supported", "supported", "supported"]
    if flag_only:
        assert [item["mapping"] for item in written] == [item["mapping"] for item in entries]
        assert [item["retrieval"] for item in written] == [item["retrieval"] for item in entries]
    totals = json.loads(summary.read_text(encoding="utf-8"))
    assert {key: totals[key] for key in ("components", "written", "checked", "without_a_usable_answer", "with_an_unverified_quotation",
                                         "flagged_for_the_reviewer", "lowered_to_partially_supported", "all_missing", "calls")} == {
        "components": 5, "written": 5, "checked": 4, "without_a_usable_answer": 1, "with_an_unverified_quotation": 1,
        "flagged_for_the_reviewer": 2, "lowered_to_partially_supported": lowered, "all_missing": 1, "calls": 7}
    assert totals["statuses"] == ({"supported": 4, "partially_supported": 1} if flag_only else {"supported": 3, "partially_supported": 2})
    assert totals["model"] == MODEL and totals["flag_only"] is flag_only and totals["max_usd"] == 5 and totals["estimated_usd"] > 0
    assert totals["seconds"] >= 0 and totals["estimated_usd"] == 0.0322  # seven calls of both stages at $0.0046 each
    # The written file is a run file again: a second run over it calls the model only for the entry with no usable answer.
    run.write_text("".join(json.dumps(item) + "\n" for item in written), encoding="utf-8")
    second = Client(LISTED, ALL_FOUND)
    monkeypatch.setattr(commitments.anthropic, "Anthropic", lambda: second)
    commitments.main()
    again = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert again[:4] == written[:4] and len(second.calls) == 2 and again[4]["commitments"]["usable"] is True


def test_main_requires_the_family_and_the_pdf_and_refuses_a_run_of_another_family(tmp_path, monkeypatch, capsys):
    other = json.loads(json.dumps(recorded()))  # a copy: the fixture component is shared between tests
    other["component"]["family_id"] = "OTHER"
    client = Client()
    run = write_inputs(tmp_path, monkeypatch, [other], client)
    for arguments in (["--run", str(run)], ["--run", str(run), "--family", "TEST"], ["--run", str(run), "--pdf", "sap.pdf"],
                      ["--run", str(run), "--family", "TEST", "--pdf", "sap.pdf"]):
        monkeypatch.setattr(sys, "argv", ["commitments", *arguments])
        with pytest.raises(SystemExit):
            commitments.main()
    assert client.calls == [] and capsys.readouterr().out == ""


def test_a_commitment_listed_twice_is_judged_once():
    # Judged twice, one answer could say specified and the other not, and the status would be lowered on a contradiction.
    twice = {"commitments": [commitment("SE of the LS mean"), commitment("se  of the LS mean"), commitment("Week 12", "item")]}
    before = recorded()
    after, client = check(before, twice, {"commitments": [found(1), found(2, quotation=WEEK_QUOTE)]})
    sent = json.loads(client.calls[1]["messages"][0]["content"])
    assert sent["commitments"] == [{"number": 1, "detail": "SE of the LS mean", "part_of": "label"},
                                   {"number": 2, "detail": "Week 12", "part_of": "item"}]
    assert after["mapping"] == before["mapping"] and len(after["commitments"]["listed"]) == 3
    assert [item["outcome"] for item in after["commitments"]["judged"]] == ["specified", "specified"]
    # An answer with an entry for each listed line has the wrong count and is unusable.
    after, _ = check(before, twice, {"commitments": [found(1), absent(2), found(3, quotation=WEEK_QUOTE)]})
    assert after["mapping"] == before["mapping"] and after["commitments"]["unusable_stage"] == "judge"


def test_a_supported_answer_with_no_evidence_is_checked_like_any_other():
    before = recorded()
    before["mapping"]["assessment"]["evidence"] = []
    after, client = check(before, LISTED, ONE_MISSING)
    assert len(client.calls) == 2 and after["mapping"]["assessment"]["status"] == "partially_supported"
    assert after["mapping"]["assessment"]["evidence"] == [] and len(after["commitments"]["suggested_evidence"]) == 2
    flagged, _ = check(before, LISTED, ONE_MISSING, flag_only=True)
    assert flagged["mapping"] == before["mapping"] and flagged["retrieval"] == before["retrieval"]


@pytest.mark.parametrize("page", [0, -1, 10**30])
def test_a_page_the_sap_does_not_have_beside_specified_true_is_unverified_and_the_status_stands(page):
    before = recorded()
    after, _ = check(before, LISTED, {"commitments": [found(1, page=page), found(2), absent(3)]})
    record = after["commitments"]
    assert after["mapping"] == before["mapping"] and record["unverified"] == ["LS mean of the change from baseline"]
    assert (record["flagged"], record["lowered"]) == (False, False) and record["judged"][0]["quotation_check"] == "on_another_page"
    assert [(item["page"], item["quote"]) for item in record["suggested_evidence"]] == [(METHOD[1], LS_QUOTE)]


def test_with_flag_only_a_second_run_after_an_unusable_stage_2_answer_changes_no_mapping():
    before = recorded()
    first, _ = check(before, LISTED, {"other": 1}, flag_only=True)
    for judged in (ONE_MISSING, NONE_FOUND, ALL_FOUND):
        again, client = check(first, judged, flag_only=True)
        assert again["mapping"] == before["mapping"] and again["retrieval"] == before["retrieval"] and len(client.calls) == 1
        assert again["commitments"]["usable"] is True and again["commitments"]["lowered"] is False
        assert set(again["commitments"]["usage"]) == {"list", "judge"}


def test_main_stops_at_the_spending_limit_between_the_two_stages_and_still_writes_the_summary(tmp_path, monkeypatch, capsys):
    client = Client(LISTED)
    run = write_inputs(tmp_path, monkeypatch, [recorded(), recorded()], client)
    summary = tmp_path / "summary.json"
    monkeypatch.setattr(sys, "argv", ["commitments", "--run", str(run), "--family", "TEST", "--pdf", "sap.pdf", "--model", MODEL,
                                      "--workers", "1", "--max-usd", "0.004", "--summary", str(summary)])
    with pytest.raises(commitments.budget.CapReached):
        commitments.main()
    totals = json.loads(summary.read_text(encoding="utf-8"))
    # The stage 1 call cost $0.0046, which is past the limit, so stage 2 did not start and no entry was written.
    assert len(client.calls) == 1 and capsys.readouterr().out == ""
    assert (totals["components"], totals["written"], totals["calls"], totals["estimated_usd"]) == (2, 0, 1, 0.0046)


def own_words(prompt):
    """A prompt without the shared rule, with runs of white space as one space."""
    return " ".join(prompt.replace(RUBRIC, "\n").split())


def test_the_prompts_hold_no_development_label_that_the_shared_rule_and_the_audit_do_not_already_use():
    from pathlib import Path
    from traceability import audit
    allowed = " ".join((RUBRIC + audit.INSTRUCTIONS + audit.LOOK_INSTRUCTIONS).split()).casefold()
    files = sorted((Path(commitments.__file__).resolve().parents[1] / "benchmark/development").glob("*/components.jsonl"))
    labels = {" ".join(json.loads(line)["label"].split()).casefold() for path in files for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}
    assert labels
    for prompt in (LIST_INSTRUCTIONS, JUDGE_INSTRUCTIONS):
        own = own_words(prompt).casefold()
        assert [label for label in labels if label and label in own and label not in allowed] == []


def test_where_the_prompts_restate_the_rule_they_use_its_words():
    rule = " ".join(RUBRIC.split())
    listing = ("as a population label, a parameter row, a title, or a footnote does", "listing column that only identifies or locates a record",
               "colours, line styles, symbols", "offsets for readability", "change the numbers shown or which data appear",
               "statistics named together", "(N=XX)")
    judging = ("specifically or through a general rule that covers it", "provides for that item in this population and analysis",
               "A general rule does not establish the thing it is applied to.")
    for prompt, phrases in ((LIST_INSTRUCTIONS, listing), (JUDGE_INSTRUCTIONS, judging)):
        for phrase in phrases:
            assert phrase in rule and phrase in own_words(prompt)


def test_stage_1_says_which_joined_things_the_sap_has_to_specify():
    # Two statistics that share a cell are layout. Without this line a right answer for such a row could be lowered.
    own = own_words(LIST_INSTRUCTIONS)
    assert "If each keeps its own value and they only share a cell, as two statistics named together do, it is layout and takes false." in own
    assert "as when two variables become one value or two groups share one count, it takes true" in own
    assert "Each of the things still has its own entry." in own


def test_stage_2_is_told_what_an_item_entry_needs_and_that_one_passage_can_serve_several():
    own = own_words(JUDGE_INSTRUCTIONS)
    assert '"item" identifies the item the claim applies to. It is specified when the SAP provides for that item' in own
    assert "One passage can specify several, and it can be quoted for each." in own
    assert "supported" not in own and "first reader" not in own  # it is not told how the answer was recorded
