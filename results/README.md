# Results

Each folder holds the scored output of one set of runs and the summary each run command wrote (settings, statuses, token usage, estimated cost). The November 15 folder holds `evaluation.json` and `evaluation.md` from `benchmark/evaluate.py`. The later folders hold `spec.json` and `report.md` from `benchmark/development_report.py`. These files hold counts, and the later reports also list the label, the reference answer, and the agent's answers for the few development components the agent gets wrong.

Run files and prompt logs are not stored here because they contain SAP text whose redistribution status is unverified. Each run file records its settings and the fingerprint of the code that produced it.

| Folder | What ran |
| --- | --- |
| `development-2026-11-15/` | The agent, the general-purpose LLM, and keyword search on the three development families. First runs against the live API. |
| `development-2026-11-29/` | Three runs each of the agent and the general-purpose LLM on the pushed code (`confirm_*`), the three earlier runs of each from before the review fixes (`final_*`), and one run each of two agent ablations. `spec.json` names the runs, `report.md` is the scored report from `benchmark/development_report.py`, and `run-summaries/` holds each run's settings, statuses, token usage, and estimated cost. |

| `development-2026-11-29-rulings/` | After the rulings of November 29: three runs each of the agent and the general-purpose LLM on the code as pushed (`r3_*`), and one run each of two agent ablations, scored against the rechecked references. `run-summaries/` also holds the summaries of the runs made with the second wording of the rule text (`r2_*`). |

| `development-2026-11-30-implementation/` | After the review of the pull request, without the benchmark revision: three runs each of the agent, the two-pass LLM, and the general-purpose LLM (`a1_*`), scored against the references as they are on main. `report.json` holds the report as data. |
| `development-2026-11-30-rulings/` | The same code with the benchmark revision: three runs each of the agent and the two-pass LLM (`r5_*`) and of the general-purpose LLM (`r4_base_*`), scored against the rechecked references. `run-summaries/` also holds the runs made with the first wording of the stricter conflict check (`r4_agent_*`, `r4_two_*`). The two agent ablations in its report are the runs of `development-2026-11-29-rulings/`. |
| `development-2026-12-01-reviewed/` | Three runs each of the agent, the two-pass LLM, and the general-purpose LLM at commit `842b466` (`r6_*`), where proposed display conventions are out of force, scored against the development references as Richa Singh's review of December 1 left them. The ablation rows score the runs of the two folders above against the same references. |
| `conflict-probe/` | The conflict check on a fictional SAP with seven true conflicts and eleven traps, three calls per case. The SAP and the cases are in `benchmark/conflict-probe/`. |

The `a1_*` runs record commit `f9a20a7`, a temporary commit that was not pushed. The files every system runs are the same in it as in commit `357092a` of this branch, which removed the benchmark revision in the same way. A report is scored against the references in the checkout that built it. The report in `development-2026-11-30-implementation/` was built with the references on main, and the reports in the two `-rulings` folders with the rechecked references. Build each one again only from a checkout that holds the references it names.

The report in `development-2026-11-29/` was scored against the references as they stood before the recheck. Do not regenerate it: the scorer would now use the rechecked references.

`development-latest.json` is the report the demo page's Results view reads. It is the report of `development-2026-12-01-reviewed/`, which is scored against the references as reviewed on December 1. The report of `development-2026-11-30-implementation/` is scored against the references as they were before the revision.
