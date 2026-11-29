# Conflict check probe

18 cases on a fictional SAP, 3 calls each, `claude-opus-5-5` at medium effort. The SAP and the cases are in `benchmark/conflict-probe/`.

- True conflicts reported: 21 of 21 calls. 7 of 7 cases were reported on every call.
- Traps left alone: 33 of 33 calls. 11 of 11 cases were left alone on every call.
- Calls without a usable answer: 0.
- Differences the model reported that a check set aside: none.

| Case | Label | What it tests | Expected | Found on each call |
| --- | --- | --- | --- | --- |
| conflict-group-label | Low dose (N=XX) | true conflict | conflict | conflict, conflict, conflict |
| conflict-listing-order | Sorted by visit date and then by participant number. | true conflict | conflict | conflict, conflict, conflict |
| conflict-time-origin | Time since first dose (weeks) | true conflict | conflict | conflict, conflict, conflict |
| conflict-population | Full Analysis Set | true conflict | conflict | conflict, conflict, conflict |
| conflict-unit | Hemoglobin (g/dL) | true conflict | conflict | conflict, conflict, conflict |
| conflict-exception-for-another-analysis | Velmarin (pooled) (N=XX) | true conflict beside an exception for another analysis | conflict | conflict, conflict, conflict |
| conflict-exception-for-another-output | Sorted by decreasing frequency in the Velmarin 20 mg group. | true conflict beside an exception for another output | conflict | conflict, conflict, conflict |
| trap-other-visit | Week 12 | rule for another visit and endpoint | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-other-endpoint | LS mean (SE) | rule for another endpoint | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-other-population | Safety Set | rule for another population | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-other-analysis | Geometric mean (CV%) | rule for another analysis | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-exception-population | Per Protocol Set | exception that resolves the difference | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-exception-order | Sorted by decreasing frequency in the Velmarin 20 mg group. | exception that resolves the difference | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-same-in-other-words | Creatinine (umol/L) | same value in other words | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-silence | Dashed line: Placebo | the SAP is silent | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-context-only | n | value that belongs to another component | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-exception-group-label | Velmarin (pooled) (N=XX) | exception that resolves the difference | no_conflict | no_conflict, no_conflict, no_conflict |
| trap-other-analysis-time-origin | Time since first dose (weeks) | rule for another analysis | no_conflict | no_conflict, no_conflict, no_conflict |

The cases were written by the authors of the check. The probe shows how the check behaves on these patterns. It does not estimate how often real SAPs produce them.
