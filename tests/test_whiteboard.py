"""The shared whiteboard: a note is checked SAP text and nothing else, and what an agent is shown does not depend on timing."""

import json
import threading
import time
from types import SimpleNamespace

from traceability.llm_baseline import INSTRUCTIONS as BASE
from traceability.sap_text import Sap
from traceability.whiteboard import ANSWER_FORMAT, INSTRUCTIONS, NOTE, NOTES_PER_ANSWER, ROLES, SURVEY_FORMAT, Board, run_whiteboard, survey

from conftest import METHOD, OTHER_VISIT, POPULATION, SAP_ID, SAP_VERSION, entry, findings
from test_agent import FAMILY, METHOD_QUOTE, PAGES, POPULATION_QUOTE, RULES

SAP = Sap({"document_id": SAP_ID, "version": SAP_VERSION}, PAGES)
COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]
WEEK_24 = "Change from baseline at Week 24 will be summarized with means and standard deviations."
POPULATION_NOTE = {"page": POPULATION[1], "quote": POPULATION_QUOTE}
METHOD_NOTE = {"page": METHOD[1], "quote": METHOD_QUOTE}
WEEK_24_NOTE = {"page": OTHER_VISIT[1], "quote": WEEK_24}


def test_a_note_is_a_quotation_on_its_page_and_holds_nothing_an_agent_wrote():
    assert set(NOTE["properties"]) == {"page", "quote"} and NOTE["additionalProperties"] is False
    board = Board(SAP)
    kept = board.post([{**POPULATION_NOTE, "statement": "The FAS is everyone.", "topic": "FAS"}, {"page": METHOD[1], "quote": POPULATION_QUOTE},
                       {"page": METHOD[1], "quote": "ANCOVA"}, {"page": METHOD[1], "quote": "Medians will be presented for every endpoint in the study."},
                       {"topic": "broken"}, POPULATION_NOTE], "survey:populations")
    # One note passes. What stays of it is the page, the quotation, the SAP's own section heading, and who posted it.
    assert len(kept) == 1 and set(kept[0]) == {"id", "by", "page", "quote", "section"}
    assert (kept[0]["id"], kept[0]["by"], kept[0]["quote"], kept[0]["section"]) == (1, "survey:populations", POPULATION_QUOTE, POPULATION[2])
    assert "everyone" not in json.dumps(board.record())  # the agent's own sentence about the passage is not kept anywhere
    assert board.record()["rejected"] == {"quotation not on its page": 2, "quotation too short": 1, "not a note": 1, "already on the board": 1}
    # An agent can offer only so many notes at a time.
    assert len(board.post([METHOD_NOTE, WEEK_24_NOTE], "T:label", limit=1)) == 1
    # A stored board is checked again when it is loaded, against the SAP it is loaded for. An older board's extra fields are dropped.
    older = [{**item, "topic": "t", "statement": "what an agent said"} for item in board.record()["notes"]]
    again = Board(SAP, older)
    assert again.notes == board.notes


def test_a_component_is_shown_the_notes_most_like_it():
    board = Board(SAP)
    board.post([POPULATION_NOTE, METHOD_NOTE, WEEK_24_NOTE], "survey:methods")
    assert [item["quote"] for item in board.relevant(COMPONENT, "table", count=1)] == [WEEK_24]  # it shares two of the label's words
    assert [item["id"] for item in board.relevant(COMPONENT, "table", count=2)] == [2, 3]          # shown in board order
    assert [item["id"] for item in board.relevant(COMPONENT, "table", count=5)] == [1, 2, 3]       # no more than there are


class Client:
    """Stands in for anthropic.Anthropic. Answers are given in the order of the calls."""

    def __init__(self, *bodies):
        self.bodies, self.calls = list(bodies), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.calls.append(request)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(self.bodies.pop(0)))], stop_reason="end_turn",
                               model=request["model"], usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 10}))


def test_the_survey_asks_each_role_once_and_shares_the_cached_sap():
    board = Board(SAP)
    client = Client({"notes": [POPULATION_NOTE]}, {"notes": []}, {"notes": [METHOD_NOTE, {**METHOD_NOTE, "page": 99}]}, {"other": 1})
    posted = survey(board, SAP.document(), client, "claude-opus-5-5", "medium")
    assert list(posted) == list(ROLES) and len(client.calls) == 4
    assert {call["system"][1]["text"] for call in client.calls} == {SAP.document()} and len({call["system"][0]["text"] for call in client.calls}) == 1
    assert all(call["output_config"] == {"effort": "medium", "format": SURVEY_FORMAT} for call in client.calls)
    assert [call["messages"][0]["content"].startswith("Your area: ") for call in client.calls] == [True] * 4
    assert posted["methods"] == {"offered": 2, "kept": 1, "usage": {"input_tokens": 100, "output_tokens": 10}}
    assert posted["output_rules"]["offered"] == 0 and [item["by"] for item in board.notes] == ["survey:populations", "survey:methods"]


