# TFL to SAP Traceability Agent

## Project goal

Given a table, figure, or listing (TFL) shell and its corresponding statistical analysis plan (SAP), help a reviewer find and verify the SAP passages that support each shell component. A reviewer can inspect the evidence, correct a proposed mapping, and export the resulting traceability matrix.

## Scope

- Use 6–8 matched document families from two-arm trials. Cover continuous-outcome summary tables, mean-by-visit figures, and simple subject-level endpoint listings.
- Trace titles, population labels, table rows and columns, figure axes, legends and error-bar definitions, listing columns and selection notes, and analysis footnotes. Carry population, endpoint, visit, treatment group, and surrounding labels into each mapping as applicable.
- Work with reporting specifications in unpopulated shells. The project excludes patient-level analysis, shell generation as a product feature, judging statistical method appropriateness, protocol auditing, and SAP amendment tracking. Constructed shells are permitted benchmark fixtures and carry that provenance label.

## Evidence and review rules

- A trial, its SAP versions, shells, and constructed variants belong to one partition. Freeze the development and held-out split before agent development. Keep reference annotations outside the materials available to the agent in every run.
- Evidence must apply to the component's analysis context. Several passages may be required, such as a population definition and the endpoint method that applies it. Record exact quotations with SAP version, section, and page. Check endpoint-specific exceptions and accept equivalent valid passages during scoring.
- Use four statuses. **Supported** means the evidence covers the applicable specification. **Partially supported** means some evidence applies and a required element is missing. **Not found in the supplied SAP** records the absence of located support in that version. **Needs review** captures unresolved ambiguity, contradictions, or competing interpretations.
- Record approved display conventions separately from SAP evidence. Reviewers can accept, correct, or reject mappings. Preserve the agent's proposal and the review outcome so both can be evaluated.

## Build sequence

| Step | Guide | What it delivers |
| --- | --- | --- |
| 1 | [Source collection and provenance](build/01-source-collection.md) | Matched document families and a frozen partition manifest |
| 2 | [Benchmark and traceability schema](build/02-benchmark-and-schema.md) | Stable component inventory, reviewed reference annotations, and shared record schema |
| 3 | [Traceability agent](build/03-traceability-agent.md) | One agent that parses shells, retrieves SAP passages, and verifies contextual support |
| 4 | [Reviewer interface and export](build/04-reviewer-interface.md) | Selectable components, a source panel, review actions, and an exportable matrix |
| 5 | [Evaluation and release](build/05-evaluation-and-release.md) | Held-out comparisons, evaluation report, reproducible package, and demo |

Use one development family to calibrate annotation and then build a working path from shell parsing through reviewer export. Expand to all three shell types on development data before running the held-out evaluation.

## Current state and next steps

**November 13, 2026.** The [source manifest](../data/source-manifest.json) is frozen at six trial families, split three development and three held out. Both partitions cover tables, figures, and listings with authentic shells. The MARCH-PFIC pairing is inferred from the shared filing, protocol amendment, project code, and matching outputs. See the [source collection notes](../data/README.md) for provenance and page ranges.

The [benchmark](../benchmark/README.md) has 164 source-checked records across all six trial families, including 82 held-out records. A blind second AI annotation reconciled the original ANB020-004 calibration set. The other annotations received AI source audits. Team sign-off remains open.

The [Step 3 workflow](build/03-traceability-agent.md) searches the paired SAP with BM25 and optional OCR. On ANB020-004, OCR surfaced the scanned treatment-label rule in the top two for the four affected headers and legend entries. At the same top-ten cutoff, complete evidence-group coverage fell from 27 to 24 of 49 components with citations. The scorer checks retrieval against reference anchors. Final evaluation will also need contextual judgment and equivalent-span scoring.

The constructed FEV1 Markdown shell and the three authentic ANB020-004 PDF layouts run directly through parsing, retrieval, and mapping. The authentic PDF run matched all 57 benchmark component IDs, types, and labels. The pipeline accepts reviewer judgments or an assessor command and validates exact candidate quotations. Without judgments, mappings return `needs_review`. The assessor integration has been smoke-tested with a deterministic command. The reviewer interface, persistent decisions, and export remain pending.

