import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from traceability.agent import TOOLS, run_agent, summarize
from traceability.review import load_run

from conftest import METHOD, OTHER_VISIT, POPULATION, SAP_ID, SAP_VERSION, entry, findings

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas/traceability.schema.json").read_text())
FAMILY = {"family_id": "TEST", "sap": {"document_id": SAP_ID, "version": SAP_VERSION},
          "shells": [{"document_id": "TEST-TABLE-1", "authenticity": "authentic", "linked_sap_id": SAP_ID}]}
EXTRA = ("TEST-SAP-v1:p20:1", 20, "9.1 Display conventions", "Percentages are displayed to one decimal place.")
# Fictional SAP pages. A numbered heading line starts each page so passages carry a section.
PAGES = [(item[1], item[1] + 1, f"{item[2]}\n\n{item[3]}\n", "pdf_text") for item in (POPULATION, METHOD, OTHER_VISIT, EXTRA)]
RULES = [{"convention_id": "not-applicable-em-dash", "scope": "fixtures", "rule": "em dash"}]
METHOD_QUOTE = "Least squares means and standard errors will be presented by treatment group, using the FAS."
POPULATION_QUOTE = "includes all randomized participants who received at least one dose"


def use(name, **arguments):
    return SimpleNamespace(type="tool_use", id=f"call-{name}-{len(json.dumps(arguments))}", name=name, input=arguments)


def submit(status, evidence=(), questions=(), conventions=()):
    return use("submit_assessment", **findings(status), rationale="Checked population, endpoint, visit, and statistic.",
               evidence=[{"passage_id": pid, "quote": quote} for pid, quote in evidence],
               open_questions=list(questions), convention_ids=list(conventions))


class FakeClient:
    """Stands in for anthropic.Anthropic. Each queued turn is a list of content blocks."""

    def __init__(self, *turns, stop_reason=None):
        self.turns, self.calls, self.stop_reason = list(turns), [], stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        content = self.turns.pop(0)
        stop = self.stop_reason or ("tool_use" if any(block.type == "tool_use" for block in content) else "end_turn")
        return SimpleNamespace(content=content, stop_reason=stop, model=kwargs["model"],
                               usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 10}))


def run(client, pages=None, **limits):
    components = [entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]]
    return list(run_agent(FAMILY, components, pages or PAGES, RULES, client, "claude-opus-5-5", "medium", SCHEMA, **limits))[0]


def results_sent(client, call):
    return client.calls[call]["messages"][-1]["content"]


