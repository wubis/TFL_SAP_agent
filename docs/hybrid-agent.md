# Hybrid traceability agent

The local agent and demo can start with BM25 and BGE retrieval, then use Haiku to select evidence for Opus. The original agent, frozen evaluation and public demo deployment are unchanged.

## One-time setup

Use Python 3.12, Ghostscript, Tesseract and Poppler. Run these commands from the repository root in an activated virtual environment. The download caches a pinned BGE model on this machine. Retrieval loads it offline.

```sh
python -m pip install -r requirements-hybrid.txt
hf download BAAI/bge-base-en-v1.5 --revision a5beb1e3e68b9ab74eb54cfd186867f64f240e1a config.json model.safetensors tokenizer.json tokenizer_config.json special_tokens_map.json vocab.txt
```

The examples use the signed-in Anthropic CLI profile through `--ant`. Run `ant models list` to check access. With an Anthropic API key in the environment, omit `--ant` to use the Python SDK. Never put a key in a command, a run file or Git.

## Try the local demo

With the model already cached and the Anthropic CLI signed in, this command creates an isolated environment for the local demo.

```sh
uv run --python 3.12 --with-requirements requirements-hybrid.txt python -m traceability.demo_app --hybrid --ant --max-usd 3 --state runs/demo-hybrid
```

If you installed the dependencies in your own virtual environment, use the shorter command.

```sh
python -m traceability.demo_app --hybrid --ant --max-usd 3 --state runs/demo-hybrid
```

Open [the local demo](http://127.0.0.1:8770), select a fictional component and click **Run the agent now**. To include registered development trials, add `--sources sources` with their original PDFs in that directory. To show saved proposals, add `--runs runs/hybrid` and use the filenames below. Browsing, keyword search and replay do not call a model. Saved runs and published scores describe the system that created them.

Live runs send the component, context and up to 50 SAP passages to Anthropic for reranking, then selected passages and any requested lookups for assessment. Only use documents you are authorized to send. The shared spending limit is checked before each model call. A call already in progress can take the total over the limit.

## Parse, trace and review a registered shell

For TARVA, save the [SAP](https://discovery.ucl.ac.uk/id/eprint/10092165/1/s13063-019-3973-4.pdf) and [Word supplement](https://media.springernature.com/original/springer-static/esm/art%3A10.1186%2Fs13063-019-3973-4/MediaObjects/13063_2019_3973_MOESM1_ESM.docx) as `sources/tarva_sap.pdf` and `sources/tarva_s4.docx`. The readers verify their checksums. Use a fresh output directory for each run to keep decisions associated with the original mapping IDs.

```sh
mkdir -p runs/hybrid
run=runs/hybrid/agent-NCT02128555-run.jsonl
reviews=runs/hybrid/reviews.jsonl
python -m traceability.hybrid_agent --ant --family NCT02128555 \
  --pdf sources/tarva_sap.pdf --shell-file sources/tarva_s4.docx \
  --max-usd 3 > "$run"
python -m traceability.reviewer_app --run "$run" --reviews "$reviews" \
  --family NCT02128555 --pdf sources/tarva_sap.pdf --ocr
```

Open [the reviewer](http://127.0.0.1:8765), inspect quotations and accept, correct or reject proposals. Each action is saved. Stop the reviewer with Ctrl+C and export from the same shell.

```sh
python -m traceability.review export --run "$run" --reviews "$reviews" --format csv > runs/hybrid/matrix.csv
python -m traceability.review export --run "$run" --reviews "$reviews" --format json > runs/hybrid/matrix.json
```

The JSON export keeps each proposal separate from its reviewed assessment. Pending decisions remain pending. Run files and exports contain source text and belong under the Git-ignored `runs/` directory.

For registered ANB020-004 and APRIL PDF shells, omit `--shell-file`. For a pre-parsed inventory use `--components path/to/components.jsonl`. Use `--limit 1` for a single component. Exit code 2 indicates the budget stopped the run. Only complete mappings are emitted. Check the component count on stderr before treating a run as complete.

## What changed

1. BM25 searches the label and context. BGE embeds just the label and compares it to each passage with its section heading.
2. Reciprocal rank fusion combines up to 100 results from each ranking with equal weights and k = 60.
3. Haiku orders up to 50 candidates. The first eight go to Opus. The run records the original ranks, model usage and retrieval configuration. The score on each candidate remains its fusion score.
4. Opus can use the agent's existing lookup tools. The agent validates quotes and derives a support status. Retrieved context omits the separate whole-document conflict check.

Use `python -m traceability.hybrid_experiment` for retrieval alone. It stays offline with the cached default encoder unless a reranking model is explicitly requested. Use `python -m traceability.agent` to reproduce the original agent configuration.

## Interpretation

In one paired development run on 82 components, the retrieved-context BM25 agent matched 70 statuses and the hybrid agent matched 71. Both produced complete passage-level evidence for 51 of the 66 components with reference citations. Hybrid used 183 follow-up lookups and BM25 used 194. The run does not establish a reliable accuracy advantage. The December 2 evaluation remains the official frozen comparison.

## Hosted demo

Build the public copy with `python -m traceability.demo_export --live --hybrid --out site` in an environment with the hosted OCR dependencies. Check the export report for one fictional trial and `ocr_data: true`. Deploy only the exported folder. The host installs the extra pins from `requirements-hosted-hybrid.txt` and needs an Anthropic key with a provider spending cap.

On first use each Python process downloads a pinned tokenizer and a 110 MB quantized BGE-base ONNX model from Hugging Face and verifies both SHA-256 digests. Embedding runs in the function. Only the model files are fetched from Hugging Face. Candidate passages and agent inputs go to Anthropic. Use only documents approved for that service. Quantization may change the ordering relative to the local encoder. Cold starts and long uploads can exceed the function timeout. The hosted run shares the per-instance and per-run spending checks across Haiku and Opus. These checks do not enforce a global spending limit.
