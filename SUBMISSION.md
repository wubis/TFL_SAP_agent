# TFL to SAP Traceability Agent

**Justin Wang, Kareem Malhis and Richa Singh**
Agents for Bioinformatics, December 2026

## Submission Checklist

| Requirement | What to open | How to check it |
|---|---|---|
| 1. Final report | [PDF](TFL_SAP_Final_Report.pdf) or [Word](TFL_SAP_Final_Report.docx) | Seven pages cover the task, methods, data, findings, failure analysis, limitations and contributions. |
| 2. Data and reviewed labels | [Manifest](data/source-manifest.json), [development](benchmark/development/), [test](benchmark/held_out/) | Join the two JSONL files in each trial by component ID. Each split has 82 cases. The manifest records URLs, checksums, document versions and Richa Singh’s approvals. |
| 3. Working agent | [Quick start](README.md), [code](traceability/), [schemas](schemas/), [fictional example](data/demonstration/) | Start the local demo without credentials. The browser supports review, correction and matrix export. See agent.py for lookup tools and prompts, conflicts.py for the second check, and hybrid_agent.py and hybrid_experiment.py for hybrid retrieval. |
| 4. Evaluation | [Official results](results/held-out-2026-12-02/report.md), [comparison](results/repeat-2026-12-17/comparison.md), [82 cases](results/repeat-2026-12-17/components.csv), [analysis](results/repeat-2026-12-17/analysis.md) | December 17 includes four model decisions and one keyword ranking per case. [Packed predictions](results/repeat-2026-12-17/predictions/) retain evidence quotations and rationales. The [replay guide](results/repeat-2026-12-17/README.md) explains how to recover the complete passages without model calls. |
| 5. Installation, tests and reproduction | [README](README.md) | Lists dependencies, API requirements, tests, offline replay and separate instructions for fresh inference. |

## Evaluation Provenance

The [original result](results/held-out-2026-12-02/report.md) remains the official evaluation. Its individual predictions were lost. The repeat generated new answers with the same tagged code, model, effort and references. The separate hybrid evaluation uses trials examined previously. Neither result is an independent validation on new trials. The original aggregate counts cannot identify which individual predictions changed.

The PDFs are linked because permission to redistribute all source documents has not been established. No participant-level results, API credentials, raw prompt logs or full SAP passage banks are included. The archive includes SHA256SUMS for file integrity.