def test_tools_are_strict_and_first_turn_carries_code_retrieved_candidates():
    assert all(tool["strict"] and tool["input_schema"]["additionalProperties"] is False for tool in TOOLS)
    client = FakeClient([submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    result = run(client)
    first = client.calls[0]
    assert "tool_choice" not in first and [tool["name"] for tool in first["tools"]][-1] == "submit_assessment"
    payload = json.loads(first["messages"][0]["content"])
    assert METHOD[0] in [passage["passage_id"] for passage in payload["candidates"]]
    assert result["mapping"]["assessment"]["status"] == "supported"
    steps = result["agent"].pop("steps")
    assert [step["type"] for step in steps] == ["started", "model_call", "answer_accepted"]
    assert all(step["seconds"] >= 0 for step in steps)
    assert result["agent"] == {"context": "retrieved", "lookups": [], "model_calls": 1, "handed_off": False,
                               "checks": findings("supported"),
                               "usage": {"input_tokens": 100, "output_tokens": 10}, "served_models": ["claude-opus-5-5"]}


def test_model_gathers_more_evidence_then_cites_a_passage_it_looked_up():
    client = FakeClient(
        [use("search_sap", query="display decimal places percentages"), use("read_section", heading="4.1")],
        [submit("supported", [(POPULATION[0], POPULATION_QUOTE), (METHOD[0], METHOD_QUOTE), (EXTRA[0], "one decimal place")])])
    result = run(client, top_k=1)
    sent = results_sent(client, 1)
    assert [block["type"] for block in sent] == ["tool_result", "tool_result"]
    assert json.loads(sent[0]["content"])["lookups_remaining"] == 5
    assert EXTRA[0] in [passage["passage_id"] for passage in json.loads(sent[0]["content"])["passages"]]
    assert [passage["passage_id"] for passage in json.loads(sent[1]["content"])["passages"]] == [POPULATION[0]]
    assert client.calls[1]["messages"][1]["role"] == "assistant"
    evidence = result["mapping"]["assessment"]["evidence"]
    assert [(item["page"], item["section"]) for item in evidence] == [
        (4, "4.1 Analysis populations"), (9, "7.2 Primary endpoint analysis"), (20, "9.1 Display conventions")]
    assert [lookup["tool"] for lookup in result["agent"]["lookups"]] == ["search_sap", "read_section"]
    assert {passage["passage_id"] for passage in result["retrieval"]["candidates"]} >= {POPULATION[0], METHOD[0], EXTRA[0]}


def test_quote_from_the_wrong_visit_is_rejected_then_corrected():
    wrong = submit("supported", [(METHOD[0], "Change from baseline at Week 24 will be summarized")])
    client = FakeClient([wrong], [submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    result = run(client)
    rejection = results_sent(client, 1)[0]
    assert rejection["is_error"] and "not an exact continuous substring" in rejection["content"]
    assert result["mapping"]["assessment"]["evidence"][0]["quote"] == METHOD_QUOTE


def test_passage_never_shown_to_the_model_cannot_be_cited():
    client = FakeClient([submit("supported", [(EXTRA[0], "one decimal place")])],
                        [submit("supported", [(EXTRA[0], "one decimal place")])])
    result = run(client, top_k=1)
    assert "not one of the supplied candidates" in results_sent(client, 1)[0]["content"]
    assert result["agent"]["handed_off"] and result["mapping"]["assessment"]["status"] == "needs_review"
    assert result["mapping"]["assessment"]["evidence"] == []


def test_lookup_limit_is_enforced_and_loop_always_ends_with_a_record():
    endless = [[use("search_sap", query=f"query {number}")] for number in range(20)]
    client = FakeClient(*endless)
    result = run(client, max_lookups=2, max_submissions=1)
    assert len(result["agent"]["lookups"]) == 2
    assert len(client.calls) == 2 + 1 + 3
    assert "No lookups remain" in results_sent(client, 3)[0]["content"]
    assert result["agent"]["handed_off"] and result["mapping"]["assessment"]["status"] == "needs_review"
    assert result["mapping"]["assessment"]["open_questions"]


def test_model_that_stops_without_submitting_is_nudged_once_then_handed_off():
    text = [SimpleNamespace(type="text", text="The row looks supported.")]
    client = FakeClient(text, text, text)
    result = run(client)
    assert len(client.calls) == 2 and "submit_assessment" in client.calls[1]["messages"][-1]["content"]
    assert result["agent"]["handed_off"]


def test_refusal_is_handed_off():
    client = FakeClient([submit("supported", [(METHOD[0], METHOD_QUOTE)])], stop_reason="refusal")
    assert run(client)["agent"]["handed_off"]


def test_abstention_and_run_file_round_trip(tmp_path):
    client = FakeClient([use("search_sap", query="em dash not applicable cell")],
                        [submit("not_found_in_supplied_sap")])
    result = run(client)
    assert result["mapping"]["assessment"] == {
        "status": "not_found_in_supplied_sap", "evidence": [], "convention_ids": [], "open_questions": [],
        "rationale": "Checked population, endpoint, visit, and statistic. Searches run: first keyword retrieval "
                     'for the component (8 passages); search_sap "em dash not applicable cell".'}
    path = tmp_path / "run.jsonl"
    path.write_text(json.dumps(result) + "\n")
    assert len(load_run(path)) == 1
    totals = summarize([result], "claude-opus-5-5", "medium")
    assert (totals["model_calls"], totals["lookups"], totals["handed_off_to_reviewer"]) == (2, {"search_sap": 1}, 0)


def test_convention_is_refused_on_an_authentic_shell():
    answer = submit("not_found_in_supplied_sap", conventions=["not-applicable-em-dash"])
    client = FakeClient([answer], [use("read_page", page=20)], [submit("not_found_in_supplied_sap")])
    run(client)
    assert "was not supplied" in results_sent(client, 1)[0]["content"]


def test_not_found_without_a_lookup_is_sent_back_once_and_costs_no_submission():
    client = FakeClient([submit("not_found_in_supplied_sap")], [use("read_section", heading="9.1")],
                        [submit("not_found_in_supplied_sap")])
    result = run(client, max_submissions=1)
    assert "needs a documented search" in results_sent(client, 1)[0]["content"]
    assessment = result["mapping"]["assessment"]
    assert assessment["status"] == "not_found_in_supplied_sap" and not result["agent"]["handed_off"]
    assert assessment["rationale"].endswith('Searches run: first keyword retrieval for the component (8 passages); read_section "9.1".')


def test_not_found_is_accepted_without_lookups_when_none_are_allowed():
    result = run(FakeClient([submit("not_found_in_supplied_sap")]), max_lookups=0)
    assert result["mapping"]["assessment"]["status"] == "not_found_in_supplied_sap"


def cite(status, evidence=(), questions=()):
    """A whole-SAP answer: page numbers and quotations, no passage IDs."""
    return use("submit_assessment", **findings(status), rationale="Read the whole SAP.",
               evidence=[{"page": page, "quote": quote} for page, quote in evidence],
               open_questions=list(questions), convention_ids=[])


def test_whole_sap_mode_sends_the_cached_document_first_and_locates_quotes_by_page():
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE), (POPULATION[1], POPULATION_QUOTE)])])
    result = run(client, context="full")
    first = client.calls[0]
    document, task = first["messages"][0]["content"]
    assert document["cache_control"] == {"type": "ephemeral"} and METHOD[3] in document["text"]
    assert f"=== SAP page {METHOD[1]} ===" in document["text"] and "candidates" in json.loads(task["text"])
    assert [tool["name"] for tool in first["tools"]] == ["search_sap", "submit_assessment"]
    assert "whole supplied SAP is in the first message" in first["system"]
    evidence = result["mapping"]["assessment"]["evidence"]
    assert [(item["passage_id"], item["page"]) for item in evidence] == [(METHOD[0], METHOD[1]), (POPULATION[0], POPULATION[1])]
    assert result["agent"]["context"] == "full" and result["agent"]["model_calls"] == 1


