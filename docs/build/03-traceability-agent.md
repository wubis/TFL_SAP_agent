# Traceability Agent

[Project overview](../project-overview.md) · [Previous step](02-benchmark-and-schema.md) · [Next step](04-reviewer-interface.md)

**Input** — A matched shell and SAP version, the shared schema, and development examples.

## Run the retrieval baseline

The current CLI takes existing component records. It checks the shell and SAP pairing against the frozen manifest, verifies the PDF checksum, and indexes only the selected SAP pages. Candidate results carry the SAP version, page, original PDF page, detected section heading when available, and BM25 score. Reference annotations are read by the scoring script.

Run from the repository root with Python 3.10+, `jsonschema`, and Ghostscript. Use the unchanged PDF linked in the [source manifest](../../data/source-manifest.json). The optional `--ocr` flag requires Tesseract and runs OCR on SAP pages without usable text. Each candidate identifies its extraction method. Check OCR-derived quotations against the page image when characters or layout affect the interpretation.

```sh
python3 -m traceability.retrieval \
  --family NCT03469934 \
  --pdf /path/to/SAP_001.pdf \
  --components benchmark/development/NCT03469934/components.jsonl \
  --top-k 10 --ocr > /tmp/traceability-retrieval.jsonl

python3 benchmark/score_development_retrieval.py \
  --family NCT03469934 \
  --results /tmp/traceability-retrieval.jsonl
```

In the ANB020-004 development run, OCR retrieved the scanned treatment-label rule in the top two candidates for all four authentic treatment headers and legend entries. Across the full sample at ten candidates, OCR hit 66 of 95 citation anchor occurrences and covered every evidence group for 24 of 49 components with citations. The text-only run hit 65 anchors and covered every group for 27 components. The OCR candidates can displace text-layer evidence at a fixed cutoff.

## Produce validated mappings

Pass the retrieved candidates to the mapping command. An optional JSONL file lets a reviewer supply contextual judgments. Each line contains `component_id`, `status`, `rationale`, and optional `open_questions`, `convention_ids`, and `evidence`. Each evidence selection identifies a candidate by `passage_id` and gives its exact `quote`. The command checks that the quotation occurs in the selected candidate, carries over the source location and extraction method, and validates every mapping against the shared schema. Components without a judgment are marked `needs_review` with empty evidence.

```sh
python3 -m traceability.mapping \
  --results /tmp/traceability-retrieval.jsonl \
  --assessments /path/to/assessments.jsonl > /tmp/traceability-mappings.jsonl
```

Use a result file produced by the retrieval command with the selected SAP. The mapping command checks consistency with that file. The assessor supplies the contextual support judgment.

## Run from the source shell

The one-command pipeline parses the registered [FEV1 Markdown challenge](../../data/shells/anb020-004-fev1-challenge.md), verifies its checksum and paired SAP, and returns one JSON record per component with its candidates and validated mapping. It reads the source shell and SAP directly. Its optional `--assessments` file has the same format as the mapping command above.

```sh
python3 -m traceability.shell_pipeline \
  --pdf /path/to/SAP_001.pdf --ocr > /tmp/traceability-shell-run.jsonl
```

The Markdown reader supports the constructed shell's registered version. It uses the table and note positions to preserve the existing inventory IDs. It keeps both trial arms in context for dummy treatment labels until the SAP evidence resolves each label.

For the authentic table, figure, and listing, pass `--pdf-shells`. The reader uses Poppler `pdftotext -layout` for table and listing columns, and Ghostscript and Tesseract for the figure page. Use `--pdftotext /path/to/pdftotext` when Poppler is outside `PATH`. `--ocr` also enables OCR on scanned SAP evidence pages.

```sh
python3 -m traceability.shell_pipeline \
  --pdf /path/to/SAP_001.pdf --pdf-shells --ocr > /tmp/traceability-pdf-run.jsonl
```

The PDF readers are tied to the three registered ANB020-004 layouts and check the original bundle checksum. All 57 authentic components matched the benchmark by ID, type, and normalized label in the development run. The figure reader normalizes visible OCR errors in `±95% CI` and the ANB020 name. The plotted dummy data are excluded. Context comes from the registered layout and nearby shell labels.

## Connect an automated assessor

Supply a command that reads one JSON request from standard input and writes a single assessment object to standard output. Put the command and its arguments last. Use `--assessor-timeout` to bound each call. The pipeline accepts either the assessor command or the file of reviewer judgments.

