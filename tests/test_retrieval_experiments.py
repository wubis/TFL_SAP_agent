"""The retrieval experiments: the frozen cut is reproduced, sizes are compared at the same amount of text, and no model is needed here."""

import importlib.util
import json
from pathlib import Path

import numpy as np  # from requirements-experiments.txt: the experiments need it and the systems do not
import pytest

from traceability.retrieval import segment_pages

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("retrieval_experiments", ROOT / "benchmark" / "retrieval_experiments.py")
experiments = importlib.util.module_from_spec(spec)
spec.loader.exec_module(experiments)

PAGE_ONE = "\n".join(["3 Primary endpoint", "",
                      " ".join(f"alpha{number}" for number in range(130)), "",
                      "The primary endpoint is analyzed in the Full Analysis Set with an ANCOVA model.", "",
                      "4 Secondary endpoints", "",
                      "Secondary endpoints are summarized with the median and the interquartile range."])
PAGE_TWO = "\n".join(["5 Sensitivity analysis", "", "The primary analysis is repeated in the Per Protocol Set.", "",
                      " ".join(f"beta{number}" for number in range(40))])
PAGES = [(1, 1, PAGE_ONE, "pdf_text"), (2, 2, PAGE_TWO, "pdf_text")]


class StubModels:
    """Stands in for the embedding and reranking models: vectors and scores that depend only on the words."""

    def passages(self, name, texts):
        return np.array([[1.0 if "median" in text else 0.0, 1.0 if "ANCOVA" in text else 0.0, 0.01] for text in texts])

    def queries(self, name, texts):
        return np.array([[1.0, 0.0, 0.0] for _ in texts])  # every query looks for the median passage

    def rerank(self, name, query, texts):
        return np.array([5.0 if "Per Protocol" in text else 0.0 for text in texts])  # and the reranker likes the last one

    def llm_rerank(self, tag, model, effort, keep, component, candidates):
        self.asked = getattr(self, "asked", []) + [(tag, model, effort, keep, component, candidates)]
        return [at for at, (page, text) in enumerate(candidates) if "Per Protocol" in text][:keep]  # the model names that one too


def family(references):
    component = {"record_type": "component", "component_id": "T:row", "family_id": "T", "shell_id": "T-TABLE", "shell_version": "1",
                 "locator": "row 1", "kind": "table_row", "label": "ANCOVA model",
                 "context": {"population": "Full Analysis Set", "endpoint": None, "visit": None, "treatment_groups": [], "surrounding_labels": []}}
    return experiments.Family({"family_id": "T", "sap": {"document_id": "T-SAP"}}, PAGES, [component], {"T:row": references}, StubModels())


def reference(*anchors, groups=None):
    evidence = [{"passage_id": name, "page": page, "quote": quote} for name, page, quote in anchors]
    return {"assessment": {"evidence": evidence},
            "evidence_groups": groups or [{"alternatives": [[name]]} for name, _, _ in anchors]}


def test_the_frozen_cut_is_one_of_the_chunkings_and_the_others_differ_in_what_they_join():
    frozen = [(passage.page, passage.section, passage.text) for passage in segment_pages("T-SAP", PAGES)]
    assert [(passage.page, passage.section, passage.text) for passage in experiments.chunk("T-SAP", PAGES, "para-90-60")] == frozen
    # 130 words in one paragraph: two windows of the frozen size, and one of 150.
    assert [len(passage.text.split()) for passage in experiments.chunk("T-SAP", PAGES, "para-90-60")][:2] == [90, 70]
    assert len(experiments.chunk("T-SAP", PAGES, "para-150-100")) < len(frozen)
    # A section chunk joins the paragraphs under one heading. A page chunk joins everything on the page.
    section = experiments.chunk("T-SAP", PAGES, "section-250-150")
    assert [passage.section for passage in section] == ["3 Primary endpoint", "4 Secondary endpoints", "5 Sensitivity analysis"]
    assert "alpha0" in section[0].text and "ANCOVA" in section[0].text and "median" not in section[0].text
    whole = experiments.chunk("T-SAP", PAGES, "page-whole")
    assert [passage.page for passage in whole] == [1, 2] and "ANCOVA" in whole[0].text and "median" in whole[0].text
    assert len({passage.passage_id for name in experiments.CHUNKERS for passage in experiments.chunk("T-SAP", PAGES, name)}) \
        == sum(len(experiments.chunk("T-SAP", PAGES, name)) for name in experiments.CHUNKERS)
    # No chunking loses or invents a word of the SAP's paragraphs.
    words = sorted(word for _, _, _, _, block in experiments.blocks(PAGES) for word in block)
    assert sorted(word for passage in whole for word in passage.text.split()) == words


