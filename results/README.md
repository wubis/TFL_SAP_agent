# Results

Each folder holds the scored output of one set of runs and the summary each run command wrote (settings, statuses, token usage, estimated cost). The November 15 folder holds `evaluation.json` and `evaluation.md` from `benchmark/evaluate.py`. The later folders hold `spec.json` and `report.md` from `benchmark/development_report.py`. These files hold counts, and the later reports also list the label, the reference answer, and the agent's answers for the few development components the agent gets wrong.

Run files and prompt logs are not stored here because they contain SAP text whose redistribution status is unverified. Each run file records its settings and the fingerprint of the code that produced it.

| Folder | What ran |
| --- | --- |
| `development-2026-11-15/` | The agent, the general-purpose LLM, and keyword search on the three development families. First runs against the live API. |
| `development-2026-11-29/` | Three runs each of the agent and the general-purpose LLM on the pushed code (`confirm_*`), the three earlier runs of each from before the review fixes (`final_*`), and one run each of two agent ablations. `spec.json` names the runs, `report.md` is the scored report from `benchmark/development_report.py`, and `run-summaries/` holds each run's settings, statuses, token usage, and estimated cost. |

| `development-2026-11-29-rulings/` | After the rulings of November 29: three runs each of the agent and the general-purpose LLM on the code as pushed (`r3_*`), and one run each of two agent ablations, scored against the rechecked references. `run-summaries/` also holds the summaries of the runs made with the second wording of the rule text (`r2_*`). |

The report in `development-2026-11-29/` was scored against the references as they stood before the recheck. Do not regenerate it: the scorer would now use the rechecked references.

`development-latest.json` is the newest report as data. The demo page's Results view reads it.
