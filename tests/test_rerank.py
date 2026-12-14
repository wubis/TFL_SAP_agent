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
    assert "the 12 most useful" in request["system"] and "tools" not in request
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


def test_the_agent_runs_its_own_loop_on_the_reranked_candidates():
    keyword = [passage["passage_id"] for passage in SapIndex(SAP, PAGES).first_candidates(COMPONENT, 8)]
    client = Client([len(keyword)], [submit("supported", [(METHOD[0], METHOD_QUOTE)])])
    index = RerankedIndex(SAP, PAGES, client)
    result = list(run_agent(FAMILY, [COMPONENT], index, RULES, client, "claude-opus-5-5", "medium", SCHEMA))[0]
    shown = [passage["passage_id"] for passage in json.loads(client.calls[0]["messages"][0]["content"])["candidates"]]
    assert shown[0] == keyword[-1] and sorted(shown) == sorted(keyword)
    assert result["mapping"]["assessment"]["status"] == "supported" and result["agent"]["context"] == "retrieved"
    assert len(client.reranks) == 1 and client.calls[0]["model"] == "claude-opus-5-5"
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