```sh
python3 -m traceability.shell_pipeline \
  --pdf /path/to/SAP_001.pdf --ocr \
  --assessor-timeout 60 --assessor /path/to/assessor-command
```

The request contains `instructions`, the shell component's `kind`, `label`, and `context` under `component`, the `sap_version`, a `constructed_shell` flag, `candidates` with their extraction metadata, and the `display_conventions` whose recorded scope covers the shell. The command gets the candidate evidence and receives no reference labels from the pipeline. Account for the source text the command receives when choosing where it runs.

The response uses the same assessment fields as the reviewer file, with the component ID assigned by the pipeline. The pipeline checks quotations against retrieved passages, attaches page and section metadata, and validates the status and evidence structure. A timeout, invalid response, or failed citation stops the run before mapping output. A valid response can still require human review for contextual applicability. The adapter has been exercised with a deterministic smoke-test command. Model-backed accuracy is unmeasured.

## Parse the development shells

`traceability.dev_shells` reads the registered authentic shells of each development family and prints component records. ANB020-004 uses the existing PDF readers. APRIL's Appendix Table 3 is read from the SAP PDF. TARVA's Table S4 is read from the supplement, passed with `--shell-file`.

```sh
python3 -m traceability.dev_shells --family ISRCTN12368131 --pdf /path/to/april-sap.pdf > runs/april-components.jsonl

python3 -m traceability.dev_shells --family NCT02128555 --pdf /path/to/tarva-sap.pdf \
  --shell-file /path/to/13063_2019_3973_MOESM1_ESM.docx > runs/tarva-components.jsonl
```

Both new readers reproduce their benchmark inventories exactly: 11 of 11 APRIL components and 7 of 7 TARVA components match on ID, kind, label, and context. Each reader is tied to its registered layout and the slice the manifest selects. Set `TRACEABILITY_SOURCES` to a folder holding the original files to run the reader tests.

## Run the agent

`traceability.agent` is the tool-using agent. Code retrieves the first candidates with BM25. With `--context auto`, the default, the whole SAP text is also sent with every call and cached when it is at most 600,000 characters, and the candidates are pointers into it. The model may use three lookups, `search_sap`, `read_section`, and `read_page`, and finishes with `submit_assessment`.

The model does not choose the status. It records two findings from `traceability/rubric.py`: whether the label's own claim is established, and whether the SAP provides for the item the claim applies to. `derive_status` turns the pair into one of the four statuses, so the same findings always give the same status. Code locates every quotation on the page it cites and enforces the limits: 6 lookups and 2 submission attempts per component by default. When a limit is reached without a verifiable answer, the component is recorded as `needs_review` with an open question, so the loop always ends with a record.

After an answer of supported or partially supported, a second call lists each value the label states and what the SAP prescribes for it. A difference counts only when the value is in the component's own label and the SAP quotation is located on its page. The status then becomes `needs_review` with the conflict recorded. `--no-conflict-check` skips this call, and `--context retrieved` runs the earlier design in which the model sees only retrieved passages.

```sh
python3 -m traceability.agent --family NCT03469934 --pdf /path/to/SAP_001.pdf --ocr \
  --components runs/anb-components.jsonl \
  --log runs/agent-log.jsonl --summary runs/agent-summary.json > runs/agent-run.jsonl
```

Use `--limit 3` for a trial run, `--workers 6` to process components in parallel after the first one has warmed the cache, and `--max-usd` to stop starting components once estimated spend reaches a cap. Components already running finish and are written, so the cap can be passed by at most the number of workers. Set `TRACEABILITY_SAP_CACHE` to a folder to reuse extracted page text between development runs. A run records that the cache was on, and the held-out evaluation refuses such a run. The output is a run file with the passages the model saw, the validated mapping, a trace of its lookups, and the run's settings with a fingerprint of the code that produced it, so the reviewer interface and the scorers read it directly.