def test_whole_sap_mode_rejects_a_quote_on_the_wrong_page_and_says_where_it_is():
    client = FakeClient([cite("supported", [(POPULATION[1], METHOD_QUOTE)])],
                        [cite("supported", [(METHOD[1], METHOD_QUOTE)])])
    result = run(client, context="full")
    message = results_sent(client, 1)[0]
    assert message["is_error"] and f"It occurs on SAP page {METHOD[1]}." in message["content"]
    assert result["mapping"]["assessment"]["status"] == "supported" and result["agent"]["model_calls"] == 2


def test_whole_sap_mode_hands_off_after_two_unverifiable_answers():
    invented = cite("supported", [(METHOD[1], "A sentence the SAP does not contain.")])
    result = run(FakeClient([invented], [invented]), context="full")
    assert result["agent"]["handed_off"] and result["mapping"]["assessment"]["status"] == "needs_review"
    assert result["mapping"]["assessment"]["evidence"] == []


def test_whole_sap_mode_accepts_an_absence_without_a_lookup_and_records_what_was_read():
    client = FakeClient([cite("not_found_in_supplied_sap")])
    result = run(client, context="full")
    assert len(client.calls) == 1 and result["agent"]["lookups"] == []
    assert result["mapping"]["assessment"]["rationale"].endswith(
        f"Searches run: read of the whole supplied SAP text, pages {POPULATION[1]} to {EXTRA[1]}.")


def test_whole_sap_mode_still_limits_searches_and_refuses_the_page_tools():
    client = FakeClient([use("search_sap", query="decimal places"), use("read_page", page=9)],
                        [use("search_sap", query="percentages")],
                        [cite("not_found_in_supplied_sap")])
    result = run(client, context="full", max_lookups=1)
    first, second = results_sent(client, 1), results_sent(client, 2)
    assert json.loads(first[0]["content"])["lookups_remaining"] == 0 and first[1]["content"] == "Unknown tool."
    assert second[0]["is_error"] and "No lookups remain" in second[0]["content"]
    assert [item["tool"] for item in result["agent"]["lookups"]] == ["search_sap"]


