# Evaluation and Release

[Project overview](../project-overview.md) · [Previous step](04-reviewer-interface.md)

**Input** — The frozen family split, reviewed reference set, working agent, and reviewer interface.

## Run the baselines on development data

**Keyword search.** The BM25 retrieval in [Step 3](03-traceability-agent.md#run-the-retrieval-baseline) is the keyword baseline. Score it with `benchmark/score_development_retrieval.py`. It ranks passages and assigns no status.

**General-purpose LLM.** `traceability.llm_baseline` makes one model call per component. The model gets the same selected SAP pages the agent indexes, as one document with page markers, plus the component and any display conventions. It has no retrieval step, no quote check before its answer is accepted, and no retry. Install `anthropic` and set `ANTHROPIC_API_KEY`.

```sh
python3 -m traceability.llm_baseline \
  --family NCT03469934 --pdf /path/to/SAP_001.pdf --ocr \
  --components benchmark/development/NCT03469934/components.jsonl \
  --log runs/baseline-log.jsonl --summary runs/baseline-summary.json > runs/baseline-run.jsonl

python3 benchmark/score_development_mappings.py \
  --family NCT03469934 --run runs/baseline-run.jsonl
```

Use `--limit 3` for a trial run before a full one. The SAP text sits in a cached system block, so calls after the first reuse it. `--log` records the model, full prompt, output, and token usage per call.

After each answer the command checks every quotation against the cited page and writes the result to the summary: verified on the cited page, found on another page, or not found. Quotations that fail stay in the record, flagged, so unsupported links can be counted. A verified quotation is placed in the agent's own passage window for that page, so the mapping scorer applies the same match rule to both systems. An answer that breaks the record rules, such as `supported` with no quotation, is recorded as `needs_review` and counted under `answers_rejected_by_record_rules`. The output is a run file, so the reviewer interface opens it as well.

Two differences from the agent's assessor matter when comparing. The baseline reads the whole SAP, so its instructions let it answer `not_found_in_supplied_sap` when it finds no supporting passage. The assessor sees only retrieved candidates and is told to keep that status for display conventions. The baseline also uses the same model and effort defaults as the assessor unless `--model` or `--effort` says otherwise. Record both settings with any reported comparison.

The baseline's parsing, citation checks, and run-file output are covered by tests with a stand-in client, and the citation check was exercised on the real ANB020-004 SAP text, including a scanned page. It has yet to run against the API, so there are no baseline results.

## Check the live API first

Before any model-backed evaluation run, make a few real calls and check what comes back. Set `ANTHROPIC_API_KEY` and a spending cap.

```sh
python3 benchmark/live_check.py --family NCT03469934 --pdf /path/to/SAP_001.pdf --ocr --limit 3 --max-usd 2
```

It runs the agent, the LLM baseline, and the assessor on the first components of a development family and prints one line per check: the commands finish, there is a valid record per component, settings are recorded, the requested model served every call, every cited quotation is in the passage it cites, and prompts and token usage are logged. It has not been run yet.

## Run the evaluation

`benchmark/evaluate.py` scores every system's saved runs for one partition and writes a JSON file and a Markdown report with pooled, per-shell-type, and per-family results.

```sh
python3 benchmark/evaluate.py --partition development \
  --retrieval bm25:NCT03469934:runs/bm25-NCT03469934.jsonl \
  --run agent:NCT03469934:runs/agent-NCT03469934.jsonl \
  --run llm-baseline:NCT03469934:runs/baseline-NCT03469934.jsonl \
  --out-json runs/evaluation.json --out-md runs/evaluation.md
```

Every run command writes its settings and a fingerprint of the protected code beside its results, and the report lists them.

### Adjudicate unmatched links

```sh
python3 benchmark/adjudication.py export --partition development \
  --run agent:NCT03469934:runs/agent-NCT03469934.jsonl \
  --run llm_baseline:NCT03469934:runs/baseline-NCT03469934.jsonl \
  --items runs/adjudication-items.csv --key runs/adjudication-key.json

python3 benchmark/adjudication.py apply --items runs/adjudication-items.csv --key runs/adjudication-key.json
```

Give the adjudicator the items file only. They built none of the systems and do not see which system proposed a link. They rule equivalent, unsupported, or unsure, with a reason. A second person rules on unsure rows. Run this on development runs first, then once on held-out runs after the freeze.

### Reviewer effort

`benchmark/reviewer_effort.py --run <run> --reviews <reviews>` summarizes a review session: decisions by action, corrections to proposals, status changes, links added and removed, and minutes per component, split by condition when a [crossover plan](04-reviewer-interface.md#review-with-and-without-proposals) was used. `benchmark/coverage_report.py` counts what the development records cover.

<a id="freeze-and-run-the-held-out-evaluation"></a>

### Reproduce the December 2 Evaluation

To verify the published summary without model calls, use the [README](../../README.md#rebuild-table-4-from-the-saved-evaluation) on main. The commands below instead generate fresh predictions in a separate clone. They may incur substantial API charges. Set a provider spending limit and use an authorized Anthropic account with access to `claude-opus-5-5`. Supply `ANTHROPIC_API_KEY` through the environment. Model service changes, sampling and PDF extraction differences may affect the scores.

Use Bash, the Python environment from the README and a full Git clone. The evaluator checks Git history, the tag and protected file fingerprints. A source ZIP lacks this history. Leave the original record and tagged configuration untouched. From the parent directory of the project, run

```bash
git clone --branch evaluation-freeze-2026-12-02 https://github.com/wubis/TFL_SAP_agent.git tfl-reproduction
cd tfl-reproduction
python -m pip install -r requirements.txt
mkdir -p sources runs
```

Download the complete SAP PDFs linked under each trial's `sap.url` in the [manifest](../../data/source-manifest.json). Save the original files as `sources/NCT03905330.pdf`, `sources/ISRCTN11079129.pdf` and `sources/NCT03975894.pdf`. Do not extract pages or reprint the PDFs. Check all three before starting any paid requests.

```bash
python - <<'PY'
from pathlib import Path
import hashlib, json
for trial in json.loads(Path("data/source-manifest.json").read_text())["families"]:
    if trial["partition"] == "held_out":
        path = Path("sources") / (trial["family_id"] + ".pdf")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == trial["sap"]["source_pdf_sha256"], path
        print(path, "verified")
PY
```

Run the next block once in that clone. Each system uses the same component inventory, original PDF and OCR setting. The logs and outputs may contain source text. Keep them local. If a system fails before scoring, resolve the error and resume only the missing runs before calling the evaluator.

```bash
(
  set -euo pipefail
  : "${ANTHROPIC_API_KEY:?Set ANTHROPIC_API_KEY in the environment}"
  score=()
  for id in NCT03905330 ISRCTN11079129 NCT03975894; do
    pdf="sources/$id.pdf"
    inputs=(--family "$id" --pdf "$pdf" --ocr --components "benchmark/held_out/$id/components.jsonl")
    python -m traceability.retrieval "${inputs[@]}" --top-k 10 > "runs/search-$id.jsonl"
    score+=(--pdf "$id:$pdf" --retrieval "keyword_search:$id:runs/search-$id.jsonl")
    for system in agent llm_baseline llm_two_pass; do
      case "$system" in
        agent) command_args=(traceability.agent --context full) ;;
        llm_baseline) command_args=(traceability.llm_baseline) ;;
        llm_two_pass) command_args=(traceability.llm_baseline --conflict-check) ;;
      esac
      prefix="runs/$system-$id"
      python -m "${command_args[@]}" "${inputs[@]}" --model claude-opus-5-5 --effort medium \
        --summary "$prefix-summary.json" --log "$prefix-log.jsonl" > "$prefix.jsonl"
      score+=(--run "$system:$id:$prefix.jsonl")
    done
  done
  python benchmark/evaluate.py --partition held_out \
    --frozen-config benchmark/frozen-config-2026-12-02.json "${score[@]}" \
    --out-json runs/held-out.json --out-md runs/held-out.md
)
```

The scorer writes a local completion record and refuses a second evaluation in the same checkout. Compare `runs/held-out.md` with the [published results on main](https://github.com/wubis/TFL_SAP_agent/blob/main/results/held-out-2026-12-02/report.md). Keep the two results distinct.

Before any held-out reference is opened, the runner checks all of the following and lists every problem it finds:

- The frozen file is `benchmark/frozen-config-<date>.json` in this repository, committed, and never edited since it was first committed.
- The protected files have the same content as at the freeze, with no uncommitted change, and the current commit is tagged. Protected files are the `traceability` package, the schema, every script and record under `benchmark` including the reference annotations, the manifest, and `requirements.txt`. Documentation is not protected.
- Every held-out family's annotations are signed off by someone other than the annotator.
- Runs were given for exactly the systems the frozen file names, one per held-out family.
- Each run file's recorded model, effort, limits, retrieval, OCR setting, and code fingerprint equal the frozen ones, the run was not limited to a subset, and no call is recorded as served by another model. In the run of December 2 a record that named no served model was not refused. The runner now refuses a run that records no served model.
- Each run's component IDs are exactly those of the family's inventory. The run of December 2 compared IDs only. The runner now also refuses a component record that differs from the inventory's under the same ID.
- A SAP PDF was supplied for every family, and the output paths can be written.

It then writes `benchmark/final-evaluation-record.json` with status `started`, opens the references, and updates the record to `completed` with the full results, or to `failed after references were opened`. In either case it will not run again while the record exists, and a rerun is a team decision. The record is a file in the checkout, so it marks one recorded official evaluation. Nothing outside the checkout enforces a single run. A failure message names no held-out component.

With `--pdf`, quotations are checked against the SAP page text, and passage text is rebuilt from the SAP, so nothing a run file or a reviewer's saved passage claims is taken on trust. `benchmark/score_development_mappings.py` takes the same option. Held-out links can be exported for adjudication only after the record shows `completed`.

These checks guard against mistakes. They cannot stop someone who edits the checks themselves, so the tagged commit and the record are the audit trail.

The current development results, and what is still unmeasured, are in the [evaluation report draft](../evaluation-report.md). Limits are in [known limitations](../limitations.md). The [demo walkthrough](../demo.md) traces one component through review and export.

## What to build

1. Build a reproducible evaluation runner. Freeze the agent configuration and scoring rules after development. Run keyword search and a general-purpose LLM as baselines using the same source materials and equivalent inputs for each comparison.
2. Evaluate component identification separately, then measure retrieval on reference components and run the full parsing-to-linking workflow. Accept equivalent valid spans and track whether all required passages were found. Report results separately for tables, figures, and listings.
3. Report retrieval recall at k, link precision and recall, complete multi-passage support, citation accuracy, support-status accuracy, unsupported-link rate, and correct abstention. Use the challenge cases to explain where the agent confuses analysis contexts, misses exceptions, or mishandles conventions.
4. Measure reviewer time, corrections, and unsupported links remaining after review. Record the review conditions and sample sizes so the comparison can be interpreted.
5. Package the prototype, schema, example matrix, annotated benchmark and guides, partition manifest, permitted source documents or provenance, pinned dependencies, run instructions, and evaluation report. Prepare a demo that traces one component through evidence inspection, a review action, and export.

## Done when

A teammate can reproduce the held-out runs and generate an example export from the documented commands. The final report includes baseline comparisons, results by shell type, reviewer effort, failure examples, and known limitations.
