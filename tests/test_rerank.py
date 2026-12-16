"""The agent with a language model reranker: what the model names goes first, and the agent's loop is the same."""

import json
from pathlib import Path
from types import SimpleNamespace

import anthropic

import pytest

from traceability import budget
from traceability.agent import SapIndex, run_agent
from traceability.rerank import FORMAT, PRICES, RerankedIndex, SharedLimit, component_text, named

from conftest import METHOD, OTHER_VISIT, POPULATION, SAP_ID, SAP_VERSION, entry
from test_agent import FAMILY, METHOD_QUOTE, PAGES, RULES, SCHEMA, submit

SAP = {"document_id": SAP_ID, "version": SAP_VERSION}
COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]


def answer(text, stop="end_turn", model="claude-haiku-5-5"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop, model=model,
                           usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 900, "output_tokens": 12}))


class Client:
    """Stands in for anthropic.Anthropic. A call with tools is the agent's, and any other call is the reranker's."""

    def __init__(self, ranked, *turns):
        self.ranked, self.turns, self.reranks, self.calls = ranked, list(turns), [], []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        if "tools" not in request:
            self.reranks.append(request)
            if isinstance(self.ranked, Exception):
                raise self.ranked
            return self.ranked if isinstance(self.ranked, SimpleNamespace) else answer(json.dumps({"ranked": self.ranked}))
        self.calls.append(request)
        content = self.turns.pop(0)
        return SimpleNamespace(content=content, stop_reason="tool_use", model=request["model"],
                               usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 10}))


def test_what_the_model_names_goes_first_and_the_rest_keep_the_keyword_order():
    keyword = [passage["passage_id"] for passage in SapIndex(SAP, PAGES).first_candidates(COMPONENT, 8)]
    assert len(keyword) >= 3
    last = len(keyword)
    used = []
    index = RerankedIndex(SAP, PAGES, Client([last, 99, last, 1]), on_usage=lambda usage, model: used.append((usage, model)))
    ranked = [passage["passage_id"] for passage in index.first_candidates(COMPONENT, 8)]
    # A number outside the list and a repeated number are dropped. The passages not named follow in the keyword order.
    assert ranked == [keyword[-1], keyword[0], *keyword[1:-1]]
    request = index.client.reranks[0]
    assert request["model"] == "claude-haiku-5-5" and request["output_config"] == {"effort": "low", "format": FORMAT}
    # The fictional SAP has fewer passages than the 12 the reranker names by default, so it is asked for all there are.
    assert f"the {last} most useful" in request["system"] and "tools" not in request
    message = request["messages"][0]["content"]
    assert message.startswith(component_text(COMPONENT)) and "Label: Change from baseline, LS mean (SE)" in message
    assert f"[1] page {METHOD[1]}" in message or f"[1] page {OTHER_VISIT[1]}" in message or f"[1] page {POPULATION[1]}" in message
    assert used == [({"input_tokens": 900, "output_tokens": 12}, "claude-haiku-5-5")]
    # Only as many as the agent asked for are returned, and they start with what the model named.
    assert [passage["passage_id"] for passage in index.first_candidates(COMPONENT, 1)] == [keyword[-1]]
    summary = index.rerank_summary()
    assert (summary["calls"], summary["not_answered"], summary["failed"]) == (2, 0, 0)
    assert summary["token_usage"] == {"input_tokens": 1800, "output_tokens": 24} and summary["candidates_moved_in"] == 1


def test_an_answer_that_names_nothing_or_a_failed_call_leaves_the_keyword_order():
    keyword = [passage["passage_id"] for passage in SapIndex(SAP, PAGES).first_candidates(COMPONENT, 8)]
    for reply in (answer("not json"), answer(json.dumps({"ranked": [1]}), stop="refusal"), answer(json.dumps({"ranked": [1]}), stop="max_tokens"),
                  answer(json.dumps({"other": []}))):
        index = RerankedIndex(SAP, PAGES, Client(reply))
        assert [passage["passage_id"] for passage in index.first_candidates(COMPONENT, 8)] == keyword
        assert index.rerank_summary()["not_answered"] == 1 and index.rerank_summary()["failed"] == 0
    failure = anthropic.APIConnectionError(request=None)  # the request it failed on plays no part here
    index = RerankedIndex(SAP, PAGES, Client(failure))
    assert [passage["passage_id"] for passage in index.first_candidates(COMPONENT, 8)] == keyword
    assert index.rerank_summary()["failed"] == 1 and index.rerank_summary()["calls"] == 0
    assert named(answer(json.dumps({"ranked": [2, "3", 2, 0, 1]})), 2) == [1, 0]


