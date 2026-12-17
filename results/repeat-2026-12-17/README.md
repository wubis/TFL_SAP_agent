# Reproducibility Repeat and Exploratory Hybrid Evaluation

The date in this directory is UTC. The calls ran locally on December 16 in New York. The [comparison](comparison.md) places the retained December 2 counts beside the repeat and hybrid runs. [components.csv](components.csv) contains one row per test component. The December 2 outputs were lost with the cloud environment on December 15. The new predictions cannot identify which individual decisions changed since then.

## Reproduce the Scores Without Model Calls

Start in the project root. Use the Python setup in the [README](../../README.md) and install Ghostscript, English Tesseract and Poppler. The reference environment used Python 3.12.7, Ghostscript 10.05.1 and Tesseract 5.5.1 on macOS. Use the complete, unmodified PDFs from each family's `sap.url` in the [manifest](../../data/source-manifest.json). The extractor checks each SHA-256. Save them as follows.

| Trial | Local file | Test components |
|---|---|---:|
| MARCH-PFIC | `sources/NCT03905330.pdf` | 41 |
| E-SEE | `sources/ISRCTN11079129.pdf` | 33 |
| TAPS-2 | `sources/NCT03975894.pdf` | 8 |

```bash
python benchmark/replay_submission.py --sources sources --out runs/restored
```

Choose a new output directory each time. Restored files contain source text. Keep them private. The script restores 15 JSONL files and checks their raw SHA-256 digests, exact inventory and one-to-one joins. It recomputes case and group scores with the project’s scoring functions and compares them to the repeat and archived CSV and JSON. A digest failure can indicate an extraction difference, including ligatures or column order. Check the PDF and tool versions before interpreting any mismatch. Do not edit digests to accommodate different text. The replay reads only archived predictions. It cannot generate a new official result.

For one model file, use the packing utility from Kareem Malhis’s [PR 15](https://github.com/wubis/TFL_SAP_agent/pull/15) at commit `e04bb89d8ea89bf7ddb1f01655e0abe5603ccde1`. That PR covered development only. Its packing method replaces passage bodies with nulls while retaining quotations, identifiers, rationales and model traces. The replay also handles BM25's top-level candidate array.

```bash
mkdir -p runs
python benchmark/predictions.py unpack results/repeat-2026-12-17/predictions/agent-NCT03905330.jsonl \
  --family NCT03905330 --pdf sources/NCT03905330.pdf > runs/agent-MARCH.jsonl
```

## Reading the Files

- [components.csv](components.csv) includes reference status and rationale, predicted status, correctness, anchors found and quoted, verified and total quotations, lookups, and full coverage at both levels. Binary flags use 1 for yes and 0 for no. Blank coverage means the reference has no evidence. BM25 columns use ten passages. Search has no support status. Join by component ID to the [reviewed references](../../benchmark/held_out/) and [packed answers](predictions/) for exact supporting quotations.
- [repeat.json](repeat.json), [repeat.md](repeat.md) and [repeat-record.json](repeat-record.json) are the tagged evaluator’s unmodified outputs for the repeat, including exposure and shell groups. They exclude hybrid. The official record in benchmark/ is unchanged.
- [scores.json](scores.json) contains the new family metrics, grouped results, run settings and successful prediction usage. [comparison.json](comparison.json) and [comparison.md](comparison.md) include historical results and total model use. [meter.json](meter.json) records each paid request without headers, prompts or responses. Calls interrupted before a prediction are charged in the meter and comparison, outside the prediction totals. [run-summaries](run-summaries/) holds the frozen CLI summaries.
- The project estimates USD per million tokens for input, cache creation, cache reads and output respectively at 4, 8, 0.2 and 20 for Opus and 0.10, 0.20, 0.01 and 0.50 for Haiku. Cache creation is deliberately conservative. These are usage estimates, not a provider invoice. A shared external transport meter reserved for concurrent requests and recorded usage without changing model payloads. The per-process CLI limit alone does not enforce a combined budget.

## Running New Inference

These commands incur charges. Configure a spending limit first. The [frozen procedure](../../docs/build/05-evaluation-and-release.md#reproduce-the-december-2-evaluation) requires a separate full Git clone of tag `evaluation-freeze-2026-12-02` at `105b3e5abb6da140975986abc823a06ad0ccd03c`. The repeat used the original protected files, OCR, no extraction cache, top-ten BM25, three workers per model CLI and one scoring invocation. The SDK used the signed-in Anthropic profile. The current references differ from the tag only in review notes. Keep the tagged configuration, roster and completion guards intact.

For hybrid, use the [local setup and pinned BGE weights](../../docs/hybrid-agent.md) and the implementation from `d2575e5a4809b06aba8a8f8ec894c0df59c1aec5` included here. From the project root with API access and the three verified files above, choose an unused private output folder.

```bash
set -eu
mkdir -p runs
mkdir runs/fresh-hybrid
for id in NCT03905330 ISRCTN11079129 NCT03975894; do
  python -m traceability.hybrid_agent --family "$id" --pdf "sources/$id.pdf" \
    --components "benchmark/held_out/$id/components.jsonl" --max-usd 8 \
    > "runs/fresh-hybrid/$id.jsonl"
done
```

The example limit is per process and soft. The submitted run used a shared budget. Confirm 41, 33 and 8 completed records before comparing. A fresh stochastic run can differ. The hybrid configuration uses the local BGE encoder, reciprocal rank fusion, Haiku ranking and Opus at medium effort, with no full-document conflict pass. These trials were already examined. Do not add hybrid to the frozen scorer or use the test references to design changes.
