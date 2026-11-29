# Development results

On the 82 development components the agent assigns the right support status to 77 or 78 (94% to 95%) in three runs, against 73 to 75 (89% to 91%) for a general-purpose LLM that reads the same plan once. The references were rechecked on November 29 under the rulings the project received. Code locates every quotation the agent cites on its page.

82 components from 3 development trials. Generated 2026-11-29. The held-out trials have not been run.

## The three systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 86/127 | 37/67 | none cited |
| General-purpose LLM | 3 | 74.0/82 (runs: 75, 74, 73) | 106.7/127 (runs: 107, 107, 106) | 55.0/67 (runs: 54, 56, 55) | 0.3 (runs: 0, 1, 0) |
| Traceability agent | 3 | 77.7/82 (runs: 78, 78, 77) | 111.7/127 (runs: 113, 110, 112) | 56.3/67 (runs: 57, 55, 57) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with AI-written reference answers that were rechecked on November 29, 2026 under the rulings the project received. No person has signed them off yet. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote. On 82 components the 95% interval for a single run is 88% to 98% for the agent and 82% to 95% for the general-purpose LLM. The agent's lead is three to five components.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| supported | 39 | 37.7/39 (runs: 38, 38, 37) | 38.3/39 (runs: 39, 38, 38) |
| partially_supported | 21 | 18.7/21 (runs: 19, 18, 19) | 17.7/21 (runs: 17, 18, 18) |
| not_found_in_supplied_sap | 15 | 14.7/15 (runs: 15, 15, 14) | 15/15 (runs: 15, 15, 15) |
| needs_review | 7 | 3/7 (runs: 3, 3, 3) | 6.7/7 (runs: 7, 7, 6) |

The agent's gain is in the needs review class: the four treatment labels of ANB020-004 that the SAP's appendix renames. On partially supported references the general-purpose LLM is one component ahead.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| ANB020-004 | 64 | 58.3/64 (runs: 59, 58, 58) | 61.7/64 (runs: 62, 62, 61) |
| TARVA | 7 | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 10.7/11 (runs: 11, 11, 10) | 11/11 (runs: 11, 11, 11) |

The agent's lead is on ANB020-004, which supplies 64 of the 82 components. On TARVA and APRIL the two systems are level within one component. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- |
| table | 57 | 52.7/57 (runs: 53, 53, 52) | 78.0/88 (runs: 77, 78, 79) | 54.7/57 (runs: 55, 55, 54) | 79.7/88 (runs: 80, 79, 80) |
| figure | 8 | 5/8 (runs: 5, 5, 5) | 11.7/19 (runs: 12, 12, 11) | 6/8 (runs: 6, 6, 6) | 13.3/19 (runs: 14, 13, 13) |
| listing | 17 | 16.3/17 (runs: 17, 16, 16) | 17.0/20 (runs: 18, 17, 16) | 17/17 (runs: 17, 17, 17) | 18.7/20 (runs: 19, 18, 19) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, one pass | 74.0/82 (runs: 75, 74, 73) | 106.7/127 (runs: 107, 107, 106) | Whole SAP in context, no tools, no check of quotations. |
| Agent, retrieved passages only | 72/82 | 101/127 | The earlier design: the model sees only what search returns. |
| Agent, whole SAP, no conflict check | 74/82 | 111/127 | Whole-SAP reading with quotation checks and no second pass. |
| Agent, whole SAP and conflict check | 77.7/82 (runs: 78, 78, 77) | 111.7/127 (runs: 113, 110, 112) | The full agent. |

One run each for the two ablations. Without the conflict check the agent is level with the general-purpose LLM on status. Estimated API cost for one run of 82 components: agent about $4.10 when the SAP is already in the prompt cache and about $7.00 from a cold cache, general-purpose LLM $2.10 to $2.60, agent without the conflict check $3.18, agent with retrieved passages only $8.11.

## How the numbers moved

| Step | General-purpose LLM | Agent | What changed |
| --- | --- | --- | --- |
| November 15, first run | 51 | 50 | Original instructions. The agent sees retrieved passages only. |
| Claim-not-context wording | 57, 60 | 47, 54 | Fixed many not found answers and broke partially supported ones. The agent moved by 7 between two identical runs. |
| Two recorded findings, status derived by code | 70, 71 | not run alone | The model records whether the claim is established and whether the SAP provides for what it applies to. |
| Agent reads the whole SAP | 70, 71 | 69, 70 | The SAP sits in cached context. Code locates each quotation on its page. |
| Output type shown to every system | 69, 71 | 70, 71 | Each system is told whether the shell is a table, figure, or listing. |
| Conflict check, and column order on two-column pages | 70 | 74, 75 | A second pass asks whether the SAP prescribes something else for a value the label states. |
| Before the review fixes | 70, 70, 71 | 74, 74, 74 | Three runs of each system at commit 510e298. |
| Before the rulings | 70, 70, 71 | 75, 74, 75 | Three runs of each system at commit 63752de, scored against the references as they then stood. |
| Same runs, rechecked references | 74, 74, 74 | 75, 76, 77 | No code changed. Seven references changed under the rulings, four of them to an answer both systems already gave. |
| Rulings in the rule text, general retrieval rules | 72, 70, 71 | 76, 74, 76 | Commit a3bad2c. The listing-column rule was worded more broadly than the ruling, and both systems over-credited three listing columns. |
| Listing-column rule held to the ruling | 75, 74, 73 | 78, 78, 77 | Commit 9f520d9, the code as pushed. |

Numbers are correct statuses out of 82, one per run. Rows up to "Before the rulings" are scored against the references as they stood at the time. The rows after it use the references rechecked on November 29. The row "Same runs, rechecked references" separates the two effects: the reference changes alone raise the general-purpose LLM by about four components and the agent by about one, with no change to either system. Every change to the systems was made after reading mistakes on these same components, so these are tuning numbers. The held-out trials are the test.

## Components the agent still gets wrong (4)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Actual plot will have x- and y-axes and time points modified according to actual study data | footnote | ANB020-004 | supported | supported, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 26 weeks, mean (sd) | table_row | TARVA | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| Mean Eosinophil Counts (units) | figure_axis | ANB020-004 | partially_supported | supported, supported, supported |

Listed when the agent was wrong in at least two of its three runs. On the (units) axis and on the plot note the two independent annotators disagreed, and on the TARVA rows the adjudicator recorded doubt between partially supported and not found.
