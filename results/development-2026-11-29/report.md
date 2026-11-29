# Development results

On the 82 development components the agent assigns the right support status to 74 (90%) in each of three runs, against 70 or 71 (85% to 87%) for a general-purpose LLM that reads the same plan once. Code locates every quotation the agent cites on its page.

82 components from 3 development trials. Generated 2026-11-29. The held-out trials have not been run.

## The three systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 85/120 | 37/66 | none cited |
| General-purpose LLM | 3 | 70.3/82 (runs: 70, 70, 71) | 102.7/120 (runs: 102, 102, 104) | 53.3/66 (runs: 54, 53, 53) | 0.3 (runs: 0, 0, 1) |
| Traceability agent | 3 | 74/82 (runs: 74, 74, 74) | 105.7/120 (runs: 107, 104, 106) | 53.7/66 (runs: 55, 52, 54) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with AI-written reference answers that a person has not yet signed off. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote. On 82 components the 95% interval for a single run is 82% to 95% for the agent and 76% to 91% for the general-purpose LLM. The agent's lead is four components, the same four in every run.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| supported | 35 | 35/35 (runs: 35, 35, 35) | 35/35 (runs: 35, 35, 35) |
| partially_supported | 23 | 18.7/23 (runs: 18, 19, 19) | 18/23 (runs: 18, 18, 18) |
| not_found_in_supplied_sap | 16 | 15/16 (runs: 15, 15, 15) | 15/16 (runs: 15, 15, 15) |
| needs_review | 8 | 1.7/8 (runs: 2, 1, 2) | 6/8 (runs: 6, 6, 6) |

The agent's gain over the general-purpose LLM is in the needs review class. Both systems miss the same partially supported and not found components.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Traceability agent |
| --- | ---: | --- | --- |
| ANB020-004 | 64 | 56/64 (runs: 56, 56, 56) | 60/64 (runs: 60, 60, 60) |
| TARVA | 7 | 4.7/7 (runs: 5, 4, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 9.7/11 (runs: 9, 10, 10) | 9/11 (runs: 9, 9, 9) |

ANB020-004 supplies 64 of the 82 components, and the agent's whole lead is on that trial. On TARVA and APRIL the two systems are level within one component. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- |
| table | 57 | 50.3/57 (runs: 50, 50, 51) | 72.7/82 (runs: 72, 72, 74) | 52/57 (runs: 52, 52, 52) | 75.7/82 (runs: 76, 75, 76) |
| figure | 8 | 4/8 (runs: 4, 4, 4) | 13/18 (runs: 13, 13, 13) | 6/8 (runs: 6, 6, 6) | 13/18 (runs: 13, 13, 13) |
| listing | 17 | 16/17 (runs: 16, 16, 16) | 17/20 (runs: 17, 17, 17) | 16/17 (runs: 16, 16, 16) | 17.0/20 (runs: 18, 16, 17) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, one pass | 70.3/82 (runs: 70, 70, 71) | 102.7/120 (runs: 102, 102, 104) | Whole SAP in context, no tools, no check of quotations. |
| Agent, retrieved passages only | 70/82 | 97/120 | The earlier design: the model sees only what search returns. |
| Agent, whole SAP, no conflict check | 71/82 | 105/120 | Whole-SAP reading with quotation checks. Level with the general-purpose LLM on status. |
| Agent, whole SAP and conflict check | 74/82 (runs: 74, 74, 74) | 105.7/120 (runs: 107, 104, 106) | The full agent. The conflict check supplies the needs review answers. |

One run each for the two ablations. Estimated API cost for one run of 82 components: agent about $3.90, general-purpose LLM about $2.50, agent with retrieved passages only about $7.00. The whole SAP is cached, so reading it costs less than repeated lookups.

## How the numbers moved

| Step | General-purpose LLM | Agent | What changed |
| --- | --- | --- | --- |
| November 15, first run | 51 | 50 | Original instructions. The agent sees retrieved passages only. |
| Claim-not-context wording | 57, 60 | 47, 54 | Fixed many not found answers and broke partially supported ones. The agent moved by 7 between two identical runs. |
| Two recorded findings, status derived by code | 70, 71 | not run alone | The model records whether the claim is established and whether the SAP provides for what it applies to. |
| Agent reads the whole SAP | 70, 71 | 69, 70 | The SAP sits in cached context. Code locates each quotation on its page. |
| Output type shown to every system | 69, 71 | 70, 71 | Each system is told whether the shell is a table, figure, or listing. |
| Conflict check, and column order on two-column pages | 70 | 74, 75 | A second pass asks whether the SAP prescribes something else for a value the label states. |
| Final measurement | 70, 70, 71 | 74, 74, 74 | Three runs of each system on the final code. |

Numbers are correct statuses out of 82, one per run. Every change was made after reading the systems' mistakes on these same components, so these are tuning numbers. The held-out trials are the test.

## Components the agent still gets wrong (8)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Control arm (N=) | table_column | APRIL | partially_supported | supported, supported, supported |
| Intervention arm (N=) | table_column | APRIL | partially_supported | supported, supported, supported |
| Mean Eosinophil Counts (units) | figure_axis | ANB020-004 | partially_supported | supported, supported, supported |
| Actual plot will have x- and y-axes and time points modified according to actual study data | footnote | ANB020-004 | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| Patient No./Treatment | listing_column | ANB020-004 | partially_supported | supported, supported, supported |
| Omit visits with fewer than five observed participants in either treatment arm. | footnote | ANB020-004 | not_found_in_supplied_sap | needs_review, needs_review, needs_review |
| At 26 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |

Listed when the agent was wrong in at least two of its three runs. Several depend on rulings the team has not yet made, such as whether an unfilled placeholder like (units) is a missing detail.