def test_an_anchor_counts_on_its_own_page_and_sizes_are_compared_at_the_same_amount_of_text():
    ancova = ("ancova", 1, "analyzed in the Full Analysis Set with an ANCOVA model")
    median = ("median", 1, "summarized with the median")
    wrong_page = ("elsewhere", 2, "analyzed in the Full Analysis Set with an ANCOVA model")
    scored = family(reference(ancova, median, wrong_page)).score({"chunker": "para-90-60", "method": "bm25"})
    assert (scored["anchors"], scored["components"]) == (3, 1)
    assert scored["found_top_1"] == 1 and scored["complete_top_1"] == 0  # BM25 puts the ANCOVA paragraph first
    # BM25 returns only chunks that share a word with the query, so the median paragraph is never returned,
    # and the quotation cited on another page is never counted.
    assert scored["found_top_10"] == 1
    # A component is complete when every evidence group is covered by one of its alternatives.
    either = reference(ancova, wrong_page, groups=[{"alternatives": [["ancova"], ["elsewhere"]]}])
    assert family(either).score({"chunker": "para-90-60", "method": "bm25"})["complete_top_1"] == 1
    # A whole page is one chunk of 166 words. Under a budget of words it is cut, so it cannot win by being long.
    page = family(reference(ancova, median))
    budget = experiments.BUDGETS
    try:
        experiments.BUDGETS = (135, 400)
        scored = page.score({"chunker": "page-whole", "method": "bm25"})
    finally:
        experiments.BUDGETS = budget
    assert scored["found_top_1"] == 2            # the first whole page holds both quotations
    assert scored["found_in_135_words"] == 0     # its first 135 words stop inside the long paragraph, before either one
    assert scored["found_in_400_words"] == 2
    # A component with no reference evidence is not counted.
    assert family(reference()).score({"chunker": "para-90-60", "method": "bm25"})["components"] == 0


def test_fusion_and_reranking_change_the_order_as_their_settings_say():
    one = family(reference(("median", 1, "summarized with the median")))
    chunks = one.chunks("para-90-60")
    first = lambda config: chunks[one.ranking(config)[0][0]].text
    plain = {"chunker": "para-90-60", "method": "bm25"}
    assert "ANCOVA" in first(plain)                                                       # the label's own words
    assert "median" in first({"chunker": "para-90-60", "method": "dense", "model": "stub"})  # what the stub query looks for
    # With all the weight on one list, fusion returns that list's first choice.
    assert "median" in first({"chunker": "para-90-60", "method": "rrf", "model": "stub", "k": 60, "dense_weight": 50.0})
    assert "ANCOVA" in first({"chunker": "para-90-60", "method": "rrf", "model": "stub", "k": 60, "dense_weight": 0.01})
    assert "median" in first({"chunker": "para-90-60", "method": "alpha", "model": "stub", "alpha": 0.95})
    assert "ANCOVA" in first({"chunker": "para-90-60", "method": "alpha", "model": "stub", "alpha": 0.05})
    # A reranker reorders only the chunks it is given, and the rest keep their places behind them.
    whole = {"chunker": "para-90-60", "method": "rerank", "pool": plain, "pool_size": 50, "reranker": "stub"}
    assert "Per Protocol" in first(whole)
    narrow = one.ranking({**whole, "pool_size": 1})[0]
    assert narrow == one.ranking(plain)[0]
    assert sorted(one.ranking(whole)[0]) == sorted(one.ranking(plain)[0])
    # Every configuration has a name a reader can follow, and the names differ.
    names = {experiments.label(config) for config in (plain, whole, {**whole, "blend": True, "k": 60},
                                                      {"chunker": "para-90-60", "method": "rrf", "model": "a/b", "k": 10, "dense_weight": 0.5},
                                                      {"chunker": "para-90-60", "method": "alpha", "model": "a/b", "alpha": 0.2})}
    assert len(names) == 5 and "BM25" in names


