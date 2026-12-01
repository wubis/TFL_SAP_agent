# Development results

On the 82 development components, scored against the references as a person's review of December 1, 2026 left them, the agent assigns the right support status to 77, 77, and 76 in three runs, a two-pass LLM to 78, 77, and 75, and a general-purpose LLM that reads the plan once to 74, 74, and 73. The second call, which checks an answer for a conflict with the SAP, gives the gain. The agent and the two-pass LLM are level.

82 components from 3 development trials. Generated 2026-12-01. The held-out trials have not been run.

## The systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 82/121 | 37/66 | none cited |
| General-purpose LLM | 3 | 73.7/82 (runs: 74, 74, 73) | 104.7/121 (runs: 106, 104, 104) | 54.0/66 (runs: 55, 53, 54) | 0.3 (runs: 0, 1, 0) |
| Two-pass LLM | 3 | 76.7/82 (runs: 78, 77, 75) | 107.3/121 (runs: 107, 108, 107) | 54.3/66 (runs: 54, 55, 54) | 0.0 (runs: 0, 0, 0) |
| Traceability agent | 3 | 76.7/82 (runs: 77, 77, 76) | 108.3/121 (runs: 108, 109, 108) | 55.7/66 (runs: 55, 56, 56) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with the development references as a person reviewed them on December 1, 2026: the references on main, with two records changed by the reviewer. The team confirmed those references as the ground truth. The runs were made at commit 842b466, where a display convention marked proposed is not sent to any system. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote.

## How far the comparison can be trusted

| Comparison | Statuses correct, range over runs | Difference, each run against each run | Components only the first gets right | Components only the second gets right | Sign test p | Mean difference by trial |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Two-pass LLM against General-purpose LLM | 75 to 78 against 73 to 74 | +1 to +5, mean +3.0, first ahead in 9 of 9 pairs | 4 | 1 | 0.38 | ANB020-004 +3.7, TARVA +0.0, APRIL -0.7 |
| Traceability agent against General-purpose LLM | 76 to 77 against 73 to 74 | +2 to +4, mean +3.0, first ahead in 9 of 9 pairs | 4 | 1 | 0.38 | ANB020-004 +4.0, TARVA +0.0, APRIL -1.0 |
| Traceability agent against Two-pass LLM | 76 to 77 against 75 to 78 | -2 to +2, mean +0.0, first ahead in 3 of 9 pairs | 0 | 0 | 1.00 | ANB020-004 +0.3, TARVA +0.0, APRIL -0.3 |

A component counts for a system when most of its runs get the status right. The sign test is on the components only one system gets right. No confidence interval is given. Repeated runs of one component are not independent, and components of one trial share a SAP and its shells, so an interval that treats 82 components as independent draws would be too narrow. With 3 trials a bootstrap over trials has too few units to mean anything. It becomes the right tool when more independent trials are scored.

Three runs of each system are few, and every run reads the same 82 components from the same three trials. Read the sign test as a rough guide. It treats components as independent, which they are not.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Components with all required evidence, quotation level | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | --- | --- |
| General-purpose LLM | 104.7/121 (runs: 106, 104, 104) | 83.7/121 (runs: 83, 83, 85) | 40.7/66 (runs: 40, 40, 42) | 181/181, 181/182, 192/192 | 101.0 (runs: 98, 98, 107) |
| Two-pass LLM | 107.3/121 (runs: 107, 108, 107) | 87/121 (runs: 87, 87, 87) | 40.7/66 (runs: 40, 42, 40) | 188/188, 186/186, 186/186 | 99.7 (runs: 101, 99, 99) |
| Traceability agent | 108.3/121 (runs: 108, 109, 108) | 88.7/121 (runs: 89, 89, 88) | 42/66 (runs: 42, 42, 42) | 203/203, 203/203, 209/209 | 115.3 (runs: 113, 112, 121) |

The passage level asks whether the passage a link cites, on the reference page, contains the reference anchor. It credits a quotation that sits in that passage without touching the anchor. The quotation level counts a link only when its quotation overlaps the anchor. Verification checks that a quotation is whole words of the page it cites. None of the three says whether the quoted words carry the claim. A verified quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and only a person can say which. `benchmark/adjudication.py` lists those links for that check.

The reference anchors name one acceptable span for each claim, so a quotation that overlaps no anchor is not thereby wrong. No such quotation has been adjudicated by a person.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Two-pass LLM | Traceability agent |
| --- | ---: | --- | --- | --- |
| supported | 35 | 34.7/35 (runs: 35, 35, 34) | 35/35 (runs: 35, 35, 35) | 34.7/35 (runs: 35, 35, 34) |
| partially_supported | 22 | 21/22 (runs: 21, 21, 21) | 19.7/22 (runs: 21, 20, 18) | 19.7/22 (runs: 20, 19, 20) |
| not_found_in_supplied_sap | 16 | 15/16 (runs: 15, 15, 15) | 15/16 (runs: 15, 15, 15) | 15.3/16 (runs: 15, 16, 15) |
| needs_review | 9 | 3/9 (runs: 3, 3, 3) | 7/9 (runs: 7, 7, 7) | 7/9 (runs: 7, 7, 7) |

The gain of the two-pass LLM and the agent over the one-pass LLM is in the needs review class: 7 of 9 against 3 of 9. Four of those are the treatment labels of ANB020-004 that the SAP's appendix renames. The two needs-review records every system misses are the TARVA rows. On the other three classes the three systems are within one component of each other.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Two-pass LLM | Traceability agent |
| --- | ---: | --- | --- | --- |
| ANB020-004 | 64 | 59/64 (runs: 59, 59, 59) | 62.7/64 (runs: 63, 63, 62) | 63/64 (runs: 63, 63, 63) |
| TARVA | 7 | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 9.7/11 (runs: 10, 10, 9) | 9.0/11 (runs: 10, 9, 8) | 8.7/11 (runs: 9, 9, 8) |

