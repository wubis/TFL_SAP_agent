"""The fictional demonstration trial: one invented SAP and three invented shells, written for this project.

The development SAPs cannot be shown on a public page until someone approves hosting them. This trial
can: DEMO-001, its product, and every rule in its SAP are made up, and the whole of it is in
data/demonstration/. It has no reference answers and is no part of the benchmark. It exists so the
demo can be opened, exported, and hosted with nothing but this repository.

    python3 -m traceability.demo_family --out data/demonstration/saved-runs

runs the agent, the general-purpose LLM, and the two-pass LLM on its nineteen components and writes
the run files the demo shows. Credentials come from the environment (ANTHROPIC_API_KEY). The text is
fictional, so these run files and their prompts can be stored in the repository.
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from traceability import budget
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.provenance import run_settings
from traceability.retrieval import ROOT, extract_pages, read_components

FOLDER = ROOT / "data" / "demonstration"
SYSTEMS = ("agent", "llm_baseline", "llm_two_pass")


def load(folder=FOLDER):
    """The family record, the path of its PDF, and its components. The PDF must be the file the record names."""
    folder = Path(folder)
    family = json.loads((folder / "family.json").read_text(encoding="utf-8"))
    pdf = folder / "demo-001.pdf"
    if family.get("partition") != "demonstration":
        raise ValueError("The demonstration family must be marked as partition 'demonstration'")
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != family["sap"]["source_pdf_sha256"]:
        raise ValueError("data/demonstration/demo-001.pdf is not the file its family record names")
    components = list(read_components(folder / "components.jsonl"))
    return family, pdf, components


def run_all(out, client, model, effort, max_usd=3.0, workers=4):
    """Run the three systems on the demonstration trial and write one run file each. Returns the spend report."""
    from traceability.agent import SapIndex, run_agent
    from traceability.llm_baseline import run_baseline

    family, pdf, components = load()
    schema = json.loads((ROOT / "schemas/traceability.schema.json").read_text(encoding="utf-8"))
    rules = json.loads((ROOT / "benchmark/display-conventions.json").read_text(encoding="utf-8"))["conventions"]
    pages = list(extract_pages(family["sap"], pdf, ocr=True))
    spend = budget.Budget(model, max_usd)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    common = {"on_usage": spend.add, "stop": spend.exhausted, "before_call": spend.check}
    runs = {
        "agent": (lambda: run_agent(family, components, SapIndex(family["sap"], pages, pdf=pdf), rules, client, model, effort,
                                    schema, workers=workers, context="full", conflict_check=True, **common),
                  run_settings("agent", model=model, effort=effort, first_candidates=8, max_lookups=6, max_submissions=2,
                               retrieval="BM25", context="full", conflict_check=True, scanned_page_images=True, ocr=True,
                               limit=None)),
        "llm_baseline": (lambda: run_baseline(family, components, pages, rules, client, model, effort, None, workers, **common),
                         run_settings("llm_baseline", model=model, effort=effort, tools="none", retries=0, ocr=True,
                                      limit=None, conflict_check=False)),
        "llm_two_pass": (lambda: run_baseline(family, components, pages, rules, client, model, effort, None, workers,
                                              conflict_check=True, **common),
                         run_settings("llm_two_pass", model=model, effort=effort, tools="none", retries=0, ocr=True,
                                      limit=None, conflict_check=True)),
    }
    written = {}
    for system, (start, settings) in runs.items():
        entries = [{**entry, "run_settings": settings} for entry in start()]
        if len(entries) != len(components):
            raise ValueError(f"{system}: the spending limit stopped the run after {len(entries)} of {len(components)} components")
        path = out / f"{system}-{family['family_id']}-run.jsonl"
        path.write_text("".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in entries), encoding="utf-8")
        written[system] = len(entries)
    return {**spend.report(), "components": written}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=FOLDER / "saved-runs")
    parser.add_argument("--model", default=os.environ.get("TRACEABILITY_MODEL", DEFAULT_MODEL))
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--max-usd", type=float, default=3.0, help="Soft spending limit for the three runs together")
    args = parser.parse_args()
    import anthropic
    try:
        report = run_all(args.out, anthropic.Anthropic(), args.model, args.effort, args.max_usd)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    except TypeError as exc:
        if "authentication method" not in str(exc):
            raise
        parser.exit(1, "Anthropic credentials are missing. Set ANTHROPIC_API_KEY.\n")
    print(json.dumps(report, indent=1), file=sys.stderr)


if __name__ == "__main__":
    main()
