"""The shared whiteboard: only a note whose quotation is on its page stays, and what one agent posts the next can read."""

import json
from types import SimpleNamespace

from traceability.llm_baseline import INSTRUCTIONS as BASE
from traceability.sap_text import Sap
from traceability.whiteboard import ANSWER_FORMAT, INSTRUCTIONS, NOTES_PER_ANSWER, ROLES, SURVEY_FORMAT, Board, run_whiteboard, survey

from conftest import METHOD, OTHER_VISIT, POPULATION, SAP_ID, SAP_VERSION, entry, findings
from test_agent import FAMILY, METHOD_QUOTE, PAGES, POPULATION_QUOTE, RULES

SAP = Sap({"document_id": SAP_ID, "version": SAP_VERSION}, PAGES)
COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]
WEEK_24 = "Change from baseline at Week 24 will be summarized with means and standard deviations."


def note(topic, statement, page, quote):
    return {"topic": topic, "statement": statement, "page": page, "quote": quote}


POPULATION_NOTE = note("Full Analysis Set", "The FAS is every randomized participant who took a dose.", POPULATION[1], POPULATION_QUOTE)
METHOD_NOTE = note("LS means", "LS means and standard errors are presented by treatment group in the FAS.", METHOD[1], METHOD_QUOTE)


def test_a_note_stays_only_when_its_quotation_is_on_its_page_and_each_passage_once():
    board = Board(SAP)
    kept = board.post([POPULATION_NOTE, note("Wrong page", "x", METHOD[1], POPULATION_QUOTE), note("Short", "x", METHOD[1], "ANCOVA"),
                       note("Invented", "x", METHOD[1], "Medians will be presented for every endpoint in the study."), {"topic": "broken"},
                       {**POPULATION_NOTE, "topic": "The same passage again"}], "survey:populations")
    assert [item["topic"] for item in kept] == ["Full Analysis Set"] and kept[0]["id"] == 1 and kept[0]["by"] == "survey:populations"
    assert board.record()["rejected"] == {"quotation not on its page": 2, "quotation too short": 1, "not a note": 1, "already on the board": 1}
    # An agent can offer only so many notes at a time.
    assert len(board.post([METHOD_NOTE, note("Week 24", "Week 24 is summarized with means and SDs.", OTHER_VISIT[1], WEEK_24)], "T:label", limit=1)) == 1
    # A stored board is checked again when it is loaded, against the SAP it is loaded for.
    again = Board(SAP, board.record()["notes"])
    assert [(item["id"], item["by"], item["quote"]) for item in again.notes] == [(item["id"], item["by"], item["quote"]) for item in board.notes]


def test_a_component_is_shown_the_notes_most_like_it():
    board = Board(SAP)
    board.post([POPULATION_NOTE, METHOD_NOTE, note("Week 24", "Week 24 is summarized with means and SDs.", OTHER_VISIT[1], WEEK_24)], "survey:methods")
    assert [item["topic"] for item in board.relevant(COMPONENT, "table", count=1)] == ["Week 24"]  # it shares two of the label's words
    assert [item["topic"] for item in board.relevant(COMPONENT, "table", count=2)] == ["LS means", "Week 24"]  # shown in board order
    assert [item["id"] for item in board.relevant(COMPONENT, "table", count=5)] == [1, 2, 3]       # no more than there are, in board order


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


def test_a_component_reads_the_board_and_what_it_posts_the_next_component_sees():
    board = Board(SAP)
    board.post([POPULATION_NOTE], "survey:populations")
    answer = {**findings("supported"), "rationale": "The SAP prescribes LS means and standard errors.",
              "evidence": [{"page": METHOD[1], "quote": METHOD_QUOTE}], "open_questions": [], "convention_ids": [],
              "board_notes": [METHOD_NOTE, note("Invented", "x", METHOD[1], "Medians will be presented for every endpoint in the study.")]}
    client = Client(answer, {"slots": [], "question": ""}, {**answer, "board_notes": []}, {"slots": [], "question": ""})
    second = {**COMPONENT, "component_id": "TEST:second"}
    first, later = list(run_whiteboard(FAMILY, [COMPONENT, second], None, RULES, client, "claude-opus-5-5", "medium", board=board))
    request = client.calls[0]
    assert request["system"][0]["text"] == INSTRUCTIONS and INSTRUCTIONS.startswith(BASE) and str(NOTES_PER_ANSWER) in INSTRUCTIONS
    assert request["output_config"] == {"effort": "medium", "format": ANSWER_FORMAT} and "board_notes" in ANSWER_FORMAT["schema"]["required"]
    assert [item["topic"] for item in json.loads(request["messages"][0]["content"])["whiteboard"]] == ["Full Analysis Set"]
    # The first component's verified note is on the board, its invented one is not, and the second component is shown it.
    assert first["whiteboard"] == {"shown": [1], "offered": 2, "posted": [2], "status_before_conflict_check": "supported"}
    assert [item["topic"] for item in json.loads(client.calls[2]["messages"][0]["content"])["whiteboard"]] == ["Full Analysis Set", "LS means"]
    assert later["whiteboard"]["shown"] == [1, 2] and board.notes[1]["by"] == COMPONENT["component_id"]
    # The record is the two-pass baseline's, and the notes are not left in the assessment.
    assert first["mapping"]["assessment"]["status"] == "supported" and first["baseline"]["model_calls"] == 2
    assert "board_notes" not in json.dumps(first["mapping"])
    # With posting off the board is read and not added to.
    quiet = Board(SAP)
    list(run_whiteboard(FAMILY, [COMPONENT], None, RULES, Client(answer, {"slots": [], "question": ""}), "claude-opus-5-5", "medium",
                        board=quiet, posting=False))
    assert quiet.notes == []
