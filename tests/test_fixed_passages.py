"""The fixed-passage LLM: one call per component on passages that code chose, for comparison with the agent's loop.

Every SAP sentence and shell label here is fictional. The agent run files are written by the real agent
loop with a stand-in client, so what a run file records is what traceability.agent writes.
"""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from traceability import agent, fixed_passages
from traceability.agent import SapIndex, run_agent
from traceability.budget import Budget
from traceability.fixed_passages import choose, passage_document, read_agent_run, run_fixed, shown_to_agent, summarize_fixed
from traceability.llm_baseline import INSTRUCTIONS, run_baseline
from traceability.review import load_run

from conftest import METHOD, OTHER_VISIT, POPULATION, SAP_ID, SAP_VERSION, entry
from test_agent import FAMILY, METHOD_QUOTE, RULES, SCHEMA, cite, submit, use
from test_agent import FakeClient as AgentClient
from test_llm_baseline import FakeClient, answer

ROOT = Path(__file__).resolve().parents[1]
MODEL = "claude-opus-5-5"


def page(number, heading, *paragraphs, method="pdf_text"):
    return (number, number + 1, heading + "\n\n" + "\n\n".join(paragraphs) + "\n", method)


# A fictional SAP of 13 passages. Eleven share a term with the component below. Pages 14 and 20 share none,
# so the keyword ranking never returns them and only a lookup reaches them.
PAGES = [
    page(2, "2.1 Study design", "Participants are randomized to Treatment A or Treatment B for 24 weeks."),
    page(POPULATION[1], POPULATION[2], POPULATION[3]),
    page(5, "4.2 Per protocol set", "The Per Protocol Set excludes participants with a major protocol deviation before Week 12."),
    page(6, "5.1 Baseline definition", "Baseline is the last value recorded before the first dose of study treatment."),
    page(7, "6.1 Primary endpoint", "The primary endpoint is the change from baseline in the symptom score at Week 12.",
         "The symptom score ranges from 0 to 40 and a higher score is worse."),
    page(METHOD[1], METHOD[2], METHOD[3]),
    page(10, "7.3 Sensitivity analysis", "The primary endpoint analysis will be repeated in the Per Protocol Set."),
    page(OTHER_VISIT[1], OTHER_VISIT[2], OTHER_VISIT[3]),
    page(12, "8.1 Missing data", "Missing values at Week 12 are not imputed in the primary analysis."),
    page(13, "8.2 Subgroups", "Treatment effects are presented by region and by sex."),
    page(14, "9.1 Safety", "Adverse events are coded with MedDRA and listed by participant."),
    page(20, "9.4 Display conventions", "Percentages are displayed to one decimal place."),
]
COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]
SECOND = entry("population", "population_label", "Full Analysis Set")["component"]
SAFETY, DISPLAY = f"{SAP_ID}:p14:1", f"{SAP_ID}:p20:1"
SAFETY_QUOTE = "Adverse events are coded with MedDRA"


def new_index(pages=PAGES):
    return SapIndex(FAMILY["sap"], pages)


def ids(passages):
    return [passage["passage_id"] for passage in passages]


def looking_agent():
    """A stand-in agent that runs three lookups. Two return a passage it had not seen, and one returns a first candidate."""
    return AgentClient([use("search_sap", query="percentages decimal place"), use("read_page", page=14)],
                       [use("read_section", heading="4.1")],
                       [submit("supported", [(METHOD[0], METHOD_QUOTE)])])


def write_run(tmp_path, entries, name="agent-run.jsonl"):
    path = tmp_path / name
    path.write_text("".join(json.dumps(item) + "\n" for item in entries), encoding="utf-8")
    return path


def agent_run(tmp_path, client=None, **options):
    entries = list(run_agent(FAMILY, [COMPONENT], PAGES, RULES, client or looking_agent(), MODEL, "medium", SCHEMA, **options))
    return write_run(tmp_path, entries), entries


def run(client, selection, count=None, shown=None, components=(COMPONENT,), **options):
    index = new_index()
    chosen = choose(FAMILY, list(components), index, selection, count, shown)
    return list(run_fixed(FAMILY, list(components), index, chosen, RULES, client, MODEL, "medium", **options))


