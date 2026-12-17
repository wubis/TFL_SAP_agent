# TFL to SAP Traceability Agent

[Read the six-page report](TFL_SAP_Final_Report.pdf) · [Reviewed benchmark](benchmark/README.md) · [Source manifest](data/source-manifest.json) · [Evaluation results](results/held-out-2026-12-02/report.md)

The agent checks individual rows, columns, titles and footnotes in clinical trial tables, figures and listings (TFLs) against the statistical analysis plan (SAP). It proposes a support status, explains the decision and highlights evidence for a reviewer. The reviewer can search the plan, correct the proposal and export a traceability matrix.

## Try the Demo Without an API Key

Use Python 3.13, Git, Ghostscript, Tesseract with English data, and Poppler. On macOS the system packages are available through `brew install python@3.13 git ghostscript tesseract poppler`. On Linux install the corresponding packages, including `poppler-utils` and `tesseract-ocr-eng`. Run these commands in a Bash terminal.

```bash
git clone https://github.com/wubis/TFL_SAP_agent.git
cd TFL_SAP_agent
python3.13 -m venv ../tfl-env
source ../tfl-env/bin/activate
python -m pip install -r requirements.txt
python -m traceability.demo_app
```

Open [the local demo](http://127.0.0.1:8770), choose the fictional trial and inspect a saved proposal. Compare its highlighted passage with the shell, save a review decision and export the matrix. Stop the server with Ctrl+C. The [fictional input and saved outputs](data/demonstration/) ship with the repository. See the [demo guide](docs/demo.md) for the interactive walkthrough.

## Test the Installation

From the repository root with the environment active, install the additional test dependencies, including NumPy. The PDF fixtures assume A4 paper. The setting below applies only to this command.

```bash
python -m pip install -r requirements-experiments.txt -r requirements-hosted.txt
GS_OPTIONS=-sPAPERSIZE=a4 python -m pytest -q -rs tests
```

Allow local loopback connections for the demo and reviewer tests. Eight source-dependent cases skip by default. The tests in [test_hybrid_and_shells.py](tests/test_hybrid_and_shells.py) and [test_upload_documents.py](tests/test_upload_documents.py) document the optional source directories.

## Reproduce the Report

### Rebuild Table 4 From the Saved Evaluation

No model calls or downloads are needed after setup. This checks the saved results against the completed evaluation record, rebuilds the Markdown report in memory and prints the status and quotation coverage numerators. The denominators are 82 decisions and 76 components with reference evidence.

```bash
python - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, "benchmark")
import evaluate
record = json.loads(Path("benchmark/final-evaluation-record.json").read_text())
results = record["results"]
folder = Path("results/held-out-2026-12-02")
assert record["status"] == "completed"
assert results == json.loads((folder / "report.json").read_text())
assert evaluate.markdown(results, record["frozen_config"]).strip() == (folder / "report.md").read_text().strip()
for name in ("agent", "llm_two_pass", "llm_baseline"):
    system = results["systems"][name]
    totals = system["pooled"]["all"]
    fields = ("status_correct", "complete_components_quotation_level")
    for field in fields:
        assert totals[field] == sum(f[field] for f in system["families"].values())
    print(name, *(totals[field] for field in fields))
PY
```

Expected pairs are **73 and 38** for the agent, **74 and 32** for two passes, and **73 and 32** for one pass. This verifies the reported aggregates. Original per-component test predictions are unavailable for exact rescoring. New API runs can vary.

### Run Search and Scoring on a Real Trial

Download the [TARVA SAP](https://discovery.ucl.ac.uk/id/eprint/10092165/1/s13063-019-3973-4.pdf) to `sources/tarva_sap.pdf` after creating `sources/`. The [manifest](data/source-manifest.json) identifies the required PDF version and checksum. Use the seven prepared inputs to run keyword retrieval and score it without an API key.

```bash
mkdir -p runs
python -m traceability.retrieval --family NCT02128555 --pdf sources/tarva_sap.pdf --ocr \
  --components benchmark/development/NCT02128555/components.jsonl --top-k 10 > runs/tarva-bm25.jsonl
python benchmark/evaluate.py --partition development \
  --retrieval bm25:NCT02128555:runs/tarva-bm25.jsonl \
  --out-json runs/tarva-search.json --out-md runs/tarva-search.md
```

The top ten passages covered 7 of 11 anchors and every evidence group for 5 of 7 components in our local check. This measures retrieval. Table 5 reports the hybrid agent’s decisions.

### Run Live Assessments

For paid runs, provide `ANTHROPIC_API_KEY` through the environment and configure a provider spending limit. Never commit credentials. The full-plan workflow uses `claude-opus-5-5`. Hybrid retrieval also uses `claude-haiku-5-5` and a pinned BGE encoder. Only send documents approved for the provider. Source PDFs and generated run files stay in the ignored `sources/` and `runs/` directories.

- **Full-plan agent and both baselines.** Use the [December 2 reproduction procedure](docs/build/05-evaluation-and-release.md#reproduce-the-december-2-evaluation) in a separate clone of the original Git tag. The evaluator on main protects the completed record.
- **Hybrid workflow and Table 5.** Follow [the hybrid walkthrough](docs/hybrid-agent.md) for model setup, shell parsing, review and export. The paired development comparison in Section 4.2 comes from a separate run summarized there. Its underlying predictions are unavailable.
- **Table 3 and development analysis.** See [retrieval experiments](docs/retrieval-experiments.md), [development results by trial](results/review-2026-12-16/development-breakdown.md) and [experimental implementations](docs/v2-experiments.md).

## Data and Review

The [development](benchmark/development/) and [test](benchmark/held_out/) partitions each contain 82 components across three trials. Join each trial’s `components.jsonl` to `reference-annotations.jsonl` by `component_id`. The references contain reviewed decisions, rationales and evidence groups. See the [annotation guide](benchmark/annotation-guide.md) and [schema](schemas/traceability.schema.json).

Richa Singh reviewed the AI drafts and revised two development and 18 test statuses. The development session saw the 18 test revisions. Only TAPS-2 had no exposed answers. The [exposure record](benchmark/exposure-record.json) and [closeout](docs/closeout-2026-12-02.md) document the waiver, approvals and later reuse of these trials. The hybrid results are exploratory. Citation verification checks that words occur on a page. A reviewer must still decide whether they support the claim.

## Commands

| Task | Command | Guide |
| --- | --- | --- |
| Parse a development family's shells | `python3 -m traceability.dev_shells` | [Step 3](docs/build/03-traceability-agent.md#parse-the-development-shells) |
| Keyword retrieval | `python3 -m traceability.retrieval` | [Step 3](docs/build/03-traceability-agent.md#run-the-retrieval-baseline) |
| Hybrid retrieval | `python3 -m traceability.hybrid` | [Step 3](docs/build/03-traceability-agent.md#hybrid-retrieval) |
| Hybrid retrieval through assessment and review | `python3 -m traceability.hybrid_agent` | [Hybrid agent](docs/hybrid-agent.md) |
| Agent | `python3 -m traceability.agent` | [Step 3](docs/build/03-traceability-agent.md#run-the-agent) |
| General-purpose LLM baseline, and the two-pass LLM with `--conflict-check` | `python3 -m traceability.llm_baseline` | [Step 5](docs/build/05-evaluation-and-release.md#run-the-baselines-on-development-data) |
| Demo page. With no options it shows a fictional trial that ships with the repository | `python3 -m traceability.demo_app` | [Demo walkthrough](docs/demo.md) |
| Hosted copy of the demo, read-only or with live agent runs | `python3 -m traceability.demo_export` | [Demo walkthrough](docs/demo.md#host-a-copy) |
| Reviewer interface | `python3 -m traceability.reviewer_app` | [Step 4](docs/build/04-reviewer-interface.md#run-the-reviewer-interface) |
| Export the matrix | `python3 -m traceability.review export` | [Step 4](docs/build/04-reviewer-interface.md#run-the-reviewer-interface) |
| Score and report | `python3 benchmark/evaluate.py` | [Step 5](docs/build/05-evaluation-and-release.md#run-the-evaluation) |
| Compare runs, build the development report | `python3 benchmark/compare_runs.py`, `python3 benchmark/development_report.py` | [Evaluation report](docs/evaluation-report.md#9-reproducing-these-results) |
| Agent with the reranker, ledger variant, audit of supported answers, reviewed examples, shared whiteboard (experimental) | `python3 -m traceability.rerank`, `python3 -m traceability.ledger`, `python3 -m traceability.audit`, `python3 -m traceability.exemplars`, `python3 -m traceability.whiteboard` | [Experiments after the evaluation](docs/v2-experiments.md) |
| Retrieval experiments: chunking, hybrid fusion, rerankers | `python3 benchmark/retrieval_experiments.py` | [Retrieval experiments](docs/retrieval-experiments.md) |
| Probe the conflict check on a fictional SAP | `python3 benchmark/conflict_probe.py` | [Evaluation report](docs/evaluation-report.md#58-after-the-review-of-the-pull-request) |
| Blind check of unmatched links | `python3 benchmark/adjudication.py` | [Step 5](docs/build/05-evaluation-and-release.md#adjudicate-unmatched-links) |
| Reviewer crossover plan and effort | `python3 benchmark/crossover_plan.py`, `python3 benchmark/reviewer_effort.py` | [Step 4](docs/build/04-reviewer-interface.md#review-with-and-without-proposals) |
| Tag challenge cases, record sign-off | `python3 benchmark/challenge_tags.py`, `python3 benchmark/sign_off.py` | [Annotation guide](benchmark/annotation-guide.md#tag-challenge-cases) |
| Check the live API | `python3 benchmark/live_check.py` | [Step 5](docs/build/05-evaluation-and-release.md#check-the-live-api-first) |
| Repeat the frozen workflow | Use a separate clone of the December 2 tag | [Step 5](docs/build/05-evaluation-and-release.md#reproduce-the-december-2-evaluation) |