def test_step_events_report_lookups_rejections_and_the_accepted_answer():
    events = []
    client = FakeClient([use("search_sap", query="least squares means")],
                        [submit("supported", [(METHOD[0], "Change from baseline at Week 24")])],
                        [submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    run(client, on_event=events.append)
    kinds = [event["type"] for event in events]
    assert kinds == ["started", "model_call", "lookup", "model_call", "answer_rejected", "model_call", "answer_accepted"]
    assert events[2]["tool"] == "search_sap" and events[4]["attempt"] == 1 and events[-1]["status"] == "supported"


def test_auto_context_uses_the_whole_sap_only_when_it_is_small_enough(monkeypatch):
    import traceability.agent as agent_module
    index = agent_module.SapIndex(FAMILY["sap"], PAGES)
    assert index.context_for("auto") == "full" and index.context_for("retrieved") == "retrieved"
    monkeypatch.setattr(agent_module, "FULL_CONTEXT_CHARACTERS", 10)
    assert index.context_for("auto") == "retrieved"


def test_first_message_names_the_output_type_from_the_shell():
    family = {**FAMILY, "shells": [{**FAMILY["shells"][0], "type": "listing"}]}
    components = [entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]]
    client = FakeClient([submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    list(run_agent(family, components, PAGES, RULES, client, "claude-opus-5-5", "medium", SCHEMA))
    assert json.loads(client.calls[0]["messages"][0]["content"])["output_type"] == "listing"


def test_scanned_pages_are_sent_as_images_after_the_text_and_kept_out_of_the_log(tmp_path, monkeypatch):
    import traceability.agent as agent_module
    scanned = (30, 31, "Treatment Group For Tables Dummy1 1 Dummy2 2", "ocr")
    rendered = []
    monkeypatch.setattr(agent_module, "render_page", lambda pdf, pdf_page, dpi=110: rendered.append(pdf_page) or b"png-bytes")
    index = agent_module.SapIndex(FAMILY["sap"], [*PAGES, scanned], pdf=tmp_path / "sap.pdf")
    components = [entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]]
    client, log = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])]), tmp_path / "log.jsonl"
    list(run_agent(FAMILY, components, index, RULES, client, "claude-opus-5-5", "medium", SCHEMA, context="full", log=log))
    list(run_agent(FAMILY, components, index, RULES, FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])]),
                   "claude-opus-5-5", "medium", SCHEMA, context="full"))
    assert rendered == [31]  # rendered once and reused
    document, label, image, task = client.calls[0]["messages"][0]["content"]
    assert "cache_control" not in document and "SAP page 30" in label["text"]
    assert image["type"] == "image" and image["cache_control"] == {"type": "ephemeral"}
    assert image["source"]["media_type"] == "image/png" and "candidates" in json.loads(task["text"])
    logged = json.loads(log.read_text())["messages"][0]["content"]
    assert logged[2]["type"] == "image" and "source" not in logged[2] and len(logged[2]["sha256"]) == 64


def test_no_images_are_sent_without_a_pdf_or_in_retrieved_context():
    scanned = (30, 31, "Treatment Group For Tables Dummy1 1 Dummy2 2", "ocr")
    components = [entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]]
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])])
    list(run_agent(FAMILY, components, [*PAGES, scanned], RULES, client, "claude-opus-5-5", "medium", SCHEMA, context="full"))
    assert [block["type"] for block in client.calls[0]["messages"][0]["content"]] == ["text", "text"]


# A general rule of the fictional SAP that covers every summary table, and so the row under test.
GENERAL = ("TEST-SAP-v1:p14:1", 14, "9.2 Summary tables",
           "Every summary table of a continuous endpoint presents the median and the interquartile range by treatment group.")
CONFLICT_PAGES = [*PAGES, (GENERAL[1], GENERAL[1] + 1, f"{GENERAL[2]}\n\n{GENERAL[3]}\n", "pdf_text")]
RULE_QUOTE = "Every summary table of a continuous endpoint presents the median and the interquartile range"
SCOPE_QUOTE = "Every summary table of a continuous endpoint"


def slot(name, label, value, relation, page=0, quote="", governs="this_component", scope_page=None, scope_quote=None):
    """One slot of a conflict-check answer. The scope quotation defaults to the rule quotation."""
    return {"slot": name, "label_value": label, "sap_value": value, "relation": relation, "page": page, "quote": quote,
            "governs": governs, "scope": "Why the rule covers this component.",
            "scope_page": page if scope_page is None else scope_page, "scope_quote": quote if scope_quote is None else scope_quote}