def document_sent(client, call=0):
    return client.calls[call]["system"][1]["text"]


def passage_lines(document):
    """The lines of a document that are passage text: everything but the first line and the marker lines."""
    return [line for line in document.split("\n")[1:] if line and not line.startswith(("=== ", "--- "))]


def sent_to(client):
    """IDs of the passages a stand-in agent client was sent, read from the messages of its calls, in the order sent."""
    found = []
    for message in (message for call in client.calls for message in call["messages"] if message["role"] == "user"):
        if isinstance(message["content"], str):
            found += ids(json.loads(message["content"]).get("candidates", [])) if message["content"].startswith("{") else []
            continue
        for block in message["content"]:
            if block["type"] == "tool_result" and not block.get("is_error"):
                found += ids(json.loads(block["content"])["passages"])
    return list(dict.fromkeys(found))


def texts(index, passage_ids):
    known = {passage["passage_id"]: passage["text"] for passage in index.passages}
    return sorted(known[passage_id] for passage_id in passage_ids)


# ---- The three ways to choose ----

def test_eight_first_passages_are_the_agents_first_view():
    index = new_index()
    first = index.first_candidates(COMPONENT, 8)
    client = FakeClient(answer("supported", [(9, METHOD_QUOTE)]))
    result = run(client, "first_passages", 8)[0]
    assert result["fixed_passages"]["passage_ids"] == ids(first) and len(first) == 8
    assert sorted(passage_lines(document_sent(client))) == texts(index, ids(first))
    # It is also what the agent's own first turn carries.
    looking = looking_agent()
    agent.trace_component(COMPONENT, index, False, RULES, looking, MODEL, "medium")
    assert ids(json.loads(looking.calls[0]["messages"][0]["content"])["candidates"]) == ids(first)
    assert result["fixed_passages"] == {"selection": "first_passages", "passages_asked": 8, "passages_sent": 8,
                                        "words_sent": sum(len(passage["text"].split()) for passage in first),
                                        "passages_not_whole_on_page": 0, "passage_ids": ids(first)}
    # The words claimed are the words of the document, once the first line and the marker lines are set aside.
    assert sum(len(line.split()) for line in passage_lines(document_sent(client))) == result["fixed_passages"]["words_sent"]


def test_what_the_run_file_records_is_the_pool_the_agent_loop_built(tmp_path, monkeypatch):
    pools, real = [], agent.trace_component

    def watched(*arguments, **options):
        decision, shown, trace = real(*arguments, **options)
        pools.append(ids(shown))
        return decision, shown, trace

    monkeypatch.setattr(agent, "trace_component", watched)
    looking = looking_agent()
    path, entries = agent_run(tmp_path, looking)
    index = new_index()
    first = ids(index.first_candidates(COMPONENT, 8))
    # The loop's pool: the eight first candidates, then the two passages the lookups added. The third lookup added none.
    assert pools == [[*first, DISPLAY, SAFETY]] and len(entries[0]["agent"]["lookups"]) == 3
    assert shown_to_agent(entries[0]) == pools[0]
    # Every lookup was answered, so the pool is also what the stand-in client was sent.
    assert sent_to(looking) == pools[0]
    assert read_agent_run(path, FAMILY, index) == {COMPONENT["component_id"]: (COMPONENT, pools[0], 8)}
    assert ids(entries[0]["retrieval"]["candidates"]) == pools[0]  # the agent also writes the pool here
    # A later step can add a passage to the candidates that the agent never saw. The trace still gives the pool.
    extra = next(passage for passage in index.passages if passage["passage_id"] == f"{SAP_ID}:p13:1")
    entries[0]["retrieval"]["candidates"].append(extra)
    assert read_agent_run(write_run(tmp_path, entries), FAMILY, index)[COMPONENT["component_id"]][1] == pools[0]