The gain from the second call is on ANB020-004, which supplies 64 of the 82 components: 62 or 63 against 59. On TARVA every system has 5 of 7 in every run and misses the same two rows. On APRIL the one-pass LLM has 9 or 10 of 11 and the other two systems 8 to 10. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Two-pass LLM: status | Two-pass LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| table | 57 | 51.7/57 (runs: 52, 52, 51) | 75.0/84 (runs: 76, 74, 75) | 52.7/57 (runs: 54, 53, 51) | 76.7/84 (runs: 76, 77, 77) | 52.7/57 (runs: 53, 53, 52) | 77.7/84 (runs: 77, 78, 78) |
| figure | 8 | 6/8 (runs: 6, 6, 6) | 12.7/17 (runs: 13, 13, 12) | 8/8 (runs: 8, 8, 8) | 13/17 (runs: 13, 13, 13) | 8/8 (runs: 8, 8, 8) | 12.7/17 (runs: 13, 13, 12) |
| listing | 17 | 16/17 (runs: 16, 16, 16) | 17/20 (runs: 17, 17, 17) | 16/17 (runs: 16, 16, 16) | 17.7/20 (runs: 18, 18, 17) | 16/17 (runs: 16, 16, 16) | 18/20 (runs: 18, 18, 18) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, proposed conventions still sent | 72.7/82 (runs: 73, 73, 72) | 103.7/121 (runs: 106, 102, 103) | The runs of November 30, made while the two proposed conventions were still sent to every system. |
| Two-pass LLM, proposed conventions still sent | 76.3/82 (runs: 76, 77, 76) | 108.0/121 (runs: 104, 111, 109) | As the row above, for the two-pass LLM. |
| Agent, proposed conventions still sent | 76.3/82 (runs: 77, 76, 76) | 106.3/121 (runs: 106, 107, 106) | As the row above, for the agent. |
| General-purpose LLM, rule text before the rulings | 72.0/82 (runs: 73, 72, 71) | 103.0/121 (runs: 105, 103, 101) | The same one call with the shared rule text as it was before the rulings. |
| Two-pass LLM, rule text before the rulings | 76/82 (runs: 76, 76, 76) | 104.0/121 (runs: 101, 106, 105) | The two-pass LLM with the rule text before the rulings. |
| Agent, rule text before the rulings | 76.3/82 (runs: 77, 76, 76) | 108.3/121 (runs: 109, 108, 108) | The agent with the rule text before the rulings. |
| Agent, retrieved passages only | 69/82 | 95/121 | The earlier design: the model sees only what search returns. One run at commit 16c2946. |
| Agent, whole SAP, no conflict check | 73/82 | 107/121 | Whole-SAP reading with quotation checks, lookups, and a second attempt, and no second pass. One run at commit 16c2946. |

The first three rows are the runs of November 30, made while the two proposed conventions were still sent to every system. Each averages within about one component of the runs above, so taking those conventions out of force makes no measurable difference to status on these trials. The next three rows use the shared rule text as it was before the rulings, which is the rule text on main, and are also within about one component. The two agent ablations ran once each at commit 16c2946 and make no second call: on retrieved passages only the agent scores 69, and without the conflict check 73, about the one-pass LLM's level. Estimated API cost for one run of 82 components at commit 842b466: general-purpose LLM about $2.00, two-pass LLM about $3.20, agent about $4.70.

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
| Stricter conflict check, first wording | 73, 73, 72 | 75, 76, 75 | Commit 38bfb27, after the review of the pull request. The check also asks what the rule applies to. It set aside the SAP's own presentation labels as placeholders in about half the cases, where the check before it reported them. Two-pass LLM: 76, 73, 75. |
| Conflict check reads the SAP's value as written | 73, 73, 72 | 77, 77, 77 | Commit 2348574, the code as pushed. One sentence added to the conflict instruction. The general-purpose LLM does not use that instruction, so its three runs are the same runs as in the row above. Two-pass LLM: 76, 78, 76. |
| References as reviewed on December 1 | 73, 73, 72 | 77, 76, 76 | The same runs as the row above, scored against the references as Richa Singh's review left them. Two-pass LLM: 76, 77, 76. |
| Proposed conventions out of force | 74, 74, 73 | 77, 77, 76 | Commit 842b466, the code as pushed. A display convention marked proposed is no longer sent to any system. Scored against the reviewed references. Two-pass LLM: 78, 77, 75. |

Numbers are correct statuses out of 82, one per run. Rows up to "Before the rulings" are scored against the references as they stood at the time. The rows after it use the references rechecked on November 29, and the last two rows the references as reviewed on December 1. Every change to the systems was made after reading mistakes on these same components, so these are tuning numbers. The sentence added in the last row was written after the row above it showed the check dismissing the appendix labels of one development trial. The held-out trials are the test.

## Components the agent still gets wrong (5)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Control arm (N=) | table_column | APRIL | partially_supported | supported, supported, supported |
| Patient No./Treatment | listing_column | ANB020-004 | partially_supported | supported, supported, supported |
| P-value | table_column | APRIL | not_found_in_supplied_sap | needs_review, not_found_in_supplied_sap, needs_review |
| At 26 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | needs_review | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |

Listed when the agent was wrong in at least two of its three runs. On the two TARVA rows the record says needs review, the team confirmed the reviewed records as the ground truth, and every system answers not found in every run, which is what the shared rule text gives. On the APRIL control arm and Patient No./Treatment the record says partially supported and the agent answers supported. On P-value the agent answers needs review in two runs, because the page that holds the shell is not part of the supplied SAP.