def slots(*items, question=""):
    """A conflict-check answer as the model returns it: one JSON text block."""
    return [SimpleNamespace(type="text", text=json.dumps({"slots": list(items), "question": question}))]


def general_conflict(**changes):
    """The model reports that the general rule on page 14 prescribes another statistic for the row."""
    return slot(**{"name": "statistic", "label": "LS mean (SE)", "value": "median and the interquartile range",
                   "relation": "different", "page": GENERAL[1], "quote": RULE_QUOTE, "scope_quote": SCOPE_QUOTE, **changes})


def checked(*answer, **limits):
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])], slots(*answer))
    return run(client, CONFLICT_PAGES, context="full", conflict_check=True, **limits)


def test_conflict_check_turns_a_supported_answer_into_needs_review_and_cites_the_other_side():
    events = []
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])],
                        slots(general_conflict(),
                              slot("time origin", "Change from baseline", "Change from baseline", "same"),
                              question="Does this row report LS means or medians?"))
    result = run(client, CONFLICT_PAGES, context="full", conflict_check=True, on_event=events.append)
    assessment = result["mapping"]["assessment"]
    assert assessment["status"] == "needs_review" and assessment["open_questions"] == ["Does this row report LS means or medians?"]
    assert [item["page"] for item in assessment["evidence"]] == [METHOD[1], GENERAL[1]]
    assert ("Conflict check: statistic: the label states 'LS mean (SE)', SAP page 14 prescribes "
            "'median and the interquartile range'.") in assessment["rationale"]
    check = result["agent"]["conflict_check"]
    assert (check["status_before"], check["conflicts"], len(check["slots"])) == ("supported", 1, 2)
    assert check["slots"][0]["set_aside_because"] == []
    assert result["agent"]["model_calls"] == 2 and result["agent"]["usage"]["input_tokens"] == 200
    second = client.calls[1]
    assert "tools" not in second and second["output_config"]["format"]["type"] == "json_schema"
    assert "find out whether the SAP prescribes something else" in second["system"]
    assert json.loads(second["messages"][0]["content"][-1]["text"])["assessor_finding"]["status"] == "supported"
    assert events[-1]["type"] == "conflict_check" and events[-1]["status"] == "needs_review"
    assert events[-1]["conflicts"][0]["scope_quote"] == SCOPE_QUOTE


def test_a_conflict_is_written_into_the_findings_and_the_status_follows_from_them():
    from traceability.rubric import derive_status

    result = checked(general_conflict())
    agent = result["agent"]
    # The findings on record give the status on record. The assessor's own findings are kept beside the check.
    assert agent["checks"]["claim_finding"] == "conflicting"
    assert derive_status(agent["checks"]["claim_finding"], agent["checks"]["applies_to_finding"]) == "needs_review"
    assert agent["conflict_check"]["checks_before"] == findings("supported")
    assert agent["conflict_check"]["status_before"] == "supported"
    assert agent["steps"][-1]["checks"]["claim_finding"] == "conflicting"
    # Without a conflict the findings are the assessor's, untouched.
    calm = checked(slot("statistic", "LS mean (SE)", "LS mean (SE)", "same"))
    assert calm["agent"]["checks"] == findings("supported") == calm["agent"]["conflict_check"]["checks_before"]


def test_a_status_that_does_not_follow_from_the_findings_is_refused(monkeypatch):
    from traceability import agent

    def forged(decision, checks, conflicts, question, pool):
        return {**decision, "status": "needs_review"}, checks  # the status changes and the findings do not

    monkeypatch.setattr(agent, "apply_conflicts", forged)
    with pytest.raises(ValueError, match="does not follow from the recorded findings"):
        checked(general_conflict())


