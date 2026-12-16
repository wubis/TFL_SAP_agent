# Checks on the held-out trials, written before any of them is run

December 8, 2026. The evaluation of December 2 ran once and stands as recorded. What follows is exploratory work after it, on trials that have been open since that day. Nothing here changes a file of the evaluated systems.

## What was known when this was written

- The held-out results of December 2 in total and by reference status: the agent 73 of 82, the two-pass LLM 74, the one-pass LLM 73, and for every system 59 of 60 supported labels and 8 of 14 partially supported labels.
- The retrieval experiments of December 3, which counted reference passages on the held-out trials.
- No held-out answer, and no label a system got wrong on those trials, was read to design what is tested here. The designs were made from published work and from the development trials.

## What was tried on the development trials

All on the 82 development labels. Reports are in `development/`.

| Change | Development result | Taken to held-out |
| --- | --- | --- |
| Reranker in front of the agent's first candidates, agent on retrieved passages | 66 statuses correct with it, 71 without, one run each. First candidates hold 81 of 121 reference passages with it and 78 without. | Yes: development cannot show an effect, because BM25 already finds most passages there. |
| Element ledger in the first call | 76 and 71 in two runs, against 78, 77, 75 for the two-pass LLM. Code lowered a finding once in 164 answers. | No. |
| Audit of supported answers from the cited passages alone | Agent 77, 77, 76 becomes 78, 79, 78. Two-pass LLM 78, 77, 75 becomes 77, 75, 76. Over six runs it corrected 8 labels and wrongly lowered 5. | Yes. |
| The audit with a second look in the whole SAP | Agent 77, 78, 77. Two-pass LLM 76, 75, 76. | Yes, as a second row. |

## The checks, each run once

1. The audit applied to the three recorded runs of December 2: the agent's, the two-pass LLM's, and the one-pass LLM's. The first answers are the recorded ones, so the only thing that differs is the audit. The agent with the audit is the main row, because it did best on development.
2. The same three with the second look added.
3. The agent on retrieved passages, once with BM25 first candidates and once with the reranker.

Measures: statuses correct of 82, by reference status, labels fixed and broken against the same run without the change, and reference passages found.

## What is expected

The audit should get more of the 14 partially supported labels right than 8 and fewer of the 60 supported labels right than 59. The net change is not predicted. On 82 labels, a net change of fewer than 6 with no losses cannot be told from chance by an exact sign test, so a change of 2 or 3 will be reported as a direction and no more.

The reranker should raise the reference passages the agent cites from retrieved passages. Whether statuses change is not predicted.

## Cost

About $6 for the audits and about $16 for the two agent runs, estimated from the development runs.