**November 15, 2026.** A [reviewer interface](build/04-reviewer-interface.md#run-the-reviewer-interface) now loads a pipeline run, saves accept, correct, and reject decisions to an append-only file, and exports the matrix as CSV or JSON. A [Claude assessor command](build/03-traceability-agent.md#claude-assessor) and a [mapping scorer](build/03-traceability-agent.md#score-mappings-on-development-data) are in place. The assessor has not been run against the API. With no judgments, the scorer shows every ANB020-004 mapping as `needs_review`, which is the starting point any assessor is measured against. A [general-purpose LLM baseline](build/05-evaluation-and-release.md#run-the-baselines-on-development-data) command is written and also has yet to run against the API. `tests/` covers the review store, the web server, the assessor's checks and retry limit, the baseline, and the scorer.

A [tool-using agent](build/03-traceability-agent.md#run-the-agent) with a bounded lookup loop, [shell readers](build/03-traceability-agent.md#parse-the-development-shells) for TARVA and APRIL that reproduce their inventories, [hybrid retrieval](build/03-traceability-agent.md#hybrid-retrieval) with a pluggable embedder, and an [evaluation runner](build/05-evaluation-and-release.md#run-the-evaluation) are also in place. Pooled over the three development families, BM25 at ten candidates found 83 of 120 citation anchors and covered every evidence group for 39 of 66 components. The [evaluation report draft](evaluation-report.md) holds these results and lists what is unmeasured. On the same day the team decided that every system may answer not found in the supplied SAP after a documented search, and the assessor instructions changed to match. Hybrid retrieval was then measured on development families with a small general embedding model and with MedCPT. Neither beat BM25 at ten candidates (78 and 69 of 120 anchors against 83), so the agent keeps BM25. Tooling for the freeze, the held-out gates, blind adjudication of unmatched links, the reviewer crossover, and a spending cap is in place and described in [Step 5](build/05-evaluation-and-release.md). Reference records can now carry challenge-case tags, and results are reported by tag. Each family has a sign-off record in the manifest, and none is signed off yet. The agent and the general-purpose LLM then ran on all 82 development components with `claude-opus-5-5` at medium effort. The agent found 100 of 120 reference anchors, the LLM 94, and keyword search 84. Status accuracy was 50 of 82 for the agent and 51 for the LLM, and both rarely abstained. Details and the failure review are in the [evaluation report](evaluation-report.md#54-mappings).

**November 29, 2026.** The agent now reads the whole SAP from cached context, records two findings that code turns into the status, and runs a second call that looks for a SAP rule conflicting with the label. The general-purpose LLM uses the same two-finding rubric. In three runs each on the 82 development components the agent had 75, 74, and 75 statuses correct and the LLM 70, 70, and 71. Keyword search found 85 of 120 reference anchors, the LLM 98 to 104, and the agent 105 to 107. The [evaluation report](evaluation-report.md#56-second-round-of-changes-measured-on-all-82-components) has the tables, the ablations, and the cautions: these are tuning numbers against unsigned references. The agent stays on the Anthropic Python SDK with the project's own loop. The [decision record](decisions/agent-framework.md) compares it with five alternatives. A [demo page](demo.md) shows shells, findings, the agent's steps, page images with highlighted quotations, the three systems side by side, and the results, and it can run the agent live. A [read-only copy](demo.md#host-a-read-only-copy) can be exported for a static host. SAP pages with two columns are extracted in column order.

**November 29, 2026, after the rulings.** The project received answers to the seven open questions. The retrieval rules that named development trials were replaced with a general one. The rulings were written into the shared rule text and proposed for the guides, with two new display conventions. AI reviewers who saw no system output rechecked all 82 development references, and seven changed. Against the rechecked references, in three runs each, the agent had 75, 77, and 76 statuses correct and the general-purpose LLM 74, 72, and 73. The reference changes alone raise the LLM by three or four components and the agent by none to two. The guide text, the two new conventions, and the reference changes await a teammate's approval, and six points the rulings left open are listed in the annotation guide for the team to confirm. Details are in [section 5.7 of the evaluation report](evaluation-report.md#57-after-the-rulings).

The next actions belong to the team: approve or amend the proposed guide text, conventions, and reference changes, recheck the held-out references under the amended guide with someone who is not tuning the agent, sign off the reference answers, run the reviewer crossover, adjudicate unmatched links, then freeze and run the held-out evaluation once.

1. **Evaluate a model-backed assessor.** Measure contextual applicability against reviewed development annotations. Compare retrieval strategies for retaining both scanned and text-layer evidence at a fixed cutoff.
2. **Extend parsing beyond the calibration layouts.** Evaluate layouts from other development families before applying PDF extraction to held-out inputs.

Update this section at each milestone with the completed work, decisions that affect later steps, and the next action. Keep source and annotation details in their linked files.

The project proposal defines requirements, and the planning slides capture the team's initial approach. [Project proposal](classdocs/03_TFL_Component_to_SAP_Traceability_Agent.docx) · [Planning slides](classdocs/TFL_SAP_Traceability_Agent_Planning_Present.pdf)