@pytest.mark.parametrize("change, failed", [
    # The rule is stated for another population, endpoint, visit, or analysis, or the model cannot tell.
    ({"governs": "another_population_endpoint_visit_or_analysis"}, "governs_this_component"),
    ({"governs": "cannot_tell"}, "governs_this_component"),
    # The words that say what the rule applies to are not in the SAP, or are not given.
    ({"scope_quote": "applies to the primary endpoint at Week 12"}, "scope_quote_verified"),
    ({"scope_quote": ""}, "scope_quote_verified"),
    ({"scope_page": METHOD[1]}, "scope_quote_verified"),
    # The quotation does not carry the value the model says the SAP prescribes.
    ({"value": "geometric mean"}, "sap_value_in_quote"),
    ({"value": ""}, "sap_value_in_quote"),
    # The value said to be prescribed is the label's own value, so nothing differs.
    ({"label": "median", "value": "median"}, "sap_value_in_quote"),
    # The quotation of the rule is not on the cited page.
    ({"page": METHOD[1], "scope_page": GENERAL[1]}, "quote_verified"),
])
def test_a_difference_that_fails_a_check_is_set_aside_with_the_reason(change, failed):
    result = checked(general_conflict(**change))
    check = result["agent"]["conflict_check"]
    assert result["mapping"]["assessment"]["status"] == "supported" and result["agent"]["checks"] == findings("supported")
    assert check["conflicts"] == 0 and check["differences_not_verified"] == 1
    assert failed in check["slots"][0]["set_aside_because"]
    assert result["agent"]["steps"][-1]["slots"][0]["set_aside_because"] == check["slots"][0]["set_aside_because"]


def test_a_rule_for_another_visit_or_endpoint_is_no_conflict_however_similar_the_words():
    """The row is the primary endpoint at Week 12. Page 11 gives the statistic for the secondary endpoint at Week 24."""
    quote = "Change from baseline at Week 24 will be summarized with means and standard deviations"
    # A careful answer records the mention as silence and says what the rule is stated for.
    careful = checked(slot("statistic", "LS mean (SE)", "means and standard deviations", "silent",
                           governs="another_population_endpoint_visit_or_analysis"))
    assert careful["mapping"]["assessment"]["status"] == "supported"
    assert careful["agent"]["conflict_check"]["differences_not_verified"] == 0
    # An answer that calls it a difference and still says the rule is for another visit is set aside.
    careless = checked(slot("statistic", "LS mean (SE)", "means and standard deviations", "different", OTHER_VISIT[1], quote,
                            governs="another_population_endpoint_visit_or_analysis"))
    assert careless["mapping"]["assessment"]["status"] == "supported"
    assert careless["agent"]["conflict_check"]["slots"][0]["set_aside_because"] == ["governs_this_component"]
    # The instruction tells the model which of the two this is.
    system = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])], slots())
    run(system, CONFLICT_PAGES, context="full", conflict_check=True)
    text = " ".join(system.calls[1]["system"].split())
    assert "A value the SAP gives for another population, another endpoint, another visit, or another analysis is a mention." in text
    assert "Do not report a difference that a more specific SAP statement resolves" in text
    # The check reports what the SAP says. It does not decide that the SAP's own value is a placeholder or a mistake.
    assert "Read the SAP as written." in text and "Whether the SAP's value should stand is for the reviewer to decide" in text


def test_conflict_with_an_unverifiable_quote_is_dropped_and_the_answer_stands():
    result = checked(general_conflict(quote="A rule the SAP does not contain.", value="rule"))
    assert result["mapping"]["assessment"]["status"] == "supported"
    check = result["agent"]["conflict_check"]
    assert check["conflicts"] == 0 and check["slots"][0]["quote_verified"] is False


def test_conflict_about_a_value_the_label_does_not_state_is_dropped():
    # The visit comes from the row's context, not from its label, so it is another component's claim.
    result = checked(slot("visit", "Week 12", "Week 24", "different", OTHER_VISIT[1], "Change from baseline at Week 24"))
    assert result["mapping"]["assessment"]["status"] == "supported"
    found = result["agent"]["conflict_check"]["slots"][0]
    assert found["label_value_in_label"] is False and found["quote_verified"] is True
    assert found["set_aside_because"] == ["label_value_in_label"]