def test_a_lookup_that_was_never_answered_is_not_counted_as_shown(tmp_path):
    """The loop accepts an answer given in the same model call as a lookup. The lookup's passage is in the pool and
    in the run file's candidates, but the model was never sent it. The same holds when the loop stops at a lookup."""
    index = new_index()
    first = ids(index.first_candidates(COMPONENT, 8))
    wrong = submit("supported", [(METHOD[0], "words that are not in the cited passage")])
    for turns, lookups, sent in (
            # One call asks for page 14 and answers. The answer is accepted and page 14 is never sent.
            ([[use("read_page", page=14), submit("supported", [(METHOD[0], METHOD_QUOTE)])]], 1, first),
            # Page 20 is answered. Page 14 comes with the second rejected answer, where the loop hands off.
            ([[use("read_page", page=20), wrong], [use("read_page", page=14), wrong]], 2, [*first, DISPLAY])):
        client = AgentClient(*turns)
        path, entries = agent_run(tmp_path, client)
        assert len(entries[0]["agent"]["lookups"]) == lookups and SAFETY in ids(entries[0]["retrieval"]["candidates"])
        assert shown_to_agent(entries[0]) == sent_to(client) == sent
        shown = read_agent_run(path, FAMILY, index)
        # Neither selection gives this system the passage, or a place for it in the count.
        for selection in ("match_count", "replay"):
            fixed = FakeClient(answer("supported", [(9, METHOD_QUOTE)]))
            result = run(fixed, selection, shown=shown)[0]
            assert result["fixed_passages"]["passages_sent"] == len(sent) and "MedDRA" not in document_sent(fixed)
            assert result["fixed_passages"]["agent_passages_shown"] == len(sent)


def test_a_trace_whose_steps_and_lookups_disagree_is_refused(tmp_path):
    path, entries = agent_run(tmp_path)
    trace = entries[0]["agent"]
    cut = write_run(tmp_path, [{**entries[0], "agent": {**trace, "lookups": trace["lookups"][:-1]}}], "cut.jsonl")
    with pytest.raises(ValueError, match="its steps and its lookups disagree"):
        read_agent_run(cut, FAMILY, new_index())


def test_match_count_refuses_an_agent_that_started_from_another_ranking(tmp_path):
    class OtherRanking(SapIndex):
        """Stands in for an index with a reranker: other first candidates, the same lookups."""

        def first_candidates(self, component, limit):
            ranked = super().first_candidates(component, 11)
            return sorted(ranked, key=lambda passage: (passage["passage_id"] != METHOD[0], -ranked.index(passage)))[:limit]

    reranked = OtherRanking(FAMILY["sap"], PAGES)
    client = looking_agent()
    entries = list(run_agent(FAMILY, [COMPONENT], reranked, RULES, client, MODEL, "medium", SCHEMA))
    index = new_index()
    shown = read_agent_run(write_run(tmp_path, entries), FAMILY, index)
    assert shown[COMPONENT["component_id"]][1][:8] != ids(index.first_candidates(COMPONENT, 8))
    with pytest.raises(ValueError, match="first candidates in the run file are not the top of the BM25 ranking"):
        choose(FAMILY, [COMPONENT], index, "match_count", shown=shown)
    # Replay makes no claim about the ranking: it sends what that agent was sent.
    replayed = run(FakeClient(answer("supported", [(9, METHOD_QUOTE)])), "replay", shown=shown)[0]
    assert replayed["fixed_passages"]["passage_ids"] == sent_to(client)


def test_match_count_sends_as_many_passages_as_the_agent_saw_from_the_top_of_the_ranking(tmp_path):
    path, _ = agent_run(tmp_path)
    index = new_index()
    client = FakeClient(answer("supported", [(9, METHOD_QUOTE)]))
    result = run(client, "match_count", shown=read_agent_run(path, FAMILY, index))[0]
    ranked = index.first_candidates(COMPONENT, 10)
    assert result["fixed_passages"]["passage_ids"] == ids(ranked) and len(ranked) == 10
    assert (result["fixed_passages"]["selection"], result["fixed_passages"]["passages_asked"]) == ("match_count", 10)
    # The entry gives both amounts of reading: the same number of passages, and the words on each side.
    seen = sum(len(passage.split()) for passage in texts(index, shown_to_agent(load_run(path)[0])))
    assert (result["fixed_passages"]["agent_passages_shown"], result["fixed_passages"]["agent_words_shown"]) == (10, seen)
    assert result["fixed_passages"]["words_sent"] == sum(len(passage["text"].split()) for passage in ranked) != seen
    # Same amount, fixed choice: the two passages only the agent's lookups reached are not sent.
    assert SAFETY not in ids(ranked) and DISPLAY not in ids(ranked)
    assert "MedDRA" not in document_sent(client) and "one decimal place" not in document_sent(client)


