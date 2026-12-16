# Development breakdown

Written by `benchmark/development_breakdown.py` from the committed development report of December 1, 2026 and the development components and references. It answers three questions of an outside review of December 16, 2026. Nothing here replaces a published figure.

## Status correct by trial, and with each trial weighted equally

The reported measure pools all 82 components: 64 of ANB020-004, 7 of TARVA, 11 of APRIL. The last column is a sensitivity measure: the share correct is taken within each trial, and the 3 shares are averaged. Each cell lists the runs.

| System | ANB020-004, of 64 | TARVA, of 7 | APRIL, of 11 | All components, of 82 | Pooled share | Equal-trial mean |
| --- | --- | --- | --- | --- | --- | --- |
| General-purpose LLM | 59, 59, 59 | 5, 5, 5 | 10, 10, 9 | 74, 74, 73 | 89.8% | 83.8% |
| Two-pass LLM | 63, 63, 62 | 5, 5, 5 | 10, 9, 8 | 78, 77, 75 | 93.5% | 83.7% |
| Traceability agent | 63, 63, 63 | 5, 5, 5 | 9, 9, 8 | 77, 77, 76 | 93.5% | 82.9% |

TARVA has 7 components, so one label there moves its share by 14.3 percentage points and the equal-trial mean by 4.8.

## Partially supported labels by trial and kind

22 development references have the status partially supported. A number in brackets is how many components carry that label.

| Trial | Kind | Labels | Count |
| --- | --- | --- | --- |
| ANB020-004 | figure axis | Mean Eosinophil Counts (units); Time (h) | 2 |
| ANB020-004 | listing column | Date of Spirometry or Peak Flow/Study Day; Patient No./Treatment | 2 |
| ANB020-004 | table row | Baseline (Pre-Bronchodilator); Mean (SD) (3); Median (3); Min, Max (3); Screening; n (3) | 14 |
| TARVA | none | | 0 |
| APRIL | table column | Control arm (N=); Effect size (95% CI) for intervention vs control*; Intervention arm (N=) | 3 |
| APRIL | table row | Quality of life by EuroQol Visual Analogue Scale (0-100) | 1 |

## SAP pages needed for the reference evidence

For each component, the smallest number of different SAP pages whose anchors satisfy every evidence group of its reference. Where a group accepts alternative anchors, the choice that needs the fewest pages is taken.

| Pages needed | ANB020-004 | TARVA | APRIL | All |
| --- | --- | --- | --- | --- |
| No reference evidence | 15 | 0 | 1 | 16 |
| 1 | 28 | 3 | 9 | 40 |
| 2 | 16 | 4 | 1 | 21 |
| 3 | 1 | 0 | 0 | 1 |
| 4 | 4 | 0 | 0 | 4 |

66 of 82 components have reference evidence, and 26 of those 66 need more than one page (39.4%). The count is a property of the references. No system is told which components need several pages.