def test_conflict_check_runs_only_on_answers_that_found_support_and_only_in_full_context():
    absent = FakeClient([cite("not_found_in_supplied_sap")])
    assert "conflict_check" not in run(absent, context="full", conflict_check=True)["agent"] and len(absent.calls) == 1
    retrieved = FakeClient([submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    assert "conflict_check" not in run(retrieved, conflict_check=True)["agent"] and len(retrieved.calls) == 1
    result = checked(slot("statistic", "LS mean (SE)", "LS mean (SE)", "same"))
    assert result["mapping"]["assessment"]["status"] == "supported" and result["agent"]["conflict_check"]["conflicts"] == 0


def test_an_unreadable_conflict_answer_leaves_the_assessment_unchanged():
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])], [SimpleNamespace(type="text", text="not json")])
    result = run(client, context="full", conflict_check=True)
    assert result["mapping"]["assessment"]["status"] == "supported"
    assert result["agent"]["conflict_check"]["usable_answer"] is False
    # The step says the check was unusable, and the run summary counts it, so it is never shown as a pass.
    assert result["agent"]["steps"][-1]["usable"] is False
    checks = summarize([result], "claude-opus-5-5", "medium")["conflict_checks"]
    assert checks == {"ran": 1, "without_a_usable_answer": 1, "changed_the_status": 0, "with_a_difference_not_verified": 0}
    # A reply of the wrong shape is also no usable answer, and both calls are still counted as spend.
    from traceability.budget import Budget
    spend = Budget("claude-opus-5-5", max_usd=5)
    odd = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])], [SimpleNamespace(type="text", text='{"slots": ["x"]}')])
    result = list(run_agent(FAMILY, [entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]], PAGES, RULES,
                            odd, "claude-opus-5-5", "medium", SCHEMA, context="full", conflict_check=True, on_usage=spend.add))[0]
    assert result["agent"]["conflict_check"]["usable_answer"] is False and spend.spent == pytest.approx(0.0012)


def test_the_spending_limit_is_checked_before_every_model_call(tmp_path):
    """A component whose next call the limit refuses is not recorded, and no call is made past the limit."""
    from traceability.budget import Budget

    components = [entry(name, "table_row", "Change from baseline, LS mean (SE)")["component"] for name in ("a", "b", "c")]
    # Each stand-in call costs $0.0006. The limit is reached after the first component's two calls.
    spend = Budget("claude-opus-5-5", max_usd=0.0011)
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])], slots(),
                        [cite("supported", [(METHOD[1], METHOD_QUOTE)])], slots())
    done = list(run_agent(FAMILY, components, PAGES, RULES, client, "claude-opus-5-5", "medium", SCHEMA, context="full",
                          conflict_check=True, on_usage=spend.add, stop=spend.exhausted, before_call=spend.check))
    assert [item["component"]["component_id"].split(":")[-1] for item in done] == ["a"] and len(client.calls) == 2

    # Reached between the two calls of one component: the second call is not made and the component is not recorded.
    spend = Budget("claude-opus-5-5", max_usd=0.0005)
    client = FakeClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])], slots())
    done = list(run_agent(FAMILY, components, PAGES, RULES, client, "claude-opus-5-5", "medium", SCHEMA, context="full",
                          conflict_check=True, on_usage=spend.add, stop=spend.exhausted, before_call=spend.check))
    assert done == [] and len(client.calls) == 1 and spend.spent == pytest.approx(0.0006)


def test_spend_is_reported_per_call_and_a_cap_stops_new_components_without_dropping_finished_ones():
    from traceability.budget import Budget

    spend = Budget("claude-opus-5-5", max_usd=0.001)  # the stand-in bills $0.0006 a call
    components = [entry(f"row-{number}", "table_row", "Change from baseline, LS mean (SE)")["component"] for number in range(6)]
    client = FakeClient(*[[submit("supported", [(METHOD[0], METHOD_QUOTE)])] for _ in components])
    results = list(run_agent(FAMILY, components, PAGES, RULES, client, "claude-opus-5-5", "medium", SCHEMA,
                             on_usage=spend.add, stop=spend.exhausted))
    assert len(results) == len(client.calls) == 2 and spend.spent == pytest.approx(0.0012)

    failing = FakeClient([submit("supported", [(METHOD[0], METHOD_QUOTE)])])  # the second component has no reply queued
    spend = Budget("claude-opus-5-5", max_usd=5)
    with pytest.raises(IndexError):
        list(run_agent(FAMILY, components[:2], PAGES, RULES, failing, "claude-opus-5-5", "medium", SCHEMA, on_usage=spend.add))
    assert spend.spent == pytest.approx(0.0006)  # the call that was made is counted although the run failed