def test_replay_sends_the_passages_the_agent_saw_in_one_call(tmp_path):
    path, entries = agent_run(tmp_path)
    index = new_index()
    client = FakeClient(answer("supported", [(9, METHOD_QUOTE), (14, SAFETY_QUOTE)]))
    result = run(client, "replay", shown=read_agent_run(path, FAMILY, index))[0]
    shown = shown_to_agent(entries[0])
    assert result["fixed_passages"]["passage_ids"] == shown and result["fixed_passages"]["passages_sent"] == 10
    assert sorted(passage_lines(document_sent(client))) == texts(index, shown)
    assert result["fixed_passages"]["words_sent"] == result["fixed_passages"]["agent_words_shown"] > 0
    assert len(client.calls) == 1 and "tools" not in client.calls[0]
    assert [check["outcome"] for check in result["baseline"]["citations"]] == ["verified", "verified"]


def test_the_ranking_can_hold_fewer_passages_than_asked_for():
    result = run(FakeClient(answer("not_found_in_supplied_sap")), "first_passages", 40)[0]
    assert (result["fixed_passages"]["passages_asked"], result["fixed_passages"]["passages_sent"]) == (40, 11)


# ---- What the model is sent ----

def test_the_document_holds_only_the_chosen_passages_under_the_page_markers():
    index = new_index()
    chosen = index.first_candidates(COMPONENT, 10)
    document = passage_document(index, chosen)
    lines = document.split("\n")
    assert lines[0] == (f"SAP {SAP_ID}, version {SAP_VERSION}. Selected passages of the SAP, grouped by page. "
                        "Other text of the SAP is not shown. Pages are numbered within the SAP.")
    # The page markers are those of the whole-SAP document, in page order, one for each page with a chosen passage.
    markers = [line for line in lines if line.startswith("=== ")]
    assert markers == [f"=== SAP page {number} ===" for number in (2, 4, 5, 6, 7, 9, 10, 11, 12)]
    assert set(markers) < set(index.sap.document().split("\n"))
    # Two passages of one page sit under one marker in SAP order, each after a line with its section heading.
    start = lines.index("=== SAP page 7 ===")
    assert lines[start + 1:start + 6] == [
        "--- Passage. Section: 6.1 Primary endpoint ---",
        "The primary endpoint is the change from baseline in the symptom score at Week 12.", "",
        "--- Passage. Section: 6.1 Primary endpoint ---",
        "The symptom score ranges from 0 to 40 and a higher score is worse."]
    # Nothing else is there: every other line is the text of a chosen passage, and no other SAP text appears.
    in_sap_order = [passage for passage in index.passages if passage["passage_id"] in ids(chosen)]
    assert passage_lines(document) == [passage["text"] for passage in in_sap_order] and len(in_sap_order) == 10
    left_out = [passage for passage in index.passages if passage["passage_id"] not in ids(chosen)]
    assert len(left_out) == 3 and all(passage["text"] not in document for passage in left_out)


def test_a_scanned_page_keeps_its_marker_and_a_passage_without_a_heading_says_so():
    scanned = page(3, "Appendix scan", "The change from baseline at Week 12 is tabulated by treatment.", method="ocr")
    index = new_index([scanned, *PAGES])
    passage = next(item for item in index.passages if item["page"] == 3)
    document = passage_document(index, [passage])
    assert document.split("\n")[1:] == ["", "=== SAP page 3 (text recognized from a scanned page) ===",
                                        "--- Passage. Section not identified ---", passage["text"]]
    assert "=== SAP page 3 (text recognized from a scanned page) ===" in index.sap.document()