def test_a_named_list_is_scored_without_choosing_and_the_report_names_the_baseline():
    one = family(reference(("ancova", 1, "analyzed in the Full Analysis Set with an ANCOVA model")))
    baseline = {"stage": "baseline", **experiments.evaluate([one], {"chunker": "para-90-60", "method": "bm25"})}
    pick = {"stage": "named", **experiments.evaluate([one], {"chunker": "page-whole", "method": "bm25"})}
    assert baseline["by_family"]["T"]["anchors"] == 1 and json.dumps(baseline)  # a row is plain data
    text = experiments.report([baseline, pick], [one], "development", [pick])
    assert "## The baseline the systems use" in text and "## The configurations named for this run" in text
    assert "page-whole" in text and "No system was changed" in text


def test_a_language_model_reranker_moves_what_it_names_to_the_front_and_keeps_the_rest_in_order():
    one = family(reference(("median", 1, "summarized with the median")))
    chunks, plain = one.chunks("para-90-60"), {"chunker": "para-90-60", "method": "bm25"}
    named = {"chunker": "para-90-60", "method": "llm", "pool": plain, "pool_size": 50, "model": "a-model", "effort": "low", "keep": 3}
    first, before = one.ranking(named)[0], one.ranking(plain)[0]
    assert "Per Protocol" in chunks[first[0]].text and first[1:] == [at for at in before if at != first[0]]
    tag, model, effort, keep, component, candidates = one.models.asked[0]
    assert (model, effort, keep) == ("a-model", "low", 3) and tag == experiments.label(named) and "a-model" in tag
    # The model is shown the label with its context, and each candidate with its page.
    assert component.splitlines()[:3] == ["Label: ANCOVA model", "Kind of label: table row", "Population: Full Analysis Set"]
    assert [page for page, _ in candidates] == [chunks[at].page for at in before]
    # No call is made for a component that has no reference evidence, because it is not scored.
    none = family(reference())
    assert none.ranking(named)[0] == none.ranking(plain)[0] and not hasattr(none.models, "asked")


def test_a_language_model_answer_is_stored_counted_and_checked(tmp_path, monkeypatch):
    from types import SimpleNamespace
    calls = []

    def create(**request):
        calls.append(request)
        usage = SimpleNamespace(model_dump=lambda: {"input_tokens": 1000, "output_tokens": 200})
        return SimpleNamespace(model=request["model"], stop_reason="end_turn", usage=usage,
                               content=[SimpleNamespace(type="text", text=json.dumps({"ranked": [2, 9, 2, 1]}))])

    models = experiments.Models(experiments.Cache(tmp_path))
    models.client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    ask = lambda: models.llm_rerank("tag", "claude-haiku-5-5", "low", 2, "Label: Mean (SD)", [(1, "first"), (2, "second")])
    # A number outside the list and a repeated number are dropped. The places returned count from zero.
    assert ask() == [1, 0]
    request = calls[0]
    assert request["output_config"] == {"effort": "low", "format": experiments.LLM_FORMAT} and "the 2 most useful" in request["system"]
    assert "[1] page 1\nfirst" in request["messages"][0]["content"] and "Label: Mean (SD)" in request["messages"][0]["content"]
    # The second time the stored answer is read, and its tokens are still counted for the report.
    assert ask() == [1, 0] and len(calls) == 1
    assert models.llm_usage["tag"] == {"model": "claude-haiku-5-5", "calls": 2, "unanswered": 0, "input_tokens": 2000, "output_tokens": 400}
    row = experiments.evaluate([SimpleNamespace(models=models, record={"family_id": "T"}, score=lambda config: {"anchors": 1})],
                               {"chunker": "para-90-60", "method": "bm25"})
    assert "llm" not in row  # only a configuration that called the model carries a cost


