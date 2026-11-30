# Development results

On the 82 development components, scored against the references as they are on main, the agent assigns the right support status to 75, 74, and 74 in three runs. A two-pass LLM, which reads the plan once and then makes the same conflict check with no tools and no second attempt, gets 74 in each run. A general-purpose LLM that reads the plan once gets 71, 70, and 71. The second call accounts for the gain. The agent's own loop adds about a third of a component over the two-pass LLM.

82 components from 3 development trials. Generated 2026-11-30. The held-out trials have not been run.

## The systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 81/120 | 37/66 | none cited |
| General-purpose LLM | 3 | 70.7/82 (runs: 71, 70, 71) | 101.7/120 (runs: 103, 101, 101) | 52.0/66 (runs: 53, 52, 51) | 0.3 (runs: 0, 0, 1) |
| Two-pass LLM | 3 | 74/82 (runs: 74, 74, 74) | 102.0/120 (runs: 99, 104, 103) | 52.7/66 (runs: 51, 53, 54) | 0.3 (runs: 1, 0, 0) |
| Traceability agent | 3 | 74.3/82 (runs: 75, 74, 74) | 106.3/120 (runs: 107, 106, 106) | 54.3/66 (runs: 55, 54, 54) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with the AI-written reference answers on main. No person has signed them off. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote.

## How far the comparison can be trusted

| Comparison | Statuses correct, range over runs | Difference, each run against each run | Components only the first gets right | Components only the second gets right | Sign test p | Mean difference by trial |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Two-pass LLM against General-purpose LLM | 74 to 74 against 70 to 71 | +3 to +4, mean +3.3, first ahead in 9 of 9 pairs | 4 | 0 | 0.12 | ANB020-004 +3.7, TARVA +0.0, APRIL -0.3 |
| Traceability agent against General-purpose LLM | 74 to 75 against 70 to 71 | +3 to +5, mean +3.7, first ahead in 9 of 9 pairs | 5 | 0 | 0.06 | ANB020-004 +3.0, TARVA +0.0, APRIL +0.7 |
| Traceability agent against Two-pass LLM | 74 to 75 against 74 to 74 | +0 to +1, mean +0.3, first ahead in 3 of 9 pairs | 1 | 0 | 1.00 | ANB020-004 -0.7, TARVA +0.0, APRIL +1.0 |

A component counts for a system when most of its runs get the status right. The sign test is on the components only one system gets right. No confidence interval is given. Repeated runs of one component are not independent, and components of one trial share a SAP and its shells, so an interval that treats 82 components as independent draws would be too narrow. With 3 trials a bootstrap over trials has too few units to mean anything. It becomes the right tool when more independent trials are scored.

Three runs of each system are few, and every run reads the same 82 components from the same three trials. Read the sign test as a rough guide. It treats components as independent, which they are not.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Components with all required evidence, quotation level | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | --- | --- |
| General-purpose LLM | 101.7/120 (runs: 103, 101, 101) | 82.3/120 (runs: 83, 81, 83) | 40.7/66 (runs: 41, 41, 40) | 177/177, 180/180, 172/173 | 94.0 (runs: 94, 99, 89) |
| Two-pass LLM | 102.0/120 (runs: 99, 104, 103) | 82.0/120 (runs: 81, 82, 83) | 40.3/66 (runs: 40, 40, 41) | 177/178, 183/183, 182/182 | 97.3 (runs: 95, 99, 98) |
| Traceability agent | 106.3/120 (runs: 107, 106, 106) | 87.0/120 (runs: 86, 89, 86) | 41.3/66 (runs: 41, 41, 42) | 203/203, 199/199, 208/208 | 114.0 (runs: 113, 110, 119) |

The passage level asks whether the passage a link cites, on the reference page, contains the reference anchor. It credits a quotation that sits in that passage without touching the anchor. The quotation level counts a link only when its quotation overlaps the anchor. Verification checks that a quotation is whole words of the page it cites. None of the three says whether the quoted words carry the claim. A verified quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and only a person can say which. `benchmark/adjudication.py` lists those links for that check.

