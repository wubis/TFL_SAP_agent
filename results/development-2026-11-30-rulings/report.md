# Development results

On the 82 development components, scored against the references as rechecked on November 29, the agent assigns the right support status to 77 in each of three runs. A two-pass LLM, which reads the plan once and then makes the same conflict check with no tools and no second attempt, gets 76, 78, and 76. A general-purpose LLM that reads the plan once gets 73, 73, and 72. The second call accounts for the gain. The agent's own loop adds about a third of a component over the two-pass LLM.

82 components from 3 development trials. Generated 2026-11-30. The held-out trials have not been run.

## The systems

| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |
| --- | ---: | --- | --- | --- | --- |
| Keyword search (BM25, top 10) | 1 | no judgment | 86/127 | 37/67 | none cited |
| General-purpose LLM | 3 | 72.7/82 (runs: 73, 73, 72) | 105.7/127 (runs: 108, 104, 105) | 54.0/67 (runs: 55, 53, 54) | 0.0 (runs: 0, 0, 0) |
| Two-pass LLM | 3 | 76.7/82 (runs: 76, 78, 76) | 110.7/127 (runs: 107, 114, 111) | 56.0/67 (runs: 54, 58, 56) | 0.0 (runs: 0, 0, 0) |
| Traceability agent | 3 | 77/82 (runs: 77, 77, 77) | 109.3/127 (runs: 108, 111, 109) | 53.7/67 (runs: 53, 55, 53) | 0.0 (runs: 0, 0, 0) |

Statuses are compared with AI-written reference answers that AI reviewers rechecked on November 29, 2026 under the rulings the project received. No person has signed them off. Scored against the references as they are on main, the same runs give 71, 71, 70 for the general-purpose LLM, 74, 75, 74 for the two-pass LLM, and 75, 76, 76 for the agent. A reference passage counts as found when a citation is on the same page and its passage contains the reference quote.

## How far the comparison can be trusted

| Comparison | Statuses correct, range over runs | Difference, each run against each run | Components only the first gets right | Components only the second gets right | Sign test p | Mean difference by trial |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Two-pass LLM against General-purpose LLM | 76 to 78 against 72 to 73 | +3 to +6, mean +4.0, first ahead in 9 of 9 pairs | 6 | 0 | 0.03 | ANB020-004 +3.7, TARVA +0.3, APRIL +0.0 |
| Traceability agent against General-purpose LLM | 77 to 77 against 72 to 73 | +4 to +5, mean +4.3, first ahead in 9 of 9 pairs | 6 | 1 | 0.12 | ANB020-004 +3.7, TARVA +0.0, APRIL +0.7 |
| Traceability agent against Two-pass LLM | 77 to 77 against 76 to 78 | -1 to +1, mean +0.3, first ahead in 6 of 9 pairs | 0 | 1 | 1.00 | ANB020-004 +0.0, TARVA -0.3, APRIL +0.7 |

A component counts for a system when most of its runs get the status right. The sign test is on the components only one system gets right. No confidence interval is given. Repeated runs of one component are not independent, and components of one trial share a SAP and its shells, so an interval that treats 82 components as independent draws would be too narrow. With 3 trials a bootstrap over trials has too few units to mean anything. It becomes the right tool when more independent trials are scored.

Three runs of each system are few, and every run reads the same 82 components from the same three trials. Read the sign test as a rough guide. It treats components as independent, which they are not.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Components with all required evidence, quotation level | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | --- | --- |
| General-purpose LLM | 105.7/127 (runs: 108, 104, 105) | 86.7/127 (runs: 88, 86, 86) | 41.3/67 (runs: 42, 41, 41) | 192/192, 181/181, 176/176 | 96.3 (runs: 104, 95, 90) |
| Two-pass LLM | 110.7/127 (runs: 107, 114, 111) | 91.3/127 (runs: 88, 95, 91) | 43.0/67 (runs: 42, 44, 43) | 174/174, 193/193, 185/185 | 92.0 (runs: 85, 98, 93) |
| Traceability agent | 109.3/127 (runs: 108, 111, 109) | 92.7/127 (runs: 93, 93, 92) | 42.3/67 (runs: 42, 42, 43) | 211/211, 207/207, 207/207 | 115.0 (runs: 117, 113, 115) |

The passage level asks whether the passage a link cites, on the reference page, contains the reference anchor. It credits a quotation that sits in that passage without touching the anchor. The quotation level counts a link only when its quotation overlaps the anchor. Verification checks that a quotation is whole words of the page it cites. None of the three says whether the quoted words carry the claim. A verified quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and only a person can say which. `benchmark/adjudication.py` lists those links for that check.

The reference anchors were written by AI annotators and name one acceptable span for each claim, so a quotation that overlaps no anchor is not thereby wrong. No such quotation has been adjudicated by a person.

## Status correct, by reference answer

| Reference answer | Components | General-purpose LLM | Two-pass LLM | Traceability agent |
| --- | ---: | --- | --- | --- |
| supported | 39 | 37/39 (runs: 37, 37, 37) | 36.3/39 (runs: 36, 36, 37) | 37/39 (runs: 37, 37, 37) |
| partially_supported | 21 | 18.3/21 (runs: 19, 18, 18) | 18.7/21 (runs: 18, 20, 18) | 18/21 (runs: 18, 18, 18) |
| not_found_in_supplied_sap | 15 | 14.3/15 (runs: 14, 15, 14) | 14.7/15 (runs: 15, 15, 14) | 15/15 (runs: 15, 15, 15) |
| needs_review | 7 | 3/7 (runs: 3, 3, 3) | 7/7 (runs: 7, 7, 7) | 7/7 (runs: 7, 7, 7) |

