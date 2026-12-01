# Sign-off request: benchmark revision of November 29, 2026

## Outcome, December 1, 2026

Richa Singh reviewed the reference answers on December 1, 2026. Her decisions are in [`review-2026-12-01.json`](review-2026-12-01.json) and are applied to the development references with `benchmark/apply_review.py`. On the seven changes below:

| # | Component | Proposed by the AI recheck | Decided |
| --- | --- | --- | --- |
| 1, 2 | APRIL arm columns | supported | Not changed: partially supported, as on main |
| 3, 4 | TARVA mean (sd) rows | partially supported | Not changed: needs review, as on main |
| 5 | ANB020-004 plot note | supported | Not found, with the reviewer's reason |
| 6 | ANB020-004 Patient No./Treatment | supported | Not changed: partially supported, as on main |
| 7 | ANB020-004 FEV1 footnote | needs review | Needs review, with the reviewer's reason |

Her sign-off of the three development families is recorded in `data/source-manifest.json`, dated December 1, 2026. The team confirmed on December 1, 2026 that her annotations are the ground truth, which settles rows 3 and 4: the TARVA mean (sd) rows are needs review.

Her file records status changes. It does not say whether she approved the wording of the guide texts in section 1 or the two proposed conventions in section 4, so those still need an explicit decision. Until the conventions are approved they are not in force: no system is sent them, no reviewer can record them, and no reference may use them. Section 3 of the annotation guide now records how the review settled each open point. The sections below are the request as it was sent.

## The request

This sheet lists every change to the answer key and to the text that defines it, so a teammate can approve or correct each one. Nothing here is in force until that is done.

Who should decide: a teammate who did not write these annotations and is not tuning the agent. Please decide each item from the SAP, the shell, and the rulings, before looking at any system's scores. Section 5 gives the effect of each open choice on the scores. Read it last.

How the changes were made: two AI annotators who saw no system output rechecked all 82 development references independently, and an AI adjudicator reconciled them. No person has checked the result. The log for each trial is in `benchmark/development/<trial>/recheck-2026-11-29.jsonl`, with both annotators' answers and the adjudicator's reason for every record.

To record a decision, write your name, the date, and "approve" or the corrected status beside each item, and commit the sheet. Then sign off each trial with `python3 benchmark/sign_off.py --family <ID> --reviewer "<name>" --date <YYYY-MM-DD>`.

## 1. The texts

| Item | File | Decision |
| --- | --- | --- |
| The two-finding rule and the five rulings on recurring cases | `benchmark/annotation-guide.md`, sections "Decide the status from two findings" and "Rulings on recurring cases" | |
| Definitions of claim, absence, conflict, and unfilled slot | `benchmark/terminology.md` | |

The same rule text is given to every system in `traceability/rubric.py`. If you change the guide, the rule text has to change with it, and `tests/test_benchmark_rulings.py` fails until it does.

## 2. Seven changed references

| # | Component | Label | Before | After | Ruling applied | Annotators | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | APRIL `TABLE-APP3:intervention-arm` | Intervention arm (N=) | partially supported | supported | unfilled slot | both: supported | |
| 2 | APRIL `TABLE-APP3:control-arm` | Control arm (N=) | partially supported | supported | unfilled slot | both: supported | |
| 3 | TARVA `TABLE-S4:week-26-mean-sd` | At 26 weeks, mean (sd) | needs review | partially supported | two findings | both: partially supported | |
| 4 | TARVA `TABLE-S4:week-52-mean-sd` | At 52 weeks, mean (sd) | needs review | partially supported | two findings | both: partially supported | |
| 5 | ANB020-004 `FIGURE-14.4.2.1:illustrative-plot-note` | Actual plot will have x- and y-axes and time points modified ... | partially supported | supported | figure note | one supported, one partially supported | |
| 6 | ANB020-004 `LISTING-16.2.6.2:patient-treatment` | Patient No./Treatment | partially supported | supported | listing column | both: supported | |
| 7 | ANB020-004 `CHALLENGE-FEV1:invented-minimum` | Omit visits with fewer than five observed participants ... | not found | needs review | general rule against a footnote | both: needs review | |

Rows 3 and 4 need the closest look. The review of the pull request found them inconsistent with a ruling, and it is right that the two cannot both stand as written. See point 3 below.

## 3. Six points the rulings leave open

The amended guide and the recheck each had to settle a point the rulings do not state. Each one changes how some record is scored.

1. The line between a conflict and silence. The guide says a rule that prescribes all, every, or only something leaves no room for a label that departs from it, and a list that omits an item is silent about that item. Row 7 rests on this: "at all time points where assessment is done" against a footnote that omits visits. Decision:

2. A count slot where the SAP names the arm and the analysis set and does not say whether the header count is the randomised or the analysed number. The recheck recorded such a column as supported (rows 1 and 2). The other reading is partially supported, which is what the records said before. Decision:

3. A row that names a visit and a statistic, where the SAP prescribes the visit and is silent on the statistic (rows 3 and 4). The recheck recorded partially supported, because the label itself states the visit and the SAP provides for it. The ruling on silence says that when the SAP says nothing about a statistic the status is not found, and the shared rule text treats a statistic row's visit as the item the claim applies to and not as the claim. Read that way the rows are not found. The adjudicator recorded "real doubt" on exactly this. The two readings cannot both be right, and the recheck's answer is the one that departs from the ruling's wording. My recommendation is not found, and I have not made that change, because it would alter the answer key after the systems' answers were known. Decision:

4. A listing column whose variable the SAP defines only for another output. The texts treat that as a relevant mention, so the column is not found. Decision:

5. A figure note that is part claim and part styling (row 5). The recheck recorded it as supported with no convention, because a convention is recorded only for a component with no SAP evidence. The annotators disagreed on this record. Decision:

6. Identifier and layout columns of a listing, and figure styling, rest on a display convention. A convention must be on the approved list to be recorded, so two are proposed in section 4. Decision:

## 4. Two proposed display conventions

Both are in `benchmark/display-conventions.json` with `"status": "proposed"` and `"applies_to": "all_shells"`.

| Convention | Scope | Decision |
| --- | --- | --- |
| `listing-identifier-columns` | Listing columns that identify or lay out a record, such as the subject ID, the site, or the visit date. A column that shows a derived value, a flag, or population membership is not covered. | |
| `figure-styling` | Notes about how a figure is drawn that change neither the numbers shown nor which data appear: colours, line styles, symbols, offsets. What is plotted, what the error bars mean, which population is shown, and which visits appear are not styling. | |

No development reference records either convention today. They matter for the held-out trials and for reviewers' corrections.

## 5. What each open choice does to the scores

Read this after deciding. The counts are statuses correct of 82, from the runs in `results/`.

- Point 3, rows 3 and 4: in every run made so far, the agent, the general-purpose LLM, and the two-pass LLM all answer not found on both rows. Recording the rows as not found would add two to every system's count in every run and change no comparison between systems. Recording them as partially supported, as now, counts both rows as misses for every system.
- Point 2, rows 1 and 2: the systems answer supported in some runs and partially supported in others on these two columns, so either reading leaves a run-to-run difference of up to two components on APRIL for each system.
- Rows 5 and 6 and the four statuses that changed in the systems' favour: the report in `results/` gives the same runs scored against the references as they were before the recheck, so the size of the effect of the whole revision is on record.

## 6. Held-out references

The held-out references were written under the earlier guide and were not opened for this revision. Before the freeze, someone who is not tuning the agent has to recheck them under whatever text is approved here.