def test_a_call_served_by_another_model_is_named_in_the_spend_report():
    from traceability.budget import Budget

    spend = Budget("claude-opus-5-5", max_usd=1)
    spend.add({"input_tokens": 1_000_000}, "claude-opus-5-5")
    assert spend.report() == {"estimated_usd": 4.0, "max_usd": 1}
    spend.add({"input_tokens": 1_000_000}, "some-fallback-model")
    assert spend.report()["served_by_models_without_a_recorded_price"] == ["some-fallback-model"]


def test_quotations_must_be_whole_words_and_long_enough():
    from traceability.sap_text import Sap, find_whole, too_short

    assert find_whole("opulation", "the population set") == -1 and find_whole("population", "the population set") == 4
    assert find_whole("(SD)", "Mean (SD) by visit") == 5 and find_whole("", "anything") == -1
    assert too_short("a") and too_short("n") and too_short("FAS") and not too_short("Mean (SD)") and not too_short("Median")
    # Numbers and hyphenated words are whole or not at all.
    for quote, text in (("5 mg daily", "a dose of 10.5 mg daily"), ("000 participants", "about 1,000 participants"),
                        ("05 significance level", "at the 0.05 significance level"), ("alpha of 0.", "alpha of 0.025 one-sided"),
                        ("randomized participants", "all non-randomized participants"), ("the non", "the non-inferiority margin")):
        assert find_whole(quote, text) == -1, quote
    for quote, text in (("for all efficacy analyses", "used for all efficacy analyses. Patients"), ("at the 0.05 level", "tested at the 0.05 level."),
                        ("(FAS)", "Full Analysis Set (FAS) includes"), ("set", "reset the set"), ("N=XX", "ANB020 (N=XX)")):
        assert find_whole(quote, text) >= 0, quote
    sap = Sap(FAMILY["sap"], PAGES)
    assert sap.check(METHOD[1], "east squares means")[0] != "verified"   # starts inside a word
    assert sap.check(METHOD[1], "a")[0] == "too_short" and sap.check(METHOD[1], "ANCOVA")[0] == "verified"
    assert sap.check(METHOD[1], "Least squares means")[0] == "verified"
    # A one-letter label value cannot be "found" inside another word of the label.
    found = checked(slot("statistic", "n", "Week 24", "different", OTHER_VISIT[1],
                         "Change from baseline at Week 24"))["agent"]["conflict_check"]["slots"][0]
    assert found["label_value_in_label"] is False and found["quote_verified"] is True


def test_a_one_word_rule_can_be_a_conflict_and_an_unverifiable_difference_is_counted():
    result = checked(slot("statistic", "LS mean (SE)", "ANCOVA", "different", METHOD[1], "ANCOVA"))
    assert result["mapping"]["assessment"]["status"] == "needs_review" and result["agent"]["conflict_check"]["conflicts"] == 1

    result = checked(slot("statistic", "LS mean (SE)", "FAS", "different", METHOD[1], "FAS"))
    check = result["agent"]["conflict_check"]
    assert result["mapping"]["assessment"]["status"] == "supported" and check["conflicts"] == 0
    assert check["differences_not_verified"] == 1 and result["agent"]["steps"][-1]["differences_not_verified"] == 1
    assert summarize([result], "claude-opus-5-5", "medium")["conflict_checks"]["with_a_difference_not_verified"] == 1


def test_two_cut_out_passages_on_one_page_never_share_an_id():
    from traceability.sap_text import Sap

    words = [f"w{number}" for number in range(160)]  # longer than one cut-out, so the two cut-outs differ
    text = " ".join(words[:5]) + ".\n\nHeading\n\n" + " ".join(words[5:12]) + ".\n\nAnother\n\n" + " ".join(words[12:])
    book = Sap({"document_id": "S", "version": "1", "pdf_pages": [1, 1]}, [(1, 1, text, "pdf_text")])
    one = book.check(1, "w4. Heading w5 w6")           # crosses the first heading, near the top of the page
    two = book.check(1, "w11. Another w12 w13 w14")    # crosses the second, still near the top
    assert one[0] == two[0] == "verified" and one[1]["text"] != two[1]["text"]
    assert one[1]["passage_id"] != two[1]["passage_id"]
    assert book.check(1, "w4. Heading w5 w6")[1]["passage_id"] == one[1]["passage_id"]  # and an ID is stable
