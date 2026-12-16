"""Exercise the hybrid entry points with fictional data and no model downloads."""
import csv
import io
import json
from types import SimpleNamespace

import pytest

from traceability import demo_app, hybrid_agent as hybrid
from traceability.review import ReviewStore, load_run, matrix_csv, matrix_json
from conftest import METHOD, entry
from test_agent import FAMILY, METHOD_QUOTE, PAGES, FakeClient, submit
from test_hybrid_and_shells import toy_embed


class Client(FakeClient):
    def create(self, **kwargs):
        if kwargs["model"] != hybrid.RERANKER:
            return super().create(**kwargs)
        self.calls.append(kwargs)
        passages = json.loads(kwargs["messages"][0]["content"])["passages"]
        pick = next(p["number"] for p in passages if p["page"] == METHOD[1])
        data = {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps({"ranked": [pick]})}]}
        return SimpleNamespace(model=hybrid.RERANKER, model_dump=lambda: data,
                               usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 1000, "output_tokens": 10}))


@pytest.fixture
def inputs(monkeypatch):
    monkeypatch.setattr(hybrid, "encoder", lambda: toy_embed)
    monkeypatch.setattr(hybrid, "extract_pages", lambda *args, **kwargs: iter(PAGES))
    family = dict(FAMILY, shells=[dict(FAMILY["shells"][0], version="1.0")])
    component = entry("ls-mean", "table_row", "LS mean")["component"]
    return family, component, Client([submit("supported", [(METHOD[0], METHOD_QUOTE)])])


def test_hybrid_agent_review_reload_and_export(inputs, tmp_path):
    family, component, client = inputs
    spend = hybrid.HybridBudget(hybrid.agent.DEFAULT_MODEL, 1)
    result, = hybrid.run(family, None, [component], client, spend)
    assert [call["model"] for call in client.calls] == [hybrid.RERANKER, spend.model]
    assert result["run_settings"]["system"] == "hybrid_agent"
    assert result["rerank"]["called"] and result["agent"]["context"] == "retrieved"
    assert json.loads(client.calls[1]["messages"][0]["content"])["candidates"][0]["passage_id"] == METHOD[0]
    assert spend.spent == pytest.approx(0.000705)
    run_file, reviews = tmp_path / "run.jsonl", tmp_path / "reviews.jsonl"
    run_file.write_text(json.dumps(result) + "\n")
    entries = load_run(run_file)
    ReviewStore(reviews, entries).save(result["mapping"]["mapping_id"], "accept")
    restored = ReviewStore(reviews, entries).current
    assert json.loads(matrix_json(entries, restored))[0]["review_action"] == "accept"
    row, = csv.DictReader(io.StringIO(matrix_csv(entries, restored)))
    assert row["final_evidence_quote"] == METHOD_QUOTE


def test_rerank_charge_stops_agent_before_opus(inputs):
    family, component, client = inputs
    spend = hybrid.HybridBudget(hybrid.agent.DEFAULT_MODEL, 0.0001)
    assert list(hybrid.run(family, None, [component], client, spend)) == []
    assert len(client.calls) == 1 and spend.exhausted()


def test_wrong_version_rejected_before_model_call(inputs):
    family, component, client = inputs
    spend = hybrid.HybridBudget(hybrid.agent.DEFAULT_MODEL, 1)
    with pytest.raises(ValueError, match="versions"):
        list(hybrid.run(family, None, [dict(component, shell_version="other")], client, spend))
    assert not client.calls


def test_demo_uses_hybrid_and_saves_provenance(inputs, tmp_path, monkeypatch):
    family, component, client = inputs
    monkeypatch.setattr(demo_app, "extract_pages", lambda *args, **kwargs: iter(PAGES))
    monkeypatch.setattr(demo_app.demo_family, "load", lambda: (family, None, [component]))
    bench = demo_app.Workbench({"families": []}, None, state=tmp_path, client=client, hybrid=True, demonstration=True)
    assert bench.trial("TEST").keyword_candidates(component)
    assert client.calls == [] and bench.budget.spent == 0
    result, _ = bench.run_live("TEST", component["component_id"], lambda event: None)
    assert result["run_settings"]["system"] == "hybrid_agent"
    assert bench.live()["hybrid"] and bench.live()["reranking_usd"] > 0
    assert load_run(tmp_path / "live-TEST-run.jsonl")[0]["rerank"]["pool_size"] == len(PAGES)