The reference anchors were written by AI annotators and name one acceptable span for each claim, so a quotation that overlaps no anchor is not thereby wrong. No such quotation has been adjudicated by a person.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Two-pass LLM | Traceability agent |
| --- | ---: | --- | --- | --- |
| supported | 35 | 35/35 (runs: 35, 35, 35) | 34.7/35 (runs: 35, 34, 35) | 35/35 (runs: 35, 35, 35) |
| partially_supported | 23 | 18.3/23 (runs: 19, 18, 18) | 18.3/23 (runs: 18, 19, 18) | 18.3/23 (runs: 19, 18, 18) |
| not_found_in_supplied_sap | 16 | 15.3/16 (runs: 15, 15, 16) | 15/16 (runs: 15, 15, 15) | 15/16 (runs: 15, 15, 15) |
| needs_review | 8 | 2/8 (runs: 2, 2, 2) | 6/8 (runs: 6, 6, 6) | 6/8 (runs: 6, 6, 6) |

The gain of the two-pass LLM and of the agent over the one-pass LLM is in the needs review class: 6 of 8 against 2 of 8. Four of those are the treatment labels of ANB020-004 that the SAP's appendix renames. On the other three classes the three systems are within one component of each other.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Two-pass LLM | Traceability agent |
| --- | ---: | --- | --- | --- |
| ANB020-004 | 64 | 56.3/64 (runs: 56, 56, 57) | 60/64 (runs: 60, 60, 60) | 59.3/64 (runs: 60, 59, 59) |
| TARVA | 7 | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 9.3/11 (runs: 10, 9, 9) | 9/11 (runs: 9, 9, 9) | 10/11 (runs: 10, 10, 10) |

The gain from the second call is on ANB020-004, which supplies 64 of the 82 components. On TARVA every system has 5 of 7 in every run. On APRIL the agent has 10 of 11 in each run and the two LLM systems 9 or 10. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Two-pass LLM: status | Two-pass LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| table | 57 | 50.7/57 (runs: 51, 50, 51) | 72.0/82 (runs: 73, 72, 71) | 52/57 (runs: 52, 52, 52) | 71.7/82 (runs: 69, 74, 72) | 52.3/57 (runs: 53, 52, 52) | 75.3/82 (runs: 76, 75, 75) |
| figure | 8 | 4/8 (runs: 4, 4, 4) | 13/18 (runs: 13, 13, 13) | 6/8 (runs: 6, 6, 6) | 13/18 (runs: 13, 13, 13) | 6/8 (runs: 6, 6, 6) | 13/18 (runs: 13, 13, 13) |
| listing | 17 | 16/17 (runs: 16, 16, 16) | 16.7/20 (runs: 17, 16, 17) | 16/17 (runs: 16, 16, 16) | 17.3/20 (runs: 17, 17, 18) | 16/17 (runs: 16, 16, 16) | 18/20 (runs: 18, 18, 18) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, one pass | 70.7/82 (runs: 71, 70, 71) | 101.7/120 (runs: 103, 101, 101) | Whole SAP in context, no tools, no check of quotations. |
| Two-pass LLM | 74/82 (runs: 74, 74, 74) | 102.0/120 (runs: 99, 104, 103) | The one pass, then the conflict check. No tools and no second attempt. |
| Agent, whole SAP and conflict check | 74.3/82 (runs: 75, 74, 74) | 106.3/120 (runs: 107, 106, 106) | The full agent. |

Estimated API cost for one run of 82 components: general-purpose LLM $1.92 to $1.96 (82 calls), two-pass LLM $2.82 to $4.02 (143 calls), agent $3.84 to $5.75 (172 to 174 calls). The dearer run of each is the one that wrote the SAP to the prompt cache. The agent without the conflict check, and the agent on retrieved passages only, were not rerun in this state. Measured once each before the review they scored 71 and 73.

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
| After the review of the pull request | 71, 70, 71 | 75, 74, 74 | A conflict is written into the findings, the check asks what the rule applies to and reads the SAP's value as written, and the retrieval rules name no trial. Two-pass LLM: 74, 74, 74. |

Numbers are correct statuses out of 82, one per run, scored against the references as they stood at the time. Every change to the systems was made after reading mistakes on these same components, so these are tuning numbers. The held-out trials are the test.

## Components the agent still gets wrong (7)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Control arm (N=) | table_column | APRIL | partially_supported | supported, supported, partially_supported |
| Mean Eosinophil Counts (units) | figure_axis | ANB020-004 | partially_supported | supported, supported, supported |
| Actual plot will have x- and y-axes and time points modified according to actual study data | footnote | ANB020-004 | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| Patient No./Treatment | listing_column | ANB020-004 | partially_supported | supported, supported, supported |
| Omit visits with fewer than five observed participants in either treatment arm. | footnote | ANB020-004 | not_found_in_supplied_sap | needs_review, needs_review, needs_review |
| At 26 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |

Listed when the agent was wrong in at least two of its three runs. Several of these references are changed by the benchmark revision proposed in a separate pull request.