def test_the_call_is_the_baselines_with_the_passages_in_place_of_the_sap(tmp_path):
    client = FakeClient(answer("supported", [(9, METHOD_QUOTE)]))
    run(client, "first_passages", 3, log=tmp_path / "log.jsonl")
    call = client.calls[0]
    instructions, document = call["system"]
    assert instructions == {"type": "text", "text": INSTRUCTIONS} and document["cache_control"] == {"type": "ephemeral"}
    assert "tools" not in call and call["output_config"]["format"]["type"] == "json_schema"
    assert set(json.loads(call["messages"][0]["content"])) == {"component", "output_type", "constructed_shell", "display_conventions"}
    assert json.loads((tmp_path / "log.jsonl").read_text())["component_id"] == COMPONENT["component_id"]


# ---- Quotations are checked against the whole SAP, the same rule as for the other systems ----

def test_a_quotation_from_a_passage_that_was_sent_verifies():
    result = run(FakeClient(answer("supported", [(9, METHOD_QUOTE)])), "first_passages", 8)[0]
    evidence = result["mapping"]["assessment"]["evidence"][0]
    assert METHOD[0] in result["fixed_passages"]["passage_ids"]
    assert (evidence["passage_id"], evidence["page"], evidence["quote"]) == (METHOD[0], 9, METHOD_QUOTE)
    assert result["baseline"]["citations"] == [{"page": 9, "quote": METHOD_QUOTE, "outcome": "verified"}]


def test_a_quotation_of_sap_text_that_was_not_sent_is_still_checked_against_the_full_sap():
    """The baseline, the agent in full context, and this system share one rule: a quotation counts when it is an
    exact stretch of the page it cites. What was sent plays no part, so the scorers treat every system alike."""
    given = answer("supported", [(14, SAFETY_QUOTE), (9, SAFETY_QUOTE), (14, "Adverse events are coded with WHO-DD")])
    client = FakeClient(given)
    result = run(client, "first_passages", 1)[0]
    assert result["fixed_passages"]["passage_ids"] == [f"{SAP_ID}:p7:1"] and "MedDRA" not in document_sent(client)
    assert [check["outcome"] for check in result["baseline"]["citations"]] == ["verified", "on_another_page", "not_found"]
    assert result["mapping"]["assessment"]["evidence"][0]["passage_id"] == SAFETY
    # The whole-SAP baseline records the same answer the same way.
    whole = list(run_baseline(FAMILY, [COMPONENT], PAGES, RULES, FakeClient(given), MODEL, "medium"))[0]
    assert whole["baseline"]["citations"] == result["baseline"]["citations"]
    assert whole["mapping"]["assessment"]["evidence"] == result["mapping"]["assessment"]["evidence"]
    assert whole["retrieval"]["candidates"] == result["retrieval"]["candidates"]


def test_a_passage_that_is_not_one_stretch_of_its_page_is_counted():
    """Segmentation drops a bare page number inside a paragraph, so the passage joins words the page keeps apart.
    A quotation across the join is in the passage, which is what the agent's check reads, and is not on the page."""
    split = page(3, "3.1 Visit windows",
                 "Change from baseline is tabulated at each visit of the plan\n12\nand every later visit is a safety visit.")
    index = new_index([split, *PAGES])
    joined = next(passage for passage in index.passages if passage["page"] == 3)
    across = "each visit of the plan and every later visit"
    assert across in joined["text"] and across not in index.sap.text[3]
    chosen = choose(FAMILY, [COMPONENT], index, "first_passages", 12)
    assert joined["passage_id"] in ids(chosen[COMPONENT["component_id"]]["passages"])
    client = FakeClient(answer("supported", [(3, across), (3, "every later visit is a safety visit")]))
    result = list(run_fixed(FAMILY, [COMPONENT], index, chosen, RULES, client, MODEL, "medium"))[0]
    assert [check["outcome"] for check in result["baseline"]["citations"]] == ["not_found", "verified"]
    assert result["fixed_passages"]["passages_not_whole_on_page"] == 1
    assert summarize_fixed([result], MODEL, "medium")["fixed_passages"]["passages_not_whole_on_page"] == 1
    # The agent's loop accepts the same quotation, because it checks the passage it was sent.
    looping = AgentClient([submit("supported", [(joined["passage_id"], across)])])
    decision, _, _ = agent.trace_component(COMPONENT, index, False, RULES, looping, MODEL, "medium", top_k=12)
    assert decision["status"] == "supported" and len(looping.calls) == 1


