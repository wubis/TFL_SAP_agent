# Development results

On the 82 development components the agent assigns the right support status to 74 or 75 (90% to 91%) in three runs, against 70 or 71 (85% to 87%) for a general-purpose LLM that reads the same plan once. Code locates every quotation the agent cites on its page.

82 components from 3 development trials. Generated 2026-11-29. The held-out trials have not been run.

## The three systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 85/120 | 37/66 | none cited |
| General-purpose LLM | 3 | 70.3/82 (runs: 70, 70, 71) | 100.7/120 (runs: 98, 104, 100) | 53/66 (runs: 53, 53, 53) | 0.0 (runs: 0, 0, 0) |
| Traceability agent | 3 | 74.7/82 (runs: 75, 74, 75) | 106.0/120 (runs: 106, 105, 107) | 54.0/66 (runs: 54, 53, 55) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with AI-written reference answers that a person has not yet signed off. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote. On 82 components the 95% interval for a single run is 83% to 96% for the agent and 76% to 91% for the general-purpose LLM. The agent's lead is four or five components. Four are the same in every run: the two treatment columns and the two legend entries of ANB020-004.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| supported | 35 | 35/35 (runs: 35, 35, 35) | 34.3/35 (runs: 34, 34, 35) |
| partially_supported | 23 | 18.3/23 (runs: 18, 18, 19) | 19.3/23 (runs: 20, 19, 19) |
| not_found_in_supplied_sap | 16 | 15/16 (runs: 15, 15, 15) | 15/16 (runs: 15, 15, 15) |
| needs_review | 8 | 2/8 (runs: 2, 2, 2) | 6/8 (runs: 6, 6, 6) |

The agent's gain over the general-purpose LLM is in the needs review class. Both systems miss most of the same partially supported and not found components.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| ANB020-004 | 64 | 56/64 (runs: 56, 56, 56) | 60/64 (runs: 60, 60, 60) |
| TARVA | 7 | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 9.3/11 (runs: 9, 9, 10) | 9.7/11 (runs: 10, 9, 10) |

ANB020-004 supplies 64 of the 82 components, and the agent's whole lead is on that trial. On TARVA and APRIL the two systems are level within one component. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- |
| table | 57 | 50.3/57 (runs: 50, 50, 51) | 71.0/82 (runs: 69, 74, 70) | 52.7/57 (runs: 53, 52, 53) | 75.3/82 (runs: 75, 75, 76) |
| figure | 8 | 4/8 (runs: 4, 4, 4) | 12.7/18 (runs: 12, 13, 13) | 6/8 (runs: 6, 6, 6) | 13/18 (runs: 13, 13, 13) |
| listing | 17 | 16/17 (runs: 16, 16, 16) | 17/20 (runs: 17, 17, 17) | 16/17 (runs: 16, 16, 16) | 17.7/20 (runs: 18, 17, 18) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, one pass | 70.3/82 (runs: 70, 70, 71) | 100.7/120 (runs: 98, 104, 100) | Whole SAP in context, no tools, no check of quotations. |
| Agent, retrieved passages only | 70/82 | 97/120 | The earlier design: the model sees only what search returns. |
| Agent, whole SAP, no conflict check | 71/82 | 105/120 | Whole-SAP reading with quotation checks. Level with the general-purpose LLM on status. |
| Agent, whole SAP and conflict check | 74.7/82 (runs: 75, 74, 75) | 106.0/120 (runs: 106, 105, 107) | The full agent. The conflict check supplies the needs review answers. |

One run each for the two ablations. Estimated API cost for one run of 82 components: agent about $3.90 when the SAP is already in the prompt cache and $6.69 from a cold cache, general-purpose LLM $1.90 to $2.50, agent with retrieved passages only about $7.00. The whole SAP is cached, so reading it costs less than repeated lookups.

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
| Pushed code | 70, 70, 71 | 75, 74, 75 | Three runs of each system at commit 63752de, after the review fixes. The prompts did not change, so the difference from the row above is run-to-run variation. |

Numbers are correct statuses out of 82, one per run. Every change was made after reading the systems' mistakes on these same components, so these are tuning numbers. The held-out trials are the test.

## Components the agent still gets wrong (7)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Effect sizes represent mean difference in outcome score between intervention and control arms unless otherwise specified | footnote | APRIL | supported | partially_supported, partially_supported, supported |
| Mean Eosinophil Counts (units) | figure_axis | ANB020-004 | partially_supported | supported, supported, supported |
| Actual plot will have x- and y-axes and time points modified according to actual study data | footnote | ANB020-004 | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| Patient No./Treatment | listing_column | ANB020-004 | partially_supported | supported, supported, supported |
| Omit visits with fewer than five observed participants in either treatment arm. | footnote | ANB020-004 | not_found_in_supplied_sap | needs_review, needs_review, needs_review |
| At 26 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |

Listed when the agent was wrong in at least two of its three runs. Three APRIL components change between runs: the two arm columns with an unfilled (N=) are wrong in one run each, and the effect-size footnote in two. Several depend on rulings the team has not yet made, such as whether an unfilled placeholder like (units) is a missing detail.
