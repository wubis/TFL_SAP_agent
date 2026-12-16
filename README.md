# TFL to SAP Traceability Agent

[Project overview](docs/project-overview.md) · [Source manifest](data/README.md) · [Benchmark](benchmark/README.md) · [Retrieval baseline](docs/build/03-traceability-agent.md#run-the-retrieval-baseline)

Given a statistical analysis plan (SAP) and the table, figure, and listing (TFL) shells written for it, this project links each shell component to the SAP passages that support it, assigns a support status with a rationale, and lets a reviewer accept, correct, or reject each link and export a traceability matrix.

## Run the hybrid agent

The [hybrid agent walkthrough](docs/hybrid-agent.md) covers model setup, local live runs, shell parsing, reviewer decisions and matrix export. It combines contextual BM25 with label-only BGE, then uses Haiku to rerank evidence for Opus. The local demo supports `--hybrid --ant` with a signed-in Anthropic CLI. The frozen evaluation below describes the original systems.

## Set up

Python 3.10 or later, Ghostscript, Tesseract, and Poppler.

```sh
pip install -r requirements.txt
python3 -m pytest tests
```

The source documents are not stored here. Download each from the link in the [source manifest](data/source-manifest.json). Every command checks the file against the manifest's checksum. Model-backed commands read `ANTHROPIC_API_KEY` from the environment.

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
| Freeze before the held-out run | `python3 benchmark/freeze_config.py` | [Step 5](docs/build/05-evaluation-and-release.md#freeze-and-run-the-held-out-evaluation) |

## Current development results

On the 82 development components, three runs each, with the references as they are on main: the agent had 75, 74, and 74 support statuses correct, a two-pass LLM 74, 74, and 74, and a general-purpose LLM reading the same SAP once 71, 70, and 71. The two-pass LLM is the general-purpose LLM followed by the agent's second call, which checks an answer for a conflict with the SAP. That second call accounts for the gain, and it comes from one trial, ANB020-004. The agent's own loop adds about a third of a component over the two-pass LLM, at about 1.4 times the cost. Keyword search found 81 of 120 reference passages, the LLM systems 99 to 104, and the agent 106 or 107. Details are in [section 5.8 of the evaluation report](docs/evaluation-report.md#58-after-the-review-of-the-pull-request).

A benchmark revision is proposed separately: an amended annotation guide, two display conventions, and seven changed references, after rulings the project received on November 29, 2026. With it the same code gives 77, 77, 77 for the agent, 76, 78, 76 for the two-pass LLM, and 73, 73, 72 for the general-purpose LLM ([section 5.9](docs/evaluation-report.md#59-the-same-code-with-the-benchmark-revision)). The revision awaits a teammate's approval, item by item, in [the sign-off request](benchmark/development/sign-off-request-2026-11-29.md). The held-out references still follow the earlier guide and have to be rechecked by someone who is not tuning the agent.

Richa Singh reviewed the reference answers on December 1, 2026 and signed off the three development families. The team confirmed her annotations as the ground truth. Against them, in three new runs each, the agent has 77, 77, 76 of 82 statuses correct, the two-pass LLM 78, 77, 75, and the general-purpose LLM 74, 74, 73 ([section 5.10](docs/evaluation-report.md#510-after-the-human-review-of-the-references)). Her eighteen held-out changes were applied before the frozen evaluation, under the waiver and later confirmation recorded in [the closeout](docs/closeout-2026-12-02.md). Her file was read in the session that develops the agent, so `benchmark/exposure-record.json` names those eighteen components, the systems are frozen, and the held-out report gives every measure for them apart from the rest. Most of the other 64 held-out components share trials with the exposed ones. They are reported as components whose answers were not directly exposed, and they are not an independent held-out set.

These numbers come from tuning on the same components. There is one recorded official held-out evaluation, run on December 2, 2026: of 82 held-out components the agent has 73 statuses correct, the two-pass LLM 74, and the general-purpose LLM 73, and every quotation of every system was found on the page it cites. One run of each system does not rank them and does not show them equivalent, and a quotation found on its page is not thereby shown to carry the claim. The second call's gain on development did not carry over in full. The session that develops the systems ran the evaluation on frozen code, after the team lifted the rule that kept it out of the held-out references ([results](results/held-out-2026-12-02/report.md), [how it was run](docs/evaluation-report.md#8-held-out-evaluation)).

The [presentation closeout](docs/closeout-2026-12-02.md) records Justin's confirmation of the human approvals, the published freeze tag, the extraction-dependent TAPS-2 diagnostic and separate sensitivity analysis, and the decision to defer reviewer-time measurement and citation adjudication. The original frozen results remain unchanged.

## Documents

[Terminology guide](benchmark/terminology.md) · [Annotation guide](benchmark/annotation-guide.md) · [Evaluation report (draft)](docs/evaluation-report.md) · [Known limitations](docs/limitations.md) · [Retrieval experiments](docs/retrieval-experiments.md) · [Experiments after the evaluation](docs/v2-experiments.md) · [Demo walkthrough](docs/demo.md) · [Agent framework decision](docs/decisions/agent-framework.md)

## Rules that hold everywhere

- Reference annotations are used only for scoring. No retrieval index, prompt, or example reads them.
- Held-out families are not opened during development. The final evaluation runs once under a frozen configuration.
- Every quotation is checked against the SAP text it cites. A passing check shows the words exist there. It does not show the passage applies.
- No patient-level data and no populated results are stored here.
