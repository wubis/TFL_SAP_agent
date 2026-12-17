# Reading budget: development result

Run on December 17, 2026, as fixed in `development-plan.md`, at the commit in `commit.txt`. Two runs of the agent in retrieved context on the three development trials, and for each agent run three plain runs of one call per component with no tools (`traceability/fixed_passages.py`). All with `claude-opus-5-5` at effort medium. The held-out trials were not touched.

## Result

| Arm | What it reads | Statuses correct, of 82 | Reference passages found, of 121 | Complete evidence, of 66 |
| --- | --- | --- | --- | --- |
| Agent, retrieved context | 8 keyword passages, then its own lookups | 69, 67 | 100, 96 | 52, 49 |
| Plain call, first 8 | the 8 keyword passages the agent starts from | 62, 61 | 69, 67 | 29, 29 |
| Plain call, same count | as many keyword passages as the agent was shown | 60, 62 | 82, 78 | 42, 39 |
| Plain call, same passages | exactly the passages the agent was shown | 71, 70 | 94, 89 | 50, 46 |

The agent was shown about 16 passages a component (1,348 and 1,345 in all, about 93,000 words a run) after 188 and 179 lookups. The `same count` arm read the same number of passages and about the same number of words. The `first 8` arm read 656 passages and about 48,000 words.

## Against the plan

1. The agent's choice of reading helps. The agent is 9 and 5 labels above `same count`, and the plan asked for 3 in both pairs. It also finds 18 more reference passages in each pair. Fixed and broken labels against the agent: 2 and 11 in the first pair (exact sign test p = 0.02), 3 and 8 in the second (p = 0.23).
2. The loop adds nothing beyond the reading. A plain call that is handed the agent's passages scores 2 and 3 labels above the agent, not below. The plan asked for the agent to be 3 above.

So the value of the agent under a reading limit is in what it gathers. One call that reads what the agent gathered judges it at least as well as the agent does.

## What this does and does not show

With the whole SAP in context the same systems score 73 to 77 on these trials, above every arm here. None of the development SAPs is too long to send whole, so the limit in this comparison is set by us. The result says what to expect when a SAP is too long: fixed keyword retrieval loses 5 to 9 labels to the agent's own search at the same amount of reading.

The fixed choice here is keyword search alone. A reranker or hybrid search as the fixed choice was not run and could close part of the gap. The agent may retry a rejected answer once and the plain call may not. The plain call's quotations are checked against the page, and the agent's against the passage it cites. Two runs on 82 labels are repeats on the same labels, and components of one trial are not independent.

## Cost

Estimated $42.97: $15.91 for the two agent runs and $27.06 for the six plain runs. The plan estimated $21. The plain runs cost more than estimated because each call writes its own passages to the prompt cache and none is read back, and because the answer, not the reading, is most of the cost of a call. On the largest trial the six plain runs stopped at their spending limit with 2 to 8 components left. Those components were run afterwards with the same settings and added.

## Files

`runN/` holds the summaries of each arm and the comparison of the three plain arms with the agent from `benchmark/compare_runs.py`. Summaries named `-rest-` are the components run after the spending limit. The run files hold SAP text and are not committed.