def test_the_model_is_asked_for_no_more_passages_than_the_pool_holds_and_the_count_is_recorded():
    pool = len(SapIndex(SAP, PAGES).first_candidates(COMPONENT, 50))
    assert 1 < pool < 12
    # A pool smaller than the 12 named by default: the instruction names the pool's size.
    index = RerankedIndex(SAP, PAGES, Client([1]))
    index.first_candidates(COMPONENT, 8)
    assert f"the {pool} most useful" in index.client.reranks[0]["system"] and index.reranks[0]["asked"] == pool
    # The agent is shown more than the reranker's setting: the instruction names what the agent is shown.
    index = RerankedIndex(SAP, PAGES, Client([1]), keep=1)
    index.first_candidates(COMPONENT, 2)
    assert "the 2 most useful" in index.client.reranks[0]["system"]
    assert (index.rerank_summary()["names"], index.rerank_summary()["asked_most"]) == (1, 2)
    # The setting itself, when the pool and the agent's limit leave it alone.
    index = RerankedIndex(SAP, PAGES, Client([1]), keep=2)
    index.first_candidates(COMPONENT, 1)
    assert "the 2 most useful" in index.client.reranks[0]["system"] and index.rerank_summary()["asked_most"] == 2
    assert RerankedIndex(SAP, PAGES, Client([1])).rerank_summary()["asked_most"] == 0


def test_each_component_has_a_record_of_the_pool_the_names_and_the_order_given(tmp_path):
    keyword = [passage["passage_id"] for passage in SapIndex(SAP, PAGES).first_candidates(COMPONENT, 8)]
    index = RerankedIndex(SAP, PAGES, Client([len(keyword), 1]))
    given = [passage["passage_id"] for passage in index.first_candidates(COMPONENT, 2)]
    record = index.reranks[0]
    assert record["component_id"] == COMPONENT["component_id"] and record["outcome"] == "named"
    assert record["pool_ids"] == keyword and record["named_ids"] == [keyword[-1], keyword[0]] and record["first_ids"] == given
    # The other outcomes: an answer that names nothing, a failed call, and a pool too small to call the model for.
    for reply, outcome in ((answer("not json"), "not_answered"), (anthropic.APIConnectionError(request=None), "failed")):
        other = RerankedIndex(SAP, PAGES, Client(reply))
        other.first_candidates(COMPONENT, 8)
        assert (other.reranks[0]["outcome"], other.reranks[0]["named_ids"], other.reranks[0]["first_ids"]) == (outcome, [], keyword)
    single = RerankedIndex(SAP, PAGES, Client([1]), pool=1)
    single.first_candidates(COMPONENT, 8)
    assert single.reranks[0]["outcome"] == "no_call" and single.reranks[0]["first_ids"] == keyword[:1] and single.client.reranks == []
    # The log holds one line for each record, and the agent's entries are not touched by it.
    index.first_candidates({**COMPONENT, "component_id": "TEST:second"}, 2)
    index.write_log(tmp_path / "logs" / "rerank.jsonl")
    lines = [json.loads(line) for line in (tmp_path / "logs" / "rerank.jsonl").read_text(encoding="utf-8").splitlines()]
    assert lines == index.reranks and [line["component_id"] for line in lines] == [COMPONENT["component_id"], "TEST:second"]