def test_a_rule_breaking_answer_is_recorded_as_rejected_without_a_retry():
    client = FakeClient(answer("supported"), answer("supported", [(9, METHOD_QUOTE)]))
    result = run(client, "first_passages", 8)[0]
    assert len(client.calls) == 1 and result["baseline"]["rule_failures"] == ["supported without a quotation"]
    assert result["mapping"]["assessment"]["status"] == "needs_review" and result["baseline"]["model_calls"] == 1


# ---- Refusals ----

def test_a_run_file_of_another_trial_or_sap_is_refused(tmp_path):
    path, _ = agent_run(tmp_path)
    with pytest.raises(ValueError, match="was run on another trial or SAP"):
        read_agent_run(path, {**FAMILY, "family_id": "OTHER"}, new_index())
    other_sap = SapIndex({"document_id": "OTHER-SAP-v1", "version": SAP_VERSION}, PAGES)
    with pytest.raises(ValueError, match="was run on another trial or SAP"):
        read_agent_run(path, FAMILY, other_sap)


def test_a_run_that_was_not_made_with_retrieved_context_is_refused(tmp_path):
    whole, _ = agent_run(tmp_path, AgentClient([cite("supported", [(METHOD[1], METHOD_QUOTE)])]), context="full")
    with pytest.raises(ValueError, match="was not run by the agent in retrieved context"):
        read_agent_run(whole, FAMILY, new_index())
    # A run of another system has no agent trace at all.
    baseline = write_run(tmp_path, run_baseline(FAMILY, [COMPONENT], PAGES, RULES, FakeClient(answer("supported", [(9, METHOD_QUOTE)])),
                                                MODEL, "medium"), "baseline-run.jsonl")
    with pytest.raises(ValueError, match="was not run by the agent in retrieved context"):
        read_agent_run(baseline, FAMILY, new_index())


def test_a_component_missing_from_the_run_file_or_changed_since_is_refused(tmp_path):
    path, _ = agent_run(tmp_path)
    index = new_index()
    shown = read_agent_run(path, FAMILY, index)
    for selection in ("match_count", "replay"):
        with pytest.raises(ValueError, match=f"{SECOND['component_id']} is not in the agent run file"):
            choose(FAMILY, [COMPONENT, SECOND], index, selection, shown=shown)
        with pytest.raises(ValueError, match="has another label or context in the agent run file"):
            choose(FAMILY, [{**COMPONENT, "label": "Change from baseline, median"}], index, selection, shown=shown)
    # Nothing is sent when any component is refused: the choice is made for every component before the first call.
    client = FakeClient(answer("supported", [(9, METHOD_QUOTE)]))
    with pytest.raises(ValueError, match="is not in the agent run file"):
        run(client, "replay", shown=shown, components=(COMPONENT, SECOND))
    assert client.calls == []


def test_a_run_cut_from_other_sap_text_is_refused(tmp_path):
    path, entries = agent_run(tmp_path)
    # The same passage ID with other words: the page was extracted differently when the agent ran.
    changed = [item if item[0] != 9 else page(9, METHOD[2], METHOD[3].replace("ANCOVA", "MMRM")) for item in PAGES]
    with pytest.raises(ValueError, match="p9:1 is not in this extraction of the SAP"):
        read_agent_run(path, FAMILY, new_index(changed))
    # A passage ID this extraction does not have.
    with pytest.raises(ValueError, match="p20:1 is not in this extraction of the SAP"):
        read_agent_run(path, FAMILY, new_index(PAGES[:-1]))
    # A run that records another version of extraction, and a trace with no record of the first candidates.
    old = write_run(tmp_path, [{**entries[0], "run_settings": {"system": "agent", "extractor": "older/1"}}], "old.jsonl")
    with pytest.raises(ValueError, match="cut by extractor older/1"):
        read_agent_run(old, FAMILY, new_index())
    bare = write_run(tmp_path, [{**entries[0], "agent": {**entries[0]["agent"], "steps": []}}], "bare.jsonl")
    with pytest.raises(ValueError, match="does not record the first candidates"):
        read_agent_run(bare, FAMILY, new_index())