def test_the_grid_is_refused_on_the_other_partition_and_a_named_list_is_not(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("sys.argv", ["retrieval_experiments.py", "--partition", "held_out", "--out", str(tmp_path / "out")])
    with pytest.raises(SystemExit) as stopped:
        experiments.main()
    assert stopped.value.code == 2 and "runs on the development trials only" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
    # With a named list the same partition gets past that check, and stops at the next thing it needs: the SAP files.
    named = tmp_path / "named.json"
    named.write_text(json.dumps([{"chunker": "para-90-60", "method": "bm25"}]), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["retrieval_experiments.py", "--partition", "held_out", "--configs", str(named),
                                     "--out", str(tmp_path / "out"), "--cache", str(tmp_path / "cache")])
    with pytest.raises(ValueError, match="Give the SAP PDF"):
        experiments.main()


def test_kept_pages_are_named_for_the_file_the_recognition_setting_and_the_extractor(tmp_path, monkeypatch):
    cache = experiments.Cache(tmp_path / "cache")
    one, other = tmp_path / "one.pdf", tmp_path / "other.pdf"
    one.write_bytes(b"%PDF-1.4 first document")
    other.write_bytes(b"%PDF-1.4 a later version of the document")
    first = experiments.pages_path(cache, "T", one, True)
    assert first == experiments.pages_path(cache, "T", one, True) and first.name.startswith("pages-T-") and first.parent == cache.folder
    assert len({first, experiments.pages_path(cache, "T", other, True), experiments.pages_path(cache, "T", one, False),
                experiments.pages_path(cache, "U", one, True)}) == 4
    monkeypatch.setattr(experiments, "EXTRACTOR", "another-extractor/9")
    assert experiments.pages_path(cache, "T", one, True) != first


def test_the_cost_of_the_reranker_is_also_given_for_every_label(tmp_path):
    from types import SimpleNamespace

    def create(**request):
        usage = SimpleNamespace(model_dump=lambda: {"input_tokens": 1_000_000, "output_tokens": 0})
        return SimpleNamespace(model=request["model"], stop_reason="end_turn", usage=usage,
                               content=[SimpleNamespace(type="text", text=json.dumps({"ranked": [1]}))])

    models = experiments.Models(experiments.Cache(tmp_path))
    models.client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    scored, unscored = family(reference(("ancova", 1, "analyzed in the Full Analysis Set with an ANCOVA model"))), family(reference())
    scored.models = unscored.models = models
    config = {"chunker": "para-90-60", "method": "llm", "pool": {"chunker": "para-90-60", "method": "bm25"}, "pool_size": 50,
              "model": "claude-haiku-5-5", "effort": "low", "keep": 3}
    row = experiments.evaluate([scored, unscored], config)
    # One label has reference evidence and is reranked. The other is not scored, so it is not reranked, and the cost is scaled to both.
    assert (row["llm"]["calls"], row["llm"]["labels_in_the_trials"]) == (1, 2)
    assert row["llm"]["estimated_usd"] == 0.1 and row["llm"]["estimated_usd_for_every_label"] == 0.2
    text = experiments.report([{"stage": "baseline", **experiments.evaluate([scored, unscored], {"chunker": "para-90-60", "method": "bm25"})},
                               {"stage": "named", **row}], [scored, unscored], "development", [{"stage": "named", **row}])
    assert "Estimated cost for every label" in text and "less than the cost of reranking every label" in text