def test_the_agent_runs_its_own_loop_on_the_reranked_candidates():
    keyword = [passage["passage_id"] for passage in SapIndex(SAP, PAGES).first_candidates(COMPONENT, 8)]
    client = Client([len(keyword)], [submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    index = RerankedIndex(SAP, PAGES, client)
    result = list(run_agent(FAMILY, [COMPONENT], index, RULES, client, "claude-opus-5-5", "medium", SCHEMA))[0]
    shown = [passage["passage_id"] for passage in json.loads(client.calls[0]["messages"][0]["content"])["candidates"]]
    assert shown[0] == keyword[-1] and sorted(shown) == sorted(keyword)
    assert result["mapping"]["assessment"]["status"] == "supported" and result["agent"]["context"] == "retrieved"
    assert len(client.reranks) == 1 and client.calls[0]["model"] == "claude-opus-5-5"
    # The reranking record stays beside the run: the entry holds what the agent wrote and nothing else.
    assert set(result) == {"component", "retrieval", "mapping", "agent"} and "rerank" not in json.dumps(result)
    # No file of the evaluated systems names this module, so the systems are as they were.
    root = Path(__file__).resolve().parents[1]
    assert "rerank" not in (root / "traceability/agent.py").read_text(encoding="utf-8")


def test_one_spending_limit_covers_the_agent_and_the_reranker():
    agent, reranker = budget.Budget("claude-opus-5-5"), budget.Budget("claude-haiku-5-5", prices=PRICES["claude-haiku-5-5"])
    limit = SharedLimit(0.00015, agent, reranker)
    reranker.add({"input_tokens": 900, "output_tokens": 12}, "claude-haiku-5-5")   # about a hundredth of a cent
    assert not limit.exhausted() and limit.check() is None
    reranker.add({"input_tokens": 900, "output_tokens": 12}, "claude-haiku-5-5")
    assert limit.exhausted() and limit.spent() == pytest.approx(reranker.spent + agent.spent)
    with pytest.raises(budget.CapReached):
        limit.check()
    # The agent's spend counts toward the same limit.
    both = SharedLimit(0.01, budget.Budget("claude-opus-5-5"), budget.Budget("claude-haiku-5-5", prices=PRICES["claude-haiku-5-5"]))
    both.budgets[0].add({"input_tokens": 2000, "output_tokens": 200}, "claude-opus-5-5")
    assert both.exhausted()
    # No limit, no stop. A limit needs a price for both models and has to be positive.
    assert not SharedLimit(None, budget.Budget("claude-opus-5-5"), budget.Budget("a-model-with-no-price")).exhausted()
    with pytest.raises(ValueError, match="No price is recorded for a-model-with-no-price"):
        SharedLimit(1.0, budget.Budget("claude-opus-5-5"), budget.Budget("a-model-with-no-price"))
    with pytest.raises(ValueError, match="positive"):
        SharedLimit(0, agent, reranker)


def test_a_run_stops_when_the_reranker_alone_has_spent_the_limit():
    agent, reranker = budget.Budget("claude-opus-5-5"), budget.Budget("claude-haiku-5-5", prices=PRICES["claude-haiku-5-5"])
    limit = SharedLimit(0.00005, agent, reranker)
    client = Client([1], [submit("supported", [(METHOD[0], METHOD_QUOTE)])], [submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    index = RerankedIndex(SAP, PAGES, client, on_usage=reranker.add, before_call=limit.check)
    second = {**COMPONENT, "component_id": "TEST:second"}
    entries = list(run_agent(FAMILY, [COMPONENT, second], index, RULES, client, "claude-opus-5-5", "medium", SCHEMA,
                             on_usage=agent.add, stop=limit.exhausted, before_call=limit.check))
    # The reranker's one call passed the limit, so the agent made no call, nothing was recorded, and no second label started.
    assert entries == [] and len(client.reranks) == 1 and client.calls == [] and agent.spent == 0 and limit.exhausted()
    # Once the limit is reached the reranker does not start a call either.
    with pytest.raises(budget.CapReached):
        index.first_candidates(COMPONENT, 8)
    assert len(client.reranks) == 1


def test_the_command_refuses_a_stale_component_file_and_writes_the_log_and_the_count_asked_for(tmp_path, monkeypatch, capsys):
    from traceability import rerank
    family = {**FAMILY, "shells": [{**FAMILY["shells"][0], "version": "1.0"}]}
    clients = []

    def command(component, *options):
        (tmp_path / "components.jsonl").write_text(json.dumps(component) + "\n", encoding="utf-8")
        client = Client([1], [submit("supported", [(METHOD[0], METHOD_QUOTE)])])
        monkeypatch.setattr(rerank, "select_family", lambda manifest, family_id: family)
        monkeypatch.setattr(rerank, "extract_pages", lambda sap, pdf, ocr=False: PAGES)
        monkeypatch.setattr(rerank.anthropic, "Anthropic", lambda: clients.append(client) or client)
        monkeypatch.setattr(rerank.sys, "argv", ["rerank", "--family", "TEST", "--pdf", str(tmp_path / "sap.pdf"), "--components",
                                                 str(tmp_path / "components.jsonl"), "--context", "retrieved", *options])
        rerank.main()
        return capsys.readouterr()

    # A component cut from another shell version stops the run before any client is made.
    with pytest.raises(SystemExit) as stopped:
        command({**COMPONENT, "shell_version": "0.9"})
    assert stopped.value.code == 1 and clients == []
    assert "does not match the selected SAP and shell version" in capsys.readouterr().err
    # A run that shows the agent more than --rerank-names records the larger number, and the log holds the record.
    printed = command(COMPONENT, "--top-k", "14", "--rerank-log", str(tmp_path / "rerank.jsonl"))
    result = json.loads(printed.out)
    assert result["mapping"]["assessment"]["status"] == "supported"
    assert result["run_settings"]["retrieval"].endswith("names 14 as the first candidates")
    assert json.loads(printed.err)["reranker"]["names"] == 12
    lines = [json.loads(line) for line in (tmp_path / "rerank.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(line["component_id"], line["outcome"]) for line in lines] == [(COMPONENT["component_id"], "named")]
    assert lines[0]["first_ids"][0] == lines[0]["pool_ids"][0] and lines[0]["asked"] == len(lines[0]["pool_ids"])
    # With the settings as they come, the string names the 12 it named before.
    assert json.loads(command(COMPONENT).out)["run_settings"]["retrieval"].endswith("names 12 as the first candidates")