def test_a_component_of_another_sap_and_a_count_below_one_are_refused():
    other = dict(FAMILY, shells=[{"document_id": "TEST-TABLE-1", "authenticity": "authentic", "linked_sap_id": "OTHER"}])
    with pytest.raises(ValueError, match="does not match the selected SAP"):
        choose(other, [COMPONENT], new_index(), "first_passages", 8)
    with pytest.raises(ValueError, match="--passages must be positive"):
        choose(FAMILY, [COMPONENT], new_index(), "first_passages", 0)


# ---- The run file, the totals, and the command ----

def test_the_entries_are_a_valid_run_file_scored_like_the_baselines(tmp_path):
    import importlib.util
    from test_score_mappings import references

    answers = [answer("supported", [(4, "received at least one dose"), (9, "Least squares means and standard errors")]),
               answer("partially_supported", [(4, "includes all randomized participants")], ["Which section applies it?"]),
               answer("not_found_in_supplied_sap")]
    three = [entry(name, "table_row", "Change from baseline, LS mean (SE)")["component"] for name in ("ls-mean", "population", "dash-note")]
    results = run(FakeClient(*answers), "first_passages", 8, components=three)
    validator = Draft202012Validator({"$ref": "#/$defs/mapping", "$defs": SCHEMA["$defs"]})
    assert all(validator.is_valid(item["mapping"]) for item in results)
    assert len(load_run(write_run(tmp_path, results, "fixed-run.jsonl"))) == 3
    assert all(item["mapping"]["mapping_id"].startswith("fixed-") for item in results)
    # The mapping scorer gives the same report as for the whole-SAP baseline with the same answers.
    spec = importlib.util.spec_from_file_location("scorer", ROOT / "benchmark/score_development_mappings.py")
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    whole = list(run_baseline(FAMILY, three, PAGES, RULES, FakeClient(*answers), MODEL, "medium"))
    report = scorer.report("all", scorer.score(results, references(), {})["all"])
    assert report == scorer.report("all", scorer.score(whole, references(), {})["all"])
    assert (report["status_correct"], report["matched_links"], report["proposed_links"]) == (2, 3, 3)
    # An absence is recorded with what was read, which is the passages and no more.
    rationale = results[2]["mapping"]["assessment"]["rationale"]
    assert rationale == "Read the whole SAP. Searches run: read of 8 selected passages of the supplied SAP."
    assert whole[2]["mapping"]["assessment"]["rationale"].endswith("read of the whole supplied SAP text, pages 2 to 20.")
    totals = summarize_fixed(results, MODEL, "medium")
    words = sum(item["fixed_passages"]["words_sent"] for item in results)
    assert totals["fixed_passages"] == {"selection": ["first_passages"], "passages_asked": 24,
                                        "components_sent_fewer_than_asked": 0, "passages_sent": 24, "mean_passages_sent": 8.0,
                                        "words_sent": words, "mean_words_sent": round(words / 3, 1),
                                        "passages_not_whole_on_page": 0}
    short = summarize_fixed(run(FakeClient(answer("not_found_in_supplied_sap")), "first_passages", 40), MODEL, "medium")
    assert (short["fixed_passages"]["passages_asked"], short["fixed_passages"]["passages_sent"],
            short["fixed_passages"]["components_sent_fewer_than_asked"]) == (40, 11, 1)
    assert (totals["model_calls"], totals["citations"], totals["citation_accuracy"]) == (3, 3, 1.0)
    assert totals["token_usage"] == {"input_tokens": 30, "output_tokens": 6, "cache_read_input_tokens": 15}


def test_the_spending_limit_is_checked_before_each_call():
    # Each stand-in call costs $0.000081. The limit is reached after the first call, so the second is never made.
    spend = Budget(MODEL, max_usd=0.00005)
    client = FakeClient(answer("supported", [(9, METHOD_QUOTE)]), answer("supported", [(9, METHOD_QUOTE)]))
    done = run(client, "first_passages", 8, components=(COMPONENT, SECOND), on_usage=spend.add, stop=spend.exhausted,
               before_call=spend.check)
    assert len(done) == 1 and len(client.calls) == 1


