# One more check on the held-out trials, written before it is run

December 9, 2026. This adds one check to `held-out-plan.md`. It is exploratory in the same way.

## What is tested

`traceability/exemplars.py`: the two-pass LLM, with six reviewed labels of other trials shown beside each component. The examples are the 82 development references, written by `benchmark/make_examples.py`. They hold a label, its context, and the reviewer's status and reason, and no SAP text. An example from the trial being assessed is never shown.

## What was known when this was written

- The held-out totals of December 2 and of the checks of December 8, and the IDs of the labels those checks fixed and broke.
- No held-out answer and no held-out label a system got wrong was read to design this.

## Development result

One run, in which each trial's labels saw examples from the other two development trials only: 75 of 82, against 78, 77, and 75 for the two-pass LLM. Against the first of those runs it fixed 1 label and broke 4. Most development labels belong to one trial and so had 18 examples to draw on. On held-out every label has all 82.

## The check

One run on the three held-out trials. Measures: statuses correct of 82, by reference status, and labels fixed and broken against the recorded two-pass run of December 2.

## What is expected

Development gives no reason to expect a gain. The run is made because the examples are the one thing here that a model without this project's reviewed labels cannot have, and because held-out is where they are all available. A net change of fewer than 6 with no losses will be reported as a direction and no more.

## Cost

About $6.