def answer(notes=()):
    return {**findings("supported"), "rationale": "The SAP prescribes LS means and standard errors.",
            "evidence": [{"page": METHOD[1], "quote": METHOD_QUOTE}], "open_questions": [], "convention_ids": [], "board_notes": list(notes)}


CHECK = {"slots": [], "question": ""}


def test_what_a_component_posts_is_seen_from_the_next_round_on_and_only_as_checked_text():
    posts = [METHOD_NOTE, {"page": METHOD[1], "quote": "Medians will be presented for every endpoint in the study."}]
    second = {**COMPONENT, "component_id": "TEST:second"}

    # One component a round: the second component's round starts after the first one's note went on the board.
    board = Board(SAP)
    board.post([POPULATION_NOTE], "survey:populations")
    client = Client(answer(posts), CHECK, answer(), CHECK)
    first, later = list(run_whiteboard(FAMILY, [COMPONENT, second], None, RULES, client, "claude-opus-5-5", "medium", board=board, round_size=1))
    request = client.calls[0]
    assert request["system"][0]["text"] == INSTRUCTIONS and INSTRUCTIONS.startswith(BASE) and str(NOTES_PER_ANSWER) in INSTRUCTIONS
    assert request["output_config"] == {"effort": "medium", "format": ANSWER_FORMAT} and "board_notes" in ANSWER_FORMAT["schema"]["required"]
    shown = json.loads(request["messages"][0]["content"])["whiteboard"]
    # An agent is shown the page, the SAP's section heading, and the quotation. No field holds another agent's words.
    assert shown == [{"page": POPULATION[1], "section": POPULATION[2], "quote": POPULATION_QUOTE}]
    assert first["whiteboard"] == {"round": 1, "notes_on_the_board": 1, "shown": [1], "offered": 2, "posted": [2],
                                   "status_before_conflict_check": "supported"}
    assert [item["quote"] for item in json.loads(client.calls[2]["messages"][0]["content"])["whiteboard"]] == [POPULATION_QUOTE, METHOD_QUOTE]
    assert (later["whiteboard"]["round"], later["whiteboard"]["notes_on_the_board"], later["whiteboard"]["shown"]) == (2, 2, [1, 2])
    assert board.notes[1]["by"] == COMPONENT["component_id"]
    # The record is the two-pass baseline's, and the notes are not left in the assessment.
    assert first["mapping"]["assessment"]["status"] == "supported" and first["baseline"]["model_calls"] == 2
    assert "board_notes" not in json.dumps(first["mapping"])

    # Both components in one round: both read the board as it stood before the round, and the note goes on afterwards.
    board = Board(SAP)
    board.post([POPULATION_NOTE], "survey:populations")
    client = Client(answer(posts), CHECK, answer(), CHECK)
    first, later = list(run_whiteboard(FAMILY, [COMPONENT, second], None, RULES, client, "claude-opus-5-5", "medium", board=board, round_size=2))
    assert first["whiteboard"]["shown"] == later["whiteboard"]["shown"] == [1] and later["whiteboard"]["round"] == 1
    assert first["whiteboard"]["posted"] == [2] and len(board.notes) == 2

    # With posting off the board is read and not added to.
    quiet = Board(SAP)
    list(run_whiteboard(FAMILY, [COMPONENT], None, RULES, Client(answer(posts), CHECK), "claude-opus-5-5", "medium", board=quiet, posting=False))
    assert quiet.notes == []


class SlowFirst:
    """A client whose answer to the first component of a round arrives last, as it can with several workers."""

    def __init__(self):
        self.lock, self.beta = threading.Lock(), SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        body = CHECK
        if "whiteboard" in request["messages"][0]["content"]:
            label = json.loads(request["messages"][0]["content"])["component"]["label"]
            if label == "first":
                time.sleep(0.05)
            body = answer({"first": [METHOD_NOTE], "second": [WEEK_24_NOTE]}.get(label, []))
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(body))], stop_reason="end_turn",
                               model=request["model"], usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 10}))


def test_the_board_comes_out_the_same_whichever_call_ends_first():
    components = [{**COMPONENT, "component_id": f"TEST:{name}", "label": name} for name in ("warm-up", "first", "second", "third", "fourth")]

    def run(workers):
        board = Board(SAP)
        board.post([POPULATION_NOTE], "survey:populations")
        entries = list(run_whiteboard(FAMILY, components, None, RULES, SlowFirst(), "claude-opus-5-5", "medium", workers=workers, board=board,
                                      round_size=5))
        return [(item["component"]["label"], item["whiteboard"]["shown"], item["whiteboard"]["posted"]) for item in entries], board.notes

    alone, together = run(1), run(4)
    assert alone == together
    # The notes went on in input order, though the answer that carried the first of them came back after the second.
    assert [note["by"] for note in together[1]] == ["survey:populations", "TEST:first", "TEST:second"]