The gain of the two-pass LLM and of the agent over the one-pass LLM is in the needs review class: all 7 against 3. Four of those are the treatment labels of ANB020-004 that the SAP's appendix renames. On the other three classes the three systems are within one component of each other.

## Status correct, by trial

| Trial | Components | General-purpose LLM | Two-pass LLM | Traceability agent |
| --- | ---: | --- | --- | --- |
| ANB020-004 | 64 | 58.3/64 (runs: 59, 58, 58) | 62.0/64 (runs: 61, 63, 62) | 62/64 (runs: 62, 62, 62) |
| TARVA | 7 | 5/7 (runs: 5, 5, 5) | 5.3/7 (runs: 5, 6, 5) | 5/7 (runs: 5, 5, 5) |
| APRIL | 11 | 9.3/11 (runs: 9, 10, 9) | 9.3/11 (runs: 10, 9, 9) | 10/11 (runs: 10, 10, 10) |

The gain from the second call is on ANB020-004, which supplies 64 of the 82 components. On TARVA every system misses the same two rows, which the sign-off request lists as an open point. On APRIL the agent has 10 of 11 in each run and the two LLM systems 9 or 10. The conflict check was written after reading ANB020-004's missed cases, so its value on other plans is unproven.

## By output type

| Output type | Components | General-purpose LLM: status | General-purpose LLM: passages | Two-pass LLM: status | Two-pass LLM: passages | Traceability agent: status | Traceability agent: passages |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| table | 57 | 51.3/57 (runs: 51, 52, 51) | 76.7/88 (runs: 77, 76, 77) | 53.3/57 (runs: 54, 54, 52) | 80.3/88 (runs: 79, 82, 80) | 54/57 (runs: 54, 54, 54) | 77.3/88 (runs: 77, 78, 77) |
| figure | 8 | 5/8 (runs: 5, 5, 5) | 12.3/19 (runs: 13, 12, 12) | 7/8 (runs: 7, 7, 7) | 13/19 (runs: 13, 13, 13) | 6/8 (runs: 6, 6, 6) | 14.0/19 (runs: 13, 15, 14) |
| listing | 17 | 16.3/17 (runs: 17, 16, 16) | 16.7/20 (runs: 18, 16, 16) | 16.3/17 (runs: 15, 17, 17) | 17.3/20 (runs: 15, 19, 18) | 17/17 (runs: 17, 17, 17) | 18/20 (runs: 18, 18, 18) |

The figure row has 8 components and the listing row 17, so only the table row is large enough to read alone.

## What each part of the agent contributes

| Configuration | Support statuses correct | Reference passages found | What it shows |
| --- | --- | --- | --- |
| General-purpose LLM, one pass | 72.7/82 (runs: 73, 73, 72) | 105.7/127 (runs: 108, 104, 105) | Whole SAP in context, no tools, no check of quotations. |
| Two-pass LLM | 76.7/82 (runs: 76, 78, 76) | 110.7/127 (runs: 107, 114, 111) | The one pass, then the conflict check. No tools and no second attempt. |
| Agent, retrieved passages only | 73/82 | 98/127 | The earlier design: the model sees only what search returns. One run at commit 16c2946. |
| Agent, whole SAP, no conflict check | 71/82 | 109/127 | Whole-SAP reading with quotation checks, lookups, and a second attempt, and no second pass. One run at commit 16c2946. |
| Agent, whole SAP and conflict check | 77/82 (runs: 77, 77, 77) | 109.3/127 (runs: 108, 111, 109) | The full agent. |

The two agent ablations ran once each at commit 16c2946, before the review. The code they use has not changed since: neither makes the second call. Without the conflict check the agent scores 71, below the one-pass LLM's 72 to 73, so on these trials the agent's lookups, quotation checks, and second attempt add no status accuracy by themselves. Estimated API cost for one run of 82 components: general-purpose LLM $2.06 to $2.08 (82 calls), two-pass LLM $2.98 to $3.25 (141 to 144 calls), agent $4.10 to $4.13 when the SAP is already in the prompt cache and $5.98 from a cold cache (179 to 182 calls).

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

Numbers are correct statuses out of 82, one per run. Rows up to "Before the rulings" are scored against the references as they stood at the time. The rows after it use the references rechecked on November 29. Every change to the systems was made after reading mistakes on these same components, so these are tuning numbers. The sentence added in the last row was written after the row above it showed the check dismissing the appendix labels of one development trial. The held-out trials are the test.

## Components the agent still gets wrong (5)

| Component | Kind | Trial | Reference answer | Agent answered |
| --- | --- | --- | --- | --- |
| Intervention arm (N=) | table_column | APRIL | supported | partially_supported, partially_supported, supported |
| Actual plot will have x- and y-axes and time points modified according to actual study data | footnote | ANB020-004 | supported | not_found_in_supplied_sap, partially_supported, partially_supported |
| At 26 weeks, mean (sd) | table_row | TARVA | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| At 52 weeks, mean (sd) | table_row | TARVA | partially_supported | not_found_in_supplied_sap, not_found_in_supplied_sap, not_found_in_supplied_sap |
| Mean Eosinophil Counts (units) | figure_axis | ANB020-004 | partially_supported | supported, supported, supported |

Listed when the agent was wrong in at least two of its three runs. The APRIL arm column, the two TARVA rows, and the plot note are among the points the sign-off request asks a person to decide. On the two TARVA rows every system answers not found in every run, and the ruling on silence supports that answer, so these two may be errors in the reference and not in the systems. On the (units) axis and the plot note the two AI annotators disagreed.
