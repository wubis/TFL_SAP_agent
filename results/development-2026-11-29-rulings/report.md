# Development results

On the 82 development components the agent assigns the right support status to 75 to 77 (91% to 94%) in three runs, against 72 to 74 (88% to 90%) for a general-purpose LLM that reads the same plan once. The references were rechecked on November 29 by AI reviewers under the rulings the project received. Code locates every quotation the agent cites on its page.

82 components from 3 development trials. Generated 2026-11-29. The held-out trials have not been run.

## The three systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 86/127 | 37/67 | none cited |
| General-purpose LLM | 3 | 73.0/82 (runs: 74, 72, 73) | 106.7/127 (runs: 106, 105, 109) | 54.7/67 (runs: 55, 53, 56) | 0.0 (runs: 0, 0, 0) |
| Traceability agent | 3 | 76.0/82 (runs: 75, 77, 76) | 108.7/127 (runs: 110, 108, 108) | 53.7/67 (runs: 55, 53, 53) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with AI-written reference answers that AI reviewers rechecked on November 29, 2026 under the rulings the project received. No person has signed them off yet. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote. On 82 components the 95% interval for a single run is 85% to 97% for the agent and 80% to 94% for the general-purpose LLM. Run by run, the agent's lead is one, five, and three components.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| supported | 39 | 36.7/39 (runs: 37, 36, 37) | 37.0/39 (runs: 36, 38, 37) |
| partially_supported | 21 | 19/21 (runs: 19, 19, 19) | 18/21 (runs: 18, 18, 18) |
| not_found_in_supplied_sap | 15 | 14.3/15 (runs: 15, 14, 14) | 14.3/15 (runs: 14, 15, 14) |
| needs_review | 7 | 3/7 (runs: 3, 3, 3) | 6.7/7 (runs: 7, 6, 7) |

The agent's gain is in the needs review class: the four treatment labels of ANB020-004 that the SAP's appendix renames. On partially supported references the general-purpose LLM is one component ahead.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| ANB020-004 | 64 | 58.7/64 (runs: 59, 58, 59) | 61.7/64 (runs: 62, 61, 62) |
| TARVA | 7 | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 9.3/11 (runs: 10, 9, 9) | 9.3/11 (runs: 8, 11, 9) |

The agent's lead is on ANB020-004, which supplies 64 of the 82 components. On TARVA the two systems are level. On APRIL the agent ranges from 8 to 11 of 11 and the general-purpose LLM from 9 to 10. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- |
| table | 57 | 51.3/57 (runs: 52, 51, 51) | 77/88 (runs: 77, 77, 77) | 53.0/57 (runs: 52, 54, 53) | 77.7/88 (runs: 79, 77, 77) |
| figure | 8 | 5/8 (runs: 5, 5, 5) | 12.0/19 (runs: 11, 12, 13) | 6/8 (runs: 6, 6, 6) | 13/19 (runs: 13, 13, 13) |
| listing | 17 | 16.7/17 (runs: 17, 16, 17) | 17.7/20 (runs: 18, 16, 19) | 17/17 (runs: 17, 17, 17) | 18/20 (runs: 18, 18, 18) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, one pass | 73.0/82 (runs: 74, 72, 73) | 106.7/127 (runs: 106, 105, 109) | Whole SAP in context, no tools, no check of quotations. |
| Agent, retrieved passages only | 73/82 | 98/127 | The earlier design: the model sees only what search returns. |
| Agent, whole SAP, no conflict check | 71/82 | 109/127 | Whole-SAP reading with quotation checks and no second pass. |
| Agent, whole SAP and conflict check | 76.0/82 (runs: 75, 77, 76) | 108.7/127 (runs: 110, 108, 108) | The full agent. |

One run each for the two ablations. Without the conflict check the agent scores 71, below the general-purpose LLM's 72 to 74. Estimated API cost for one run of 82 components: agent about $4.05 when the SAP is already in the prompt cache and $6.81 from a cold cache, general-purpose LLM $2.07 to $2.62, agent without the conflict check $3.09, agent with retrieved passages only $8.17.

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
| Same runs, rechecked references | 74, 74, 74 | 75, 76, 77 | No code changed. Seven references changed. Two moved to an answer both systems gave in every run. The two APRIL arm columns moved to supported, which the LLM had given in five of six answers and the agent in two of six. |
| Rulings in the rule text, general retrieval rules | 72, 70, 71 | 76, 74, 76 | Commit a3bad2c. First wording. The listing-column rule was broader than the ruling. |
| Listing-column rule narrowed | 75, 74, 73 | 78, 78, 77 | Commit 9f520d9. Second wording. A sentence-by-sentence check against the rulings then found it still differed from them in several places. |
| Rule text in the rulings' own terms | 74, 72, 73 | 75, 77, 76 | Commit 16c2946, the code as pushed. |

Numbers are correct statuses out of 82, one per run. Rows up to "Before the rulings" are scored against the references as they stood at the time. The rows after it use the references rechecked on November 29. The row "Same runs, rechecked references" shows the effect of the reference changes with no change to either system: they raise the general-purpose LLM by three or four components and the agent by none to two. The last three rows differ mainly in the wording of the shared rule text, and the totals move by up to three components between them. The last row also carries one more sentence in the conflict-check instruction and a narrower header rule, which left the passages of the development SAPs the same in number. Every change to the systems was made after reading mistakes on these same components, so these are tuning numbers. The held-out trials are the test.

## Components the agent still gets wrong (6)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Intervention arm (N=) | table_column | APRIL | supported | partially_supported, supported, partially_supported |
| Actual plot will have x- and y-axes and time points modified according to actual study data | footnote | ANB020-004 | supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 26 weeks, mean (sd) | table_row | TARVA | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| Mean Eosinophil Counts (units) | figure_axis | ANB020-004 | partially_supported | supported, supported, supported |
| P-value | table_column | APRIL | not_found_in_supplied_sap | needs_review, not_found_in_supplied_sap, needs_review |

Listed when the agent was wrong in at least two of its three runs. The APRIL arm column, the two TARVA rows, and the plot note are among the six points the annotation guide lists as decided without a ruling. On the (units) axis and the plot note the two AI annotators disagreed. On P-value the agent answers needs review because the page that holds the shell is not part of the supplied SAP.
