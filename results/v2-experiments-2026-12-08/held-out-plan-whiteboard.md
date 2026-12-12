# One more check on the held-out trials, written before it is run

December 12, 2026. This adds one check to `held-out-plan.md` and `held-out-plan-examples.md`. It is exploratory in the same way.

## What is tested

`traceability/whiteboard.py`, with the small model `claude-haiku-5-5` as every agent. Four survey agents read the SAP and post notes to a shared whiteboard, code keeps a note only when its quotation is on the page it names, and each label's agent reads the notes most like its label and can add to them. The comparison is the two-pass baseline run with the same small model and no whiteboard.

The design follows the swarm section of Buehler, "By Their Own Making" (MIT, preprint of December 10, 2026): agents with different roles that coordinate only through a shared board, and a check outside the model on what stays on it. Two parts of that work are not reproduced: the agents there retrain their own weights each round, and their referee is a physics simulator.

## What was known when this was written

- The held-out totals of December 2, 8, and 9, and the IDs of the labels those checks fixed and broke.
- No held-out answer and no held-out label a system got wrong was read to design this.

## Development results

| | Statuses correct, of 82 | Reference passages found, of 121 | Labels with complete evidence, of 66 | Quotations not on the cited page |
| --- | --- | --- | --- | --- |
| Large model, two-pass | 78, 77, 75 | 107, 108, 107 | 54, 55, 54 | 0, 0, 0 |
| Large model with the whiteboard | 76 | 107 | 54 | 0 |
| Small model, two-pass | 58, 57, 62 | 81, 86, 82 | 39, 42, 37 | 24, 24, 35 |
| Small model with its own whiteboard | 57, 53 | 94, 90 | 46, 42 | 5, 7 |
| Small model with the large model's whiteboard | 52, 57 | 88, 97 | 45, 48 | 5, 8 |

For the large model the whiteboard changed nothing. Its label agents offered 242 notes and 9 were new. For the small model the whiteboard raised the evidence measures and cut the quotations that are not on their page, and it did not raise statuses correct.

## The check

Two runs of each of two arms on the three held-out trials, all with `claude-haiku-5-5`: the two-pass baseline, and the whiteboard with the small model's own survey. Measures: reference passages found of 147, labels with complete evidence of 76, quotations not on the cited page, and statuses correct of 82.

The large model with the whiteboard is not run on held-out. It changed no measure on development, a run costs about $9, and each further look at these trials has a cost of its own.

## What is expected

With the whiteboard the small model should find more reference passages and give fewer quotations that are not on their page. Statuses correct should not rise and may fall by a few.

## Cost

About $1.
