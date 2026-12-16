"""Trace registered shells with contextual BM25, label-only BGE, Haiku and the retrieved-context agent.

Pass --components to use an existing component inventory. Otherwise the registered development
shell reader parses the original documents. Standard output is reviewable JSONL.
"""

import argparse
import json
import math
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import anthropic
from anthropic.types.beta import BetaMessage
from jsonschema import Draft202012Validator

from traceability import agent, budget
from traceability.dev_shells import parse_family_shells
from traceability.hybrid_experiment import BGE_REVISION, ExperimentalIndex, local_bge, promote, ranking_request
from traceability.provenance import run_settings
from traceability.retrieval import ROOT, extract_pages, read_components, select_family
from traceability.review import load_conventions, load_schema

RERANKER = "claude-haiku-5-5"
POOL = 50
SETTINGS = dict(system="hybrid_agent", retrieval="BM25 + label-only BGE, reciprocal rank fusion",
                bge_revision=BGE_REVISION, depth=100, pool=POOL, reranker=RERANKER,
                context="retrieved", first_candidates=8, conflict_check=False)


class AntClient:
    """Use the active ant profile. Credentials are handled exclusively by the CLI."""

    def __init__(self):
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        command = ["ant", "--format", "json", "beta:messages", "create"]
        for beta in request.pop("betas", []):
            command.extend(["--beta", beta])
        result = subprocess.run(command, input=json.dumps(request, default=lambda item: item.model_dump()),
                                capture_output=True, text=True, timeout=135)
        if result.returncode:
            raise ValueError("Anthropic CLI request failed. Check ant login, access and spending limits.")
        return BetaMessage.model_validate_json(result.stdout)


class HybridBudget(budget.Budget):
    """Include Haiku and assessment calls in the same soft limit."""

    def __init__(self, model, max_usd, prices=None):
        super().__init__(model, max_usd, prices)
        self.rerank_usd = 0.0

    def add_rerank(self, usage, model):
        if model != RERANKER:
            raise ValueError(f"Unexpected reranking model {model}")
        call = budget.Budget(model, prices=(0.10, 0.50, 0.01))
        call.add(usage)
        with self.lock:
            self.spent += call.spent
            self.rerank_usd += call.spent

    def report(self):
        return {**super().report(), "reranking_usd": round(self.rerank_usd, 6)}


@lru_cache(maxsize=1)
def encoder():
    return local_bge()


class HybridSapIndex(agent.SapIndex):
    """Change first candidates only. Lookups, quote checking and reviewer search use the original index."""

    def __init__(self, sap, pages, *, client, spend, pdf=None):
        super().__init__(sap, pages, pdf=pdf)
        self.client, self.spend = client, spend
        self.hybrid = None
        self.last_rerank = None

    def context_for(self, requested):
        return "retrieved" if requested == "auto" else super().context_for(requested)

    def first_candidates(self, component, limit):
        if self.hybrid is None:
            self.hybrid = ExperimentalIndex(self.bm25.passages, encoder())
        pool = self.hybrid.search(component, POOL)
        self.last_rerank = {"pool_size": len(pool), "called": False}
        if len(pool) < 2:
            return pool[:limit]
        self.spend.check()
        response = self.client.beta.messages.create(**ranking_request(component, pool, RERANKER))
        usage = response.usage.model_dump()
        self.spend.add_rerank(usage, response.model)
        ranked = promote(pool, response.model_dump())
        self.last_rerank.update(called=True, model=response.model, usage=usage,
                                selected_ranks=[pool.index(p) + 1 for p in ranked[:limit]])
        return ranked[:limit]


def run(family, pdf, components, client, spend, *, ocr=True):
    """Run one SAP at a time and yield entries for the review and export tools."""
    schema = load_schema()
    validator = Draft202012Validator({"$ref": "#/$defs/component", "$defs": schema["$defs"]})
    if not components or not all(validator.is_valid(c) for c in components):
        raise ValueError("Expected schema-valid shell components")
    if len({c["component_id"] for c in components}) != len(components):
        raise ValueError("Duplicate component ID")
    sap = family["sap"]
    shells = {s["document_id"]: s for s in family["shells"]}
    for c in components:
        shell = shells.get(c["shell_id"])
        if (c["family_id"] != family["family_id"] or not shell or shell["linked_sap_id"] != sap["document_id"]
                or c["shell_version"] != shell["version"]):
            raise ValueError("Component does not match the selected shell and SAP versions")
    index = HybridSapIndex(sap, extract_pages(sap, pdf, ocr=ocr), client=client, spend=spend)
    settings = run_settings(**SETTINGS, model=spend.model, effort="medium", ocr=ocr)
    for entry in agent.run_agent(family, components, index, load_conventions(), client, spend.model, "medium",
                                 schema, context="retrieved", on_usage=spend.add, stop=spend.exhausted,
                                 before_call=spend.check):
        entry["run_settings"] = settings
        entry["rerank"] = index.last_rerank
        yield entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--components", type=Path, help="Preparsed component JSONL")
    source.add_argument("--shell-file", type=Path, help="Separate registered Word shell")
    parser.add_argument("--ant", action="store_true", help="Use the active ant CLI profile instead of the Python SDK")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--max-usd", type=float, default=3.0, help="Combined soft limit for Haiku and Opus")
    args = parser.parse_args()
    if not math.isfinite(args.max_usd) or args.max_usd <= 0 or (args.limit is not None and args.limit < 1):
        parser.error("Supply a positive finite budget and positive component limit")
    spend = HybridBudget(agent.DEFAULT_MODEL, args.max_usd)
    written = 0
    try:
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        family = select_family(manifest, args.family)
        components = (list(read_components(args.components)) if args.components else
                      parse_family_shells(family, args.pdf, args.shell_file))[:args.limit]
        client = AntClient() if args.ant else anthropic.Anthropic()
        for entry in run(family, args.pdf, components, client, spend, ocr=not args.no_ocr):
            print(json.dumps(entry, ensure_ascii=False), flush=True)
            written += 1
        if written < len(components):
            parser.exit(2, "Stopped at the spending limit. Only completed components were written.\n")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, anthropic.AnthropicError) as exc:
        parser.exit(1, f"{exc}\n")
    finally:
        print(json.dumps({**spend.report(), "components_written": written}), file=sys.stderr)


if __name__ == "__main__":
    main()
