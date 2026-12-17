# Development runs of December 17, 2026, with per-component predictions

Three new runs each of the general-purpose LLM in one pass, the two-pass LLM, and the traceability agent on the three development trials, made to put per-component predictions in the repository. The run files of the December 1 report were lost with the machine that held them, and that report keeps only totals. These are new runs of the same frozen systems, so their totals differ a little from December 1. They replace no published figure. The held-out trials were not run.

## Result

Statuses correct of 82, and evidence measures, by run:

| System | Statuses correct | Reference passages found, of 121 | Complete evidence, of 66 | Quotations not verified |
| --- | --- | --- | --- | --- |
| General-purpose LLM, one pass | 73, 73, 73 | 107, 104, 107 | 55, 53, 56 | 1, 0, 0 |
| Two-pass LLM | 77, 77, 77 | 109, 109, 108 | 56, 56, 56 | 0, 0, 0 |
| Traceability agent | 77, 74, 75 | 109, 108, 108 | 56, 55, 55 | 0, 0, 0 |

The December 1 report has 74, 74, 73 for one pass, 78, 77, 75 for two passes, and 77, 77, 76 for the agent. In these runs the agent averages 75.3 and the two-pass LLM 77.0. Three runs of one system on the same 82 labels are repeats, and components of one trial are not independent.

## Files

- `predictions/runN/SYSTEM-FAMILY.jsonl`: one line per component with the component, the status, the two findings, the rationale, the open questions, each quotation with its page and passage ID, the trace, and the run settings. The text of the SAP passages is blanked, because the redistribution status of most SAPs is unverified.
- `components.csv`: one row per run, system, and component with the reference status, the status given, whether it is right, and the evidence counts.
- `runN-comparison.md` and `.json`: the three systems of run N scored and compared component by component by `benchmark/compare_runs.py`, with the SAP PDFs supplied.
- `run-summaries/`: settings, statuses, calls, token usage, and estimated cost of each run.

## Scoring a run again

`benchmark/predictions.py unpack` puts the passage text back from the original SAP PDF and writes the run file as it was. Every scorer then reads it.

```
python3 benchmark/predictions.py unpack results/development-2026-12-17/predictions/run1/agent-NCT03469934.jsonl \
  --family NCT03469934 --pdf SAP_001.pdf > agent-run.jsonl
python3 benchmark/compare_runs.py --run agent:NCT03469934:agent-run.jsonl --pdf NCT03469934:SAP_001.pdf
```

Source links and checksums of the PDFs are in `data/source-manifest.json`. Unpacking was checked on every file here: each restored run file is equal to the original byte for byte, and the restored files of run 2 give the committed comparison again without a difference. It needs Ghostscript and Tesseract as the runs used them (Ghostscript 10.02.1, Tesseract 5.3.4).

## Settings

`claude-opus-5-5` at effort medium, OCR on. Agent: whole-SAP context, conflict check on, scanned-page images off, 8 first candidates, 6 lookups, 2 submissions. These are the settings of the December 1 report. `python3 benchmark/exposure.py` reports the system files as frozen on December 1 at both commits used. The one-pass and agent runs were made at commit `d2575e5`. Their settings record uncommitted changes because `benchmark/predictions.py` was being written in the same checkout. No system file was changed. The two-pass runs were made at commit `e10c38d` of the branch `claude/commitment-check`, which adds a module beside the systems and changes none of them.

Estimated cost: $6.55 for the one-pass runs, $12.25 for the two-pass runs, and $18.50 for the agent runs.
