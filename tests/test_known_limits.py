"""Known defects of the frozen files, pinned as they behave today, and the checks added beside them.

An outside review of December 16, 2026 found these. The files that hold them were frozen on December 1,
2026 and are not changed (benchmark/exposure.py). Each test shows the present behavior on fictional
data, so a successor that fixes one sees the test fail and updates docs/known-defects.md with it. Where
a new module beside the frozen file catches the case, the same test shows that it does.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmark import retrieval_experiments
from traceability import hybrid, quotes, retrieval, rubric
from traceability.agent import TOOLS, SapIndex, run_agent
from traceability.assessment import INSTRUCTIONS, assess_components
from traceability.llm_baseline import run_baseline, summarize
from traceability.preflight import check_components
from traceability.quote_checks import link_flags, strict_find, symbols_only, windows_with
from traceability.sap_text import Sap
from traceability.trace_checks import candidates_shown, turn_flags

import test_agent as agent_tests
import test_llm_baseline as baseline_tests
from conftest import METHOD, SAP_ID, SAP_VERSION, entry
from test_agent import EXTRA, METHOD_QUOTE, RULES, SCHEMA, submit, use

SAP = {"document_id": "SAPX", "version": "1"}
ABSENT = "not_found_in_supplied_sap"


def one_page(text):
    return [(1, 1, text, "pdf_text")]


def passages(*texts):
    return list(retrieval.segment_pages("S", [(number, number, text, "pdf_text") for number, text in enumerate(texts, 1)]))


def numbered(count, tag, per_line=10):
    """`count` distinct fictional words, ten to a line."""
    words = [f"{tag}{number}" for number in range(count)]
    return "\n".join(" ".join(words[at:at + per_line]) for at in range(0, count, per_line))


def steps(result):
    return [step["type"] for step in result["agent"]["steps"]]


# ---- Quotations and the status rule ----

def test_a_quotation_can_start_inside_a_signed_decimal_or_compared_number():
    """Known defect of frozen quotes.py: a sign, a leading decimal point, or a comparison is not part of the number."""
    for text in ("-5 mg daily", ".5 mg daily", "<5 mg daily", "\u22655 mg daily", "+5 mg daily", "change of \u22125 mg daily"):
        assert quotes.find_whole("5 mg daily", text) >= 0
        assert strict_find("5 mg daily", text) == -1  # the added check refuses it
    assert quotes.find_whole("0.05", "p<0.05") == 2 and strict_find("0.05", "p<0.05") == -1
    # What the frozen rule already refuses, and what both accept.
    for text in ("0.5 mg daily", "10.5 mg daily", "1-5 mg daily"):
        assert quotes.find_whole("5 mg daily", text) == -1 and strict_find("5 mg daily", text) == -1
    assert strict_find("5 mg daily", "Take 5 mg daily.") == quotes.find_whole("5 mg daily", "Take 5 mg daily.") == 5
    # A later clean occurrence on the same page counts.
    assert strict_find("5 mg", "a change of -5 mg, then 5 mg daily") == 24
    sap = Sap(SAP, one_page("The dose is reduced by -5 mg daily in the fictional zorblax arm."))
    assert sap.check(1, "5 mg daily")[0] == "verified" and link_flags(sap, 1, "5 mg daily") == ["cut_from_a_number"]
    assert link_flags(sap, 1, "reduced by -5 mg daily") == []


def test_a_quotation_of_punctuation_alone_is_long_enough_to_count():
    """Known defect of frozen quotes.py: five characters with no letter or digit pass the length rule."""
    for quote in ("-----", ".....", "*****", "- -"):
        assert not quotes.too_short(quote) and symbols_only(quote)
    sap = Sap(SAP, one_page("Zorblax score by visit\n\n----- fictional rule line\n\nMean (SD) of the score is shown."))
    assert sap.check(1, "-----")[0] == "verified" and link_flags(sap, 1, "-----") == ["symbols_only"]
    # A slot label of a shell holds letters or digits and is not flagged.
    assert not symbols_only("n (%)") and not symbols_only("(N=XX)")


def test_a_quotation_found_in_two_windows_is_placed_in_the_first():
    """Known defect of frozen sap_text.py: Sap.check reports the first window that holds the quotation."""
    filler = lambda tag: "\n".join(f"Filler sentence {tag} number {n} about fictional quibble methods." for n in range(12))  # noqa: E731
    page = (filler("A") + "\n\n9.1 Primary Endpoint\nThe change in zorblax score is analysed on the Full Analysis Set with a mixed model."
            "\n\n9.2 Safety Analyses\nGlimmer events are summarised on the Full Analysis Set by treatment group.\n\n" + filler("B"))
    sap = Sap(SAP, [(1, 1, page, "pdf_text"), (2, 2, filler("C"), "pdf_text")])
    outcome, first = sap.check(1, "Full Analysis Set")
    assert outcome == "verified" and first["section"] == "9.1 Primary Endpoint"
    # A longer quotation of the safety sentence lands under the other heading.
    other = sap.check(1, "on the Full Analysis Set by treatment group")[1]
    assert other["section"] == "9.2 Safety Analyses" and other["passage_id"] != first["passage_id"]
    assert windows_with(sap, 1, "Full Analysis Set") == [first["passage_id"], other["passage_id"]]
    assert link_flags(sap, 1, "Full Analysis Set") == ["several_windows"]
    assert link_flags(sap, 1, "on the Full Analysis Set by treatment group") == []


def test_a_span_cut_for_a_quotation_that_crosses_windows_is_a_little_longer_than_a_window():
    """Known defect of frozen sap_text.py: the span is said to be window-sized and holds up to two words more."""
    page = "\n\n".join(numbered(count, tag) for count, tag in ((60, "a"), (60, "b"), (200, "c"), (60, "d")))
    sap = Sap(SAP, [(1, 1, page, "pdf_text"), (2, 2, numbered(120, "e"), "pdf_text")])
    assert max(len(window.text.split()) for window in sap.windows[1]) <= 90
    words, sizes = sap.text[1].split(), {}
    for length in (2, 10, 120):
        for start in range(len(words) - length):
            found = sap.check(1, " ".join(words[start:start + length]))[1]
            if ":span:" in found["passage_id"]:
                sizes.setdefault(length, set()).add(len(found["text"].split()))
    assert sizes[2] <= {91, 92} and sizes[10] <= {91, 92} and 92 in sizes[2] | sizes[10]
    assert sizes[120] <= {121, 122}  # a quotation longer than a window needs a longer span


def test_the_assessor_command_is_asked_for_fields_its_reply_is_refused_for(tmp_path):
    """Known defect of frozen assessment.py: the instruction names the two findings, the check wants a status,
    and the request holds no output_type."""
    seen = tmp_path / "request.json"
    stand_in = ("import json, sys\nrequest = json.load(sys.stdin)\njson.dump(request, open(sys.argv[1], 'w'))\n"
                "json.dump(json.loads(sys.argv[2]), sys.stdout)\n")
    component = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")
    results = {component["component"]["component_id"]: component["retrieval"]}
    as_instructed = {"claim": "Shows the LS mean.", "claim_finding": "not_established", "applies_to": "not applicable",
                     "applies_to_finding": "not_applicable", "rationale": "No passage prescribes it.", "evidence": [],
                     "open_questions": [], "convention_ids": []}

    def assess(reply):
        return assess_components([component["component"]], results, RULES, [sys.executable, "-c", stand_in, str(seen), json.dumps(reply)],
                                 30, SCHEMA)

    returned = INSTRUCTIONS.split("Return a single JSON object")[1]
    assert "claim_finding" in returned and "status" not in returned
    with pytest.raises(ValueError, match="Expected an assessment with a status and rationale"):
        assess(as_instructed)
    # What a command has to do first, as traceability.claude_assessor does: derive the status from the findings.
    decision, _ = rubric.split_checks(as_instructed)
    assert assess(decision)[component["component"]["component_id"]]["status"] == ABSENT
    # The shared rule text opens with the output type, and the request does not carry it.
    request = json.loads(seen.read_text(encoding="utf-8"))
    assert rubric.RUBRIC.startswith("The record gives the output_type of the shell")
    assert "output_type" not in request and sorted(request["component"]) == ["context", "kind", "label"]


def test_the_rule_text_names_conventions_that_no_system_is_sent():
    """Known defect of frozen rubric.py: listing identifier columns and figure styling are called display
    conventions while both conventions are proposed and withheld."""
    rules = [{"convention_id": "fictional-dash", "status": "approved", "applies_to": "constructed_shells"},
             {"convention_id": "fictional-identifier-columns", "status": "proposed", "applies_to": "all_shells"},
             {"convention_id": "fictional-figure-styling", "status": "proposed", "applies_to": "all_shells"}]
    assert rubric.conventions_for(rules, False) == []
    assert [rule["convention_id"] for rule in rubric.conventions_for(rules, True)] == ["fictional-dash"]
    assert "rests on a display convention and takes no SAP passage" in " ".join(rubric.RUBRIC.split())


def test_the_applies_to_finding_has_no_value_for_an_item_that_could_not_be_settled():
    """Known limit of frozen rubric.py: only the claim can be undetermined. The doubt goes to needs review by two other routes."""
    assert "undetermined" in rubric.CLAIM_FINDINGS and "undetermined" not in rubric.APPLIES_TO_FINDINGS
    assert rubric.derive_status("undetermined", "not_applicable") == rubric.derive_status("established", "conflicting") == "needs_review"
    assert rubric.derive_status("established", "not_established") == "partially_supported"


# ---- Extraction, segmentation, and retrieval ----

def test_a_numbered_content_line_at_the_page_edge_is_removed_as_a_running_header():
    """Known defect of frozen retrieval.py: numbers are masked before repetition is counted, so "Dose 1 mg" and
    "Dose 2 mg" at the top of enough pages are one header."""
    def pages(with_dose):
        return ["\n".join([*([f"Dose {number} mg"] if number <= with_dose else []),
                           *(f"Sentence alpha{number} beta{line} gamma delta." for line in range(30))]) for number in range(1, 11)]

    kept = lambda texts: sum("Dose" in passage.text for passage in passages(*texts))  # noqa: E731
    assert kept(pages(4)) == 0   # at the top of four pages in ten: all four are removed
    assert kept(pages(3)) == 3   # at the top of three: kept
    assert passages(*[f"Dose {number} mg" for number in range(1, 5)]) == []  # a short document can lose every line


def test_a_number_alone_on_its_line_is_dropped_and_the_words_either_side_are_joined():
    """Known defect of frozen retrieval.py: a line of digits is taken for a page number anywhere on the page, and a
    passage quotation can then run across the gap."""
    page = "Dose\n10\nmg daily for the whole fictional treatment period"
    passage = passages(page)[0]
    assert passage.text == "Dose mg daily for the whole fictional treatment period"
    assert [item.text for item in passages("Sample size per arm\n120\nTotal 240 fictional patients")] == [
        "Sample size per arm Total 240 fictional patients"]
    assert "12.5 10 20 30 10% (10)" in passages("Kept values\n12.5\n10 20 30\n10%\n(10)")[0].text  # only a bare integer is lost
    # The page text every full-context system reads keeps the number.
    sap = Sap(SAP, one_page(page))
    assert sap.text[1].startswith("Dose 10 mg daily") and sap.check(1, "Dose 10 mg daily")[0] == "verified"
    # The retrieved-passage check accepts words the page never has in a row. The page check and the added check do not.
    assert quotes.find_whole("Dose mg daily", passage.text) == 0
    assert sap.check(1, "Dose mg daily")[0] == "not_found" and link_flags(sap, 1, "Dose mg daily") == ["not_continuous_on_page"]


def test_a_sentence_that_starts_with_a_number_and_a_capital_is_read_as_a_heading():
    """Known defect of frozen retrieval.py: such a sentence becomes the section of the next passage and leaves the body text."""
    page = "10 Patients discontinued before Week 12.\nThe fictional reasons are listed by treatment group."
    passage = passages(page)[0]
    assert passage.section == "10 Patients discontinued before Week 12." and "discontinued" not in passage.text
    assert passages("10 Patients discontinued before Week 12.") == []  # with nothing after it there is no passage
    # It stays searchable through the section. It can be quoted from the page and not from the passage.
    index = SapIndex(SAP, one_page(page))
    assert [found["section"] for found in index.search("discontinued")] == [passage.section]
    assert quotes.find_whole("Patients discontinued", passage.text) == -1
    assert Sap(SAP, one_page(page)).check(1, "Patients discontinued")[0] == "verified"


def test_a_text_page_with_few_words_of_its_own_is_replaced_by_recognized_text(monkeypatch, tmp_path):
    """Known defect of frozen retrieval.py: with --ocr a genuine short text page is recognized again, with no comparison."""
    pdf = tmp_path / "sap.pdf"
    pdf.write_bytes(b"fictional")
    long_page = " ".join(f"word{number}" for number in range(40))
    layers = {1: long_page, 2: "Zorblax doses: 0.025 mg, 10 mg, 20 mg.", 3: long_page}

    def fake(command, **kwargs):
        if command[0] == "tesseract":
            return b"Zorblax doses: 0.025 mq, 1O mg, 20 mg."
        return b"raster" if "-sDEVICE=pnggray" in command else layers[int(next(
            item for item in command if item.startswith("-dFirstPage=")).split("=")[1])]

    monkeypatch.setattr(retrieval.subprocess, "check_output", fake)
    pages = list(retrieval._extract(pdf, 1, 3, True))
    assert [method for _, _, _, method in pages] == ["pdf_text", "ocr", "pdf_text"]
    assert pages[1][2] == "Zorblax doses: 0.025 mq, 1O mg, 20 mg."  # the text layer is not kept and not compared
    assert next(retrieval.segment_pages("S", pages[1:2])).passage_id == "S:p2:ocr:1"


def test_only_keyword_retrieval_compares_the_shell_version():
    """Known defect of frozen hybrid.py, agent.py and llm_baseline.py: a component cut from another shell version is accepted."""
    family = {"family_id": "TEST", "sap": {"document_id": SAP_ID, "version": SAP_VERSION, "pdf_pages": [1, 1], "source_pdf_sha256": "x"},
              "shells": [{"document_id": "TEST-TABLE-1", "version": "2.0", "authenticity": "authentic", "linked_sap_id": SAP_ID,
                          "type": "table"}]}
    stale = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]
    assert stale["shell_version"] == "1.0"
    with pytest.raises(ValueError, match="does not match the selected SAP and shell version"):
        list(retrieval.retrieve_components(family, None, [stale], 3))
    assert len(list(hybrid.retrieve_hybrid(family, [stale], agent_tests.PAGES, lambda texts: [[1.0, float(len(text))] for text in texts], 3))) == 1
    agent = list(run_agent(family, [stale], agent_tests.PAGES, RULES, agent_tests.FakeClient([submit("supported", [(METHOD[0], METHOD_QUOTE)])]),
                           "claude-opus-5-5", "medium", SCHEMA))
    baseline = list(run_baseline(family, [stale], baseline_tests.PAGES, RULES,
                                 baseline_tests.FakeClient(baseline_tests.answer("supported", [(9, METHOD_QUOTE)])), "claude-opus-5-5", "medium"))
    assert agent[0]["mapping"]["assessment"]["status"] == baseline[0]["mapping"]["assessment"]["status"] == "supported"
    # The check for systems added later refuses it, along with the other mismatches keyword retrieval refuses.
    with pytest.raises(ValueError, match="TEST-TABLE-1:ls-mean does not match the selected SAP and shell version"):
        check_components(family, [stale])
    current = {**stale, "shell_version": "2.0"}
    assert check_components(family, [current]) is None
    for wrong in ({**current, "family_id": "OTHER"}, {**current, "shell_id": "TEST-TABLE-9"}):
        with pytest.raises(ValueError, match="does not match"):
            check_components(family, [wrong])
    with pytest.raises(ValueError, match="does not match"):
        check_components({**family, "shells": [{**family["shells"][0], "linked_sap_id": "OTHER"}]}, [current])
    with pytest.raises(ValueError, match="Duplicate component ID TEST-TABLE-1:ls-mean"):
        check_components(family, [current, current])


def test_vectors_of_zero_length_are_ranked_by_passage_id():
    """Known defect of frozen hybrid.py: an embedder that returns only zeros is accepted and every passage ties."""
    component = entry("population", "population_label", "Full Analysis Set")["component"]
    cut = passages("The Full Analysis Set includes all randomized fictional participants.\n\nThe safety set is everyone dosed.\n\n"
                   "Visit windows are listed in the fictional appendix.")
    found = hybrid.HybridIndex(cut, lambda texts: [[0.0, 0.0] for _ in texts]).search(component, 3)
    assert sorted(item["dense_rank"] for item in found) == [1, 2, 3]
    assert all(item["dense_rank"] == int(item["passage_id"].rsplit(":", 1)[1]) for item in found)
    assert all(item["score"] > 0 for item in found)  # a passage the keyword search did not return still gets a score


def test_a_chunk_that_does_not_fit_the_900_words_ends_the_view():
    """Known limit of benchmark/retrieval_experiments.py: the crossing chunk is cut only when 20 words of room remain,
    and no later chunk is tried. The write-up says only that the last chunk is cut to fit."""
    def found(sizes, anchor_in):
        chunks = [SimpleNamespace(page=1, text=" ".join(f"c{number}w{word}" for word in range(size))) for number, size in enumerate(sizes)]
        anchor = {"passage_id": "A", "page": 1, "quote": chunks[anchor_in].text.split()[0]}
        family = SimpleNamespace(components=[{"component_id": "C"}], chunks=lambda name: chunks, ranking=lambda config: [list(range(len(chunks)))],
                                 references={"C": {"assessment": {"evidence": [anchor]}, "evidence_groups": [{"alternatives": [["A"]]}]}})
        return retrieval_experiments.Family.score(family, {"chunker": "n"})["found_in_900_words"]

    assert found([880, 30, 5], 1) == 1   # 20 words of room: the 30-word chunk is cut to fit
    assert found([885, 30, 5], 1) == 0   # 15 words of room: it is left out
    assert found([885, 30, 5], 2) == 0   # and the 5-word chunk after it, which would fit, is not used


# ---- The agent's loop and the two baselines ----

def test_not_found_sent_twice_with_no_lookup_is_accepted_from_retrieved_passages():
    """Known defect of frozen agent.py: the request for a search before an absence is made once."""
    result = agent_tests.run(agent_tests.FakeClient([submit(ABSENT)], [submit(ABSENT)]))
    assert result["mapping"]["assessment"]["status"] == ABSENT and not result["agent"]["handed_off"]
    assert result["agent"]["lookups"] == [] and steps(result) == ["started", "model_call", "search_requested", "model_call", "answer_accepted"]
    assert turn_flags(result) == ["absence_without_a_lookup"]
    # An absence recorded after a lookup, and any answer with the whole SAP in view, are not flagged.
    searched = agent_tests.run(agent_tests.FakeClient([use("search_sap", query="em dash")], [submit(ABSENT)]))
    assert turn_flags(searched) == []
    full = agent_tests.run(agent_tests.FakeClient([submit(ABSENT)]), context="full")
    assert full["mapping"]["assessment"]["status"] == ABSENT and turn_flags(full) == []


def test_the_rationale_gives_the_candidate_limit_and_not_the_number_shown():
    """Known defect of frozen agent.py: "first keyword retrieval (8 passages)" is written whatever the search returned."""
    page = [(20, 21, f"{EXTRA[2]}\n\n{EXTRA[3]}\n", "pdf_text")]
    result = agent_tests.run(agent_tests.FakeClient([use("search_sap", query="zzz")], [submit(ABSENT)]), pages=page)
    assert "first keyword retrieval for the component (8 passages)" in result["mapping"]["assessment"]["rationale"]
    assert candidates_shown(result) == 0


def test_an_answer_sent_with_a_lookup_is_accepted_before_the_model_sees_what_the_lookup_returned():
    """Known defect of frozen agent.py: the tool calls of one turn run in order and the answer is checked at once."""
    client = agent_tests.FakeClient([use("search_sap", query="display decimal places percentages"), submit(ABSENT)])
    result = agent_tests.run(client, top_k=1)
    assert len(client.calls) == 1 and result["mapping"]["assessment"]["status"] == ABSENT
    assert result["agent"]["lookups"][0]["returned"] == [EXTRA[0]] and steps(result) == ["started", "model_call", "lookup", "answer_accepted"]
    assert turn_flags(result) == ["answer_in_the_turn_of_a_lookup"]
    # The same turn can cite a passage that only its own lookup returned.
    client = agent_tests.FakeClient([use("search_sap", query="display decimal places percentages"),
                                     submit("supported", [(EXTRA[0], "one decimal place")])])
    result = agent_tests.run(client, top_k=1)
    assert result["mapping"]["assessment"]["status"] == "supported" and turn_flags(result) == ["answer_in_the_turn_of_a_lookup"]
    # A lookup in one turn and the answer in the next is the ordinary case.
    ordinary = agent_tests.run(agent_tests.FakeClient([use("search_sap", query="display decimal places percentages")],
                                                      [submit("supported", [(EXTRA[0], "one decimal place")])]), top_k=1)
    assert turn_flags(ordinary) == []


def test_two_submissions_in_one_turn_pass_a_limit_of_one():
    """Known defect of frozen agent.py: the submission limit counts rejected answers and is tested between turns."""
    wrong = submit("supported", [(METHOD[0], "Change from baseline at Week 24 will be summarized")])
    right = submit("supported", [(METHOD[0], METHOD_QUOTE)])
    right.id = "second"
    result = agent_tests.run(agent_tests.FakeClient([wrong, right]), max_submissions=1)
    assert result["mapping"]["assessment"]["status"] == "supported" and not result["agent"]["handed_off"]
    assert steps(result) == ["started", "model_call", "answer_rejected", "answer_accepted"] and result["agent"]["model_calls"] == 1
    assert turn_flags(result) == ["several_answers_in_one_turn"]
    one_each_turn = agent_tests.run(agent_tests.FakeClient([wrong], [right]))
    assert steps(one_each_turn)[-3:] == ["answer_rejected", "model_call", "answer_accepted"] and turn_flags(one_each_turn) == []


def test_read_section_returns_the_first_twelve_passages_and_does_not_say_more_exist():
    """Known defect of frozen agent.py: a long section is cut at twelve passages with no count and no flag."""
    body = "\n\n".join(f"Paragraph {number} states fictional rule {number} for the analysis of widgets in group {number}. " * 12
                       for number in range(1, 40))
    index = SapIndex(SAP, [(5, 6, "5.1 Long section\n\n" + body + "\n", "pdf_text")])
    under_heading = [passage for passage in index.passages if passage["section"] == "5.1 Long section"]
    returned = index.lookup("read_section", {"heading": "5.1"})
    assert len(under_heading) > 12 and returned == under_heading[:12]
    assert len(index.search("fictional rule widgets analysis")) == 6  # a search has the same kind of limit, at six
    described = next(tool["description"] for tool in TOOLS if tool["name"] == "read_section")
    assert "12" not in described and "first" not in described


def test_a_conflict_check_with_no_usable_answer_leaves_no_sign_in_the_assessment():
    """Known defect of frozen conflicts.py and its callers: the status stands and only the run trace says the check failed."""
    result, _ = baseline_tests.two_pass(baseline_tests.answer("supported", [baseline_tests.SUPPORT]), ["not", "an", "object"])
    assessment = result["mapping"]["assessment"]
    assert assessment["status"] == "supported" and assessment["open_questions"] == []
    assert result["baseline"]["conflict_check"]["usable_answer"] is False
    assert summarize([result], "claude-opus-5-5", "medium")["conflict_checks"]["without_a_usable_answer"] == 1


def test_a_baseline_summary_counts_first_call_quotations_and_repeats():
    """Known defect of frozen llm_baseline.py: "citations" in a run summary is not the number of links in the run file."""
    twice = baseline_tests.run(baseline_tests.FakeClient(baseline_tests.answer("supported", [(9, METHOD_QUOTE), (9, METHOD_QUOTE)])))[0]
    assert summarize([twice], "claude-opus-5-5", "medium")["citations"] == 2 and len(twice["mapping"]["assessment"]["evidence"]) == 1
    # The quotation a conflict check adds is a link of the run file and is not in the summary's count.
    checked, _ = baseline_tests.two_pass(baseline_tests.answer("supported", [baseline_tests.SUPPORT]),
                                         {"slots": [baseline_tests.difference()], "question": "LS means or medians?"})
    assert summarize([checked], "claude-opus-5-5", "medium")["citations"] == 1 and len(checked["mapping"]["assessment"]["evidence"]) == 2


def test_a_baseline_answer_refused_by_the_record_rules_is_not_marked_handed_off():
    """Known defect of frozen llm_baseline.py: needs review after a refused answer carries no handed_off field,
    so a comparison that reads the agent's field counts none."""
    result = baseline_tests.run(baseline_tests.FakeClient(baseline_tests.answer("supported")))[0]
    assert result["mapping"]["assessment"]["status"] == "needs_review" and result["baseline"]["rule_failures"]
    assert "agent" not in result and "handed_off" not in result["baseline"]