The agent may answer `not_found_in_supplied_sap` after a documented search. From retrieved passages, a not-found answer given before any lookup is sent back once with a request to search. If the model submits it again without a lookup, or no lookups are allowed, it is accepted and the rationale lists only the first retrieval. Code writes the list of searches into the rationale. A component that rests only on a display convention takes the same status with the convention ID and no SAP passage. The assessor command and the LLM baseline follow the same rule, and each names the search behind a not-found answer. In whole-SAP context the documented search is the reading of the whole plan, and a lookup is not required first. Its loop, limits, quotation checks, and conflict check are covered by tests with a stand-in client. It has run against the API on all three development families; results are in the [evaluation report](../evaluation-report.md#56-second-round-of-changes-measured-on-all-82-components).

## Hybrid retrieval

`traceability.hybrid` combines the BM25 ranking with an embedding ranking by reciprocal rank fusion and writes results in the same shape as the BM25 command, so the same scorers compare the two. Pass a local model with `--embedder`: `fastembed:BAAI/bge-small-en-v1.5` for a small general model (needs `fastembed`), or `medcpt:ncbi` for MedCPT's query and article encoders (needs `torch` and `transformers`).

```sh
python3 -m traceability.hybrid --family NCT03469934 --pdf /path/to/SAP_001.pdf \
  --components benchmark/development/NCT03469934/components.jsonl \
  --embedder fastembed:BAAI/bge-small-en-v1.5 --top-k 10 > runs/hybrid-NCT03469934.jsonl
```

On the three development families, text layer only, BM25 at ten candidates found 83 of 120 citation anchors and covered every evidence group for 39 of 66 components. The hybrid with the small general model found 78 and 35, and with MedCPT 69 and 29. BM25 stays the agent's retrieval. The full table is in the [evaluation report](../evaluation-report.md).

### Claude assessor

`traceability.claude_assessor` is an assessor command backed by the Anthropic API. Install the `anthropic` package and set `ANTHROPIC_API_KEY` in the environment. It sends the pipeline's instructions as the system prompt and the component, candidates, and conventions as the user message, and asks for a schema-constrained answer. Before answering it checks every quotation against the candidate text and the status rules the pipeline enforces. On a failed check it retries with the failures named, up to `--attempts` calls (default 2), then returns `needs_review` with empty evidence so the run continues and a reviewer takes the component.

```sh
python3 -m traceability.shell_pipeline \
  --pdf /path/to/SAP_001.pdf --pdf-shells --ocr --assessor-timeout 300 \
  --assessor python3 -m traceability.claude_assessor --log runs/assessor-log.jsonl > runs/pdf-run.jsonl
```

`--model` (or `TRACEABILITY_MODEL`) and `--effort` select the model and effort. `--log` appends the requested and served model, the full prompt, the raw output, check failures, and token usage for every call. Keep that file with any reported result. The command's logic is covered by tests with a stand-in client. It has yet to run against the API, so its accuracy is unmeasured.

## Score mappings on development data

The mapping scorer compares a run file with a development family's reference annotations. It reports status accuracy and a status confusion table, link precision and anchor recall, complete evidence-group coverage, and abstention, overall and by shell type. Pass `--reviews` to score the assessments that stand after reviewer decisions.

```sh
python3 benchmark/score_development_mappings.py \
  --family NCT03469934 --run runs/pdf-run.jsonl
```

A run file is the shell pipeline's output. For a family without a shell parser, build one from the component inventory, the retrieval results, and the mapping output.

```sh
python3 -m traceability.review bundle \
  --components benchmark/development/NCT03469934/components.jsonl \
  --results /tmp/traceability-retrieval.jsonl \
  --mappings /tmp/traceability-mappings.jsonl > runs/family-run.jsonl
```

Link precision is a passage-level proxy. A link matches when it cites the reference page and its candidate passage contains the reference anchor. An unmatched link can still be an equivalent valid span and needs a human check before it is counted as unsupported. The scorer reads development references only.

## What to build

1. Build document parsers. Extract TFL components with stable IDs, source locations, and context from nearby titles, labels, and notes. Split each SAP into retrievable passages while preserving its document version, section, and page. Verify the input pairing against the manifest.
2. Build retrieval within the paired SAP. Start with BM25. On development cases, compare it with hybrid keyword and embedding retrieval. Query using the component label and context, and follow references to definitions, conventions, and endpoint-specific methods when needed.
3. Add an evidence checker. Verify applicability by population, endpoint, visit, treatment group, and method where relevant. Gather additional passages when a component depends on several sections, check for exceptions, and validate quoted text and locations against the parsed source.
4. Connect parsing, retrieval, and checking in one agent. Return one schema-validated mapping per component with its rationale, support status, and any unresolved questions. Preserve partial support and ambiguity, and record approved display conventions without attaching a fabricated SAP citation. Expose retrieval for a supplied reference component so evaluation can isolate it from parsing.

## Done when

One development family runs from source files to validated mappings, with examples of multi-passage support and abstention. Before held-out evaluation, the workflow runs on all three shell types using development inputs.