def test_the_command_runs_each_selection_and_refuses_before_a_client_is_made(tmp_path, monkeypatch, capsys):
    run_path, _ = agent_run(tmp_path)
    clients = []

    def command(*options, components=(COMPONENT,)):
        (tmp_path / "components.jsonl").write_text("".join(json.dumps(item) + "\n" for item in components), encoding="utf-8")
        client = FakeClient(*[answer("supported", [(9, METHOD_QUOTE)]) for _ in components])
        monkeypatch.setattr(fixed_passages, "select_family", lambda manifest, family_id: FAMILY)
        monkeypatch.setattr(fixed_passages, "extract_pages", lambda sap, pdf, ocr=False: PAGES)
        monkeypatch.setattr(fixed_passages.anthropic, "Anthropic", lambda: clients.append(client) or client)
        monkeypatch.setattr(fixed_passages.sys, "argv", ["fixed_passages", "--family", "TEST", "--pdf", str(tmp_path / "sap.pdf"),
                                                         "--components", str(tmp_path / "components.jsonl"), *options])
        fixed_passages.main()
        return capsys.readouterr()

    # The first eight passages, with a log and a summary file.
    printed = command("--passages", "8", "--log", str(tmp_path / "log.jsonl"), "--summary", str(tmp_path / "summary.json"),
                      "--max-usd", "5")
    result = json.loads(printed.out)
    settings = result["run_settings"]
    assert (settings["system"], settings["selection"], settings["passages"], settings["agent_run"]) == (
        "llm_fixed_passages", "first_passages", 8, None)
    assert (settings["tools"], settings["retries"], settings["conflict_check"], settings["retrieval"]) == ("none", 0, False, "BM25")
    assert result["mapping"]["assessment"]["status"] == "supported" and result["fixed_passages"]["passages_sent"] == 8
    totals = json.loads((tmp_path / "summary.json").read_text())
    assert totals == json.loads(printed.err)
    assert (totals["components"], totals["model_calls"], totals["components_not_run"]) == (1, 1, 0)
    assert totals["fixed_passages"]["mean_passages_sent"] == 8.0 and totals["fixed_passages"]["words_sent"] > 0
    assert totals["estimated_usd"] == 0.0001 and totals["token_usage"]["input_tokens"] == 10
    assert json.loads((tmp_path / "log.jsonl").read_text())["system"][1]["text"].startswith(f"SAP {SAP_ID}, version")
    # The two selections that read an agent run record the file and its checksum.
    for flag, selection in (("--match-count", "match_count"), ("--replay", "replay")):
        printed = command(flag, str(run_path))
        result, totals = json.loads(printed.out), json.loads(printed.err)["fixed_passages"]
        # The summary gives the reading on both sides: this system's, and the agent's from the run file.
        assert (totals["passages_sent"], totals["agent_passages_shown"]) == (10, 10)
        assert (totals["words_sent"] == totals["agent_words_shown"]) == (selection == "replay")
        assert (result["run_settings"]["selection"], result["run_settings"]["agent_run"]) == (selection, str(run_path))
        assert len(result["run_settings"]["agent_run_sha256"]) == 64 and result["run_settings"]["passages"] is None
        assert (result["fixed_passages"]["selection"], result["fixed_passages"]["passages_sent"]) == (selection, 10)
    assert SAFETY in result["fixed_passages"]["passage_ids"] and len(clients) == 3
    # Exactly one selection is required.
    for options in ((), ("--passages", "8", "--replay", str(run_path)), ("--match-count", str(run_path), "--replay", str(run_path)),
                    ("--passages", "0")):
        with pytest.raises(SystemExit) as stopped:
            command(*options)
        assert stopped.value.code == 2
        capsys.readouterr()
    # A component the agent run does not hold stops the run before any client is made.
    with pytest.raises(SystemExit) as stopped:
        command("--replay", str(run_path), components=(COMPONENT, SECOND))
    assert stopped.value.code == 1 and len(clients) == 3
    assert "is not in the agent run file" in capsys.readouterr().err
