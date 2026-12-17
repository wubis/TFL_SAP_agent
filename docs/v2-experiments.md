# Experiments after the evaluation: reranker in the agent, ledger, audit, reviewed examples, shared whiteboard

This is exploratory research and no part of it is an upgraded agent. The checks on the held-out trials were run by the AI session that develops the systems, on the instruction of one team member and without the agreement of the whole team beforehand. They do not change the evaluation of December 2. They do mean that those three trials can no longer give an independent score to a system built with these results in view. Until the team decides whether and how to use them, nothing here belongs in the results of the evaluation report or on a slide as a finding about the systems.

December 8, 9, and 12, 2026. Five changes were built beside the evaluated systems and tested: the language model reranker in front of the agent's first candidates, an element ledger in the first call, an audit of supported answers, reviewed examples from other trials shown with each label, and a whiteboard shared by the agents of one trial. No file of the evaluated systems was changed, and the evaluation of December 2 stands as recorded.

Four of the five were run on the held-out trials (the ledger was not, and the whiteboard only with the small model), and none raised the number of statuses correct above the two-pass LLM's 74. Three results are worth keeping. With the reranker the agent on retrieved passages was shown nearly twice as many reference passages on held-out and made a quarter fewer lookups. Its statuses, 73 of 82 against 71 in one run of each, are not evidence that it judges better. The audit does not make statuses more accurate, and it marks the supported answers most likely to be wrong. And across six designs the same eight held-out labels account for nearly every mistake, so the limit on these trials is those labels and not the design.

## Why these changes

The evaluated systems are within one correct status of each other on held-out, 73 to 74 of 82 in one run of each, and each calls a partially supported label supported more often than it makes any other mistake: 8 of 14 partially supported labels right for every system. Published work on language models as judges describes the same pattern and suggests remedies. The abstracts of the papers below were read for this page. No number from inside a paper is quoted.

- Jain et al. find that language model judges accept valid outputs with a true positive rate above 96% and reject invalid ones with a true negative rate below 25%, and propose a minority veto in place of a majority vote ([Beyond Consensus, 2025](https://arxiv.org/abs/2510.11822)).
- Hu et al. find that language model evaluators "perform poorly under fine-grained attribution settings" ([Can LLMs Evaluate Complex Attribution in QA?, 2024](https://arxiv.org/abs/2401.14640)).
- Kamoi et al. built an entailment dataset in which real claims are often partially supported, split each claim into subclaims, and report that the split improves entailment models ([WiCE, 2023](https://arxiv.org/abs/2303.01432)).
- Eliav et al. guide a model to split a claim, find evidence for each part, classify each part, and then aggregate, and report better hallucination detection ([CLATTER, 2025](https://arxiv.org/abs/2506.05243)).
- Hu, Long, and Wang report "a trade-off between accuracy gains and the noise introduced through decomposition" ([Decomposition Dilemmas, 2024](https://arxiv.org/abs/2411.02400)).
- Kamoi et al. survey self-correction and conclude that it "works well in tasks that can use reliable external feedback", and that feedback from a prompted model alone has not been shown to work outside tasks suited to it ([When Can LLMs Actually Correct Their Own Mistakes?, 2024](https://arxiv.org/abs/2406.01297)).
- Jacob et al. find that rerankers improve at first as they score more documents and that their effectiveness then declines ([Drowning in Documents, 2024](https://arxiv.org/abs/2411.11767)). The retrieval experiments saw this on held-out, where the language model reranker found 99 reference passages from the top 50 and 92 from the top 100.
- Miller, and Bowyer, Aitchison, and Ivanova, write about uncertainty in evaluations of this size ([Adding Error Bars to Evals, 2024](https://arxiv.org/abs/2411.00640); [Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints, 2025](https://arxiv.org/abs/2503.01747)).

The ledger follows the work on splitting a claim. The audit follows the work on judges that accept too much, and its second look follows the finding that correction needs feedback that can be checked. The reviewed examples follow from what the remaining mistakes are: close calls about how the rule is read, which a reviewer settles the same way from trial to trial.

## What was built

| Module | What it does | Model calls for a label |
| --- | --- | --- |
| `traceability/rerank.py` | Gives the agent an index whose first candidates `claude-haiku-5-5` names from the BM25 top 50, and runs the agent's own loop. | One small call more |
| `traceability/ledger.py` | The two-pass LLM with a ledger: the first call lists each detail the label states with its own quotation, and code lowers a finding the entries do not bear out. | The same two |
| `traceability/audit.py` | Reads a run file. A second reader sees only the label and the passages a supported answer cited, and the status is lowered to partially supported when a detail has no passage. With `--family` and `--pdf`, an objection first gets a second look: a reader with the whole SAP may add a passage, code locates its quotation, and the audit is repeated. With `--flag-only` no status is changed and an objection is recorded beside the answer as a flag for the reviewer. | One more on each supported answer, and two more on each objection |
| `traceability/exemplars.py` | The two-pass LLM, shown six reviewed labels of other trials beside each component: the label, its context, and the reviewer's status and reason, with no SAP text. `benchmark/make_examples.py` writes the examples from the development references. An example of the trial being assessed is never shown. | The same two |
| `traceability/whiteboard.py` | The two-pass LLM with a whiteboard for each trial. Four survey agents with different roles read the SAP and post notes, code keeps a note only when its quotation is on the page it names, and each label's agent reads the 24 notes most like its label and can post three more. A note is the quotation, its page, and the SAP's section heading. Labels are assessed in rounds of eight, and a round's notes go on the board in input order when the round is over. | Four for a SAP, then the same two |

## How it was tested

Each change was tried on the 82 development labels first. What would be run on the held-out trials, and what was expected, was written to `results/v2-experiments-2026-12-08/held-out-plan.md`, for the examples to `held-out-plan-examples.md`, and for the whiteboard to `held-out-plan-whiteboard.md`, and committed before any of it was run. Each held-out check was then run once, except the small-model whiteboard comparison, whose plan named two runs of each arm. No held-out answer and no label a system got wrong there was read to design a change.

The audit was applied to runs that already existed, so the first answers are the same with and without it and the only difference is the audit.

## Reranker in the agent

The agent on retrieved passages, one run on each set of trials with BM25 first candidates and one with the reranker.

| | Development, BM25 | Development, reranker | Held-out, BM25 | Held-out, reranker |
| --- | --- | --- | --- | --- |
| Statuses correct, of 82 | 71 | 66 | 71 | 73 |
| Reference passages in the first 8 candidates | 78 of 121 | 81 of 121 | 43 of 147 | 82 of 147 |
| Reference passages the answers cite | 97 of 121 | 94 of 121 | 90 of 147 | 93 of 147 |
| Lookups the agent made | 176 | 182 | 208 | 157 |
| Model calls of the agent | 227 | 239 | 255 | 211 |
| Reranker calls, one for each label | 0 | 82 | 0 | 82 |
| Estimated cost | $7.83 | $7.90 | $8.50 | $7.75 |

On development the reranker changes little in what the agent is first shown, because BM25 already finds most passages there. It fixed one label and broke six (exact sign test, p = 0.12). Four of the six had the same reference passages in their first candidates in both runs, so most of that difference is the variation between two runs. On held-out the first candidates hold nearly twice as many reference passages and the agent makes a quarter fewer lookups. Those two are differences in what the agent was given and did, and each rests on one run. On statuses, two labels are fixed and none is broken, which a test cannot tell from chance (exact sign test, p = 0.5). One run of each arm cannot show that the reranker improves status accuracy, and on development the one run went the other way.

Counting the reranker's calls, the totals are 321 against 227 on development and 293 against 255 on held-out. The estimated cost includes them.

For comparison, the whole-SAP agent as evaluated has 77, 77, and 76 on development and 73 on held-out, where its answers cite 102 of the 147 reference passages. So in that one held-out run the agent on retrieved passages with the reranker has the same count as the whole-SAP agent on status and is behind it on evidence. Whether that holds needs more runs, and more runs on the held-out trials are for the team to decide. The reranker is a candidate for a SAP too long to send whole, which is when the agent falls back to retrieved passages.

`--max-usd` on `traceability.rerank` is one limit for the run. The agent's calls and the reranker's calls count toward it together, each at its own model's price, and the reranker starts no call once it is reached.

## Element ledger

Two runs on development gave 76 and 71 of 82, against 78, 77, and 75 for the two-pass LLM. The model kept its findings in line with its own entries, so code lowered a finding once in 164 answers. In the second run six listing columns were recorded as needing review because the entry for the item's population brought a conflict about the listing's population into every column. The ledger was not taken to held-out.

## Audit of supported answers

Statuses correct of 82. Development has three runs of each system and held-out has the recorded run.

| | As recorded | With the audit | With the audit and the second look |
| --- | --- | --- | --- |
| Agent, development | 77, 77, 76 | 78, 79, 78 | 77, 78, 77 |
| Two-pass LLM, development | 78, 77, 75 | 77, 75, 76 | 76, 75, 76 |
| Agent, held-out | 73 | 71 | 73 |
| Two-pass LLM, held-out | 74 | 72 | 73 |
| One-pass LLM, held-out | 73 | 67 | 71 |

On held-out the audit does what was expected to each class and the two effects cancel. For the agent, partially supported labels right go from 8 to 10 of 14, and supported labels right go from 59 of 60 to 55, or to 57 with the second look. The other two systems move the same way. The audit shifts mistakes from one kind to the other and does not remove them.

## The audit as a flag for the reviewer

An objection from the audit says more about where a mistake is than about what the status should be. `--flag-only` runs it that way: the answer stands as recorded and the objection is kept beside it.

| | Supported answers | Of them wrong | Audit objects, with second look | Of those wrong |
| --- | --- | --- | --- | --- |
| Agent, held-out | 65 | 6 | 4 | 2 |
| Two-pass LLM, held-out | 63 | 4 | 5 | 2 |
| One-pass LLM, held-out | 64 | 5 | 6 | 2 |
| Agent and two-pass LLM, development, six runs | 222 | 13 | 9 | 4 |

Between 6% and 9% of the supported answers are wrong on held-out. Of the supported answers the audit objects to, between a third and a half are wrong. So a flagged answer is several times as likely to be wrong as a supported answer taken at random: 2 of the agent's 4 flagged answers against 6 of its 65. Reviewer time was not measured. The audit catches 2 of the agent's 6 wrong supported answers and misses the other 4.

Disagreement between the three systems is a second flag, and it costs nothing more when all three have run. On held-out the three give the same status to 76 labels and the agent is right on 71 of them. They differ on 6, and the agent is right on 2.

## Commitment check

`traceability/commitments.py` is a second check of supported answers, built after the audit. Most wrong supported answers on development are labels where the reader found support for the parts of the label and missed one thing the label commits to, such as which population a count counts, or that two things are shown as one. The audit asks a second reader about this, and that reader sees the first reader's claim and rationale and only the cited passages. The commitment check shows its readers nothing the first reader wrote. One call sees the component and the output type, with the rule and no SAP, and lists every commitment the label makes. A second call sees the whole SAP and those commitments, and gives a page and a quotation for each or says the SAP does not specify it. Code locates every quotation on its page. A status is lowered to partially supported only when some commitments are specified and some are not. When none is specified the two readers disagree outright, so the status stands and the answer is flagged for a person. A quotation that is not on its page, or an answer that cannot be parsed, changes nothing. With `--flag-only` no status changes. The quotations the second call finds stay in the record as suggested evidence and are never added to the answer, so the evidence scores of the run it reads do not move.

It was run on December 17, 2026 on three new two-pass runs of the development trials, by a plan committed before the run. It did not pass. The two-pass runs scored 77, 77, and 77 of 82, and the checked runs 71, 74, and 75. In each run the check fixed the same two labels, the only wrong supported answers, and lowered 8, 5, and 4 right ones. Most of those lost on a commitment about the item, such as the population of a listing, where the reference accepts a general rule. As a flag it caught 5 of the 6 wrong supported answers over the three runs, and 18 of its 23 flags were on right answers. The held-out trials were not touched. The report is `results/commitment-check-2026-12-17/report.md`.

## Reading budget

`traceability/fixed_passages.py` is a plain call for the case where the SAP is not sent whole: one call per component, no tools, reading a set of passages fixed by code. It was compared with the agent in retrieved context on the development trials on December 17, 2026, by a plan committed before the run, in two runs. The agent scored 69 and 67 of 82. A plain call that read as many keyword passages as the agent was shown scored 60 and 62, and found 18 fewer reference passages in each run. A plain call that read exactly the passages the agent was shown scored 71 and 70. So the agent's search finds better reading than keyword search does at the same amount, and one call judges that reading as well as the agent's loop. With the whole SAP in context the systems score 73 to 77, above every arm, and no development SAP is too long to send whole. A reranker or hybrid search as the fixed choice was not run. The held-out trials were not touched. The report is `results/reading-budget-2026-12-17/report.md`.

## Reviewed examples

One run on each set of trials. On development each trial's labels saw examples from the other two development trials. On held-out every label could draw on all 82 development examples.

| | Two-pass LLM | Two-pass LLM with reviewed examples |
| --- | --- | --- |
| Development, of 82 | 78, 77, 75 | 75 |
| Held-out, of 82 | 74 | 74 |
| Held-out, partially supported labels right, of 14 | 8 | 9 |
| Held-out, not found labels right, of 6 | 5 | 4 |

On held-out the examples fixed one label and broke one. On development, against the first two-pass run, they fixed one label and broke four: two supported labels and one not-found label moved to partially supported, and one partially supported label moved to needs review. Eighty-two examples from three trials, most of them from one, are too few to carry a reviewer's reading to a new trial.

## Shared whiteboard

This follows the swarm section of Buehler, [By Their Own Making](https://www.alphaxiv.org/abs/2611.shared-representations-scientific-discovery) (MIT, preprint of December 10, 2026), of which sections 2.5.5, 2.6.1, and 2.6.2 and the code repository's description were read. There, 64 to 256 copies of a small model take four roles and coordinate with no central controller, by posting to a shared whiteboard. A proposal is kept when it improves the fit to the results of a physics simulator, and the agents' weights are updated as the rounds go on. The paper reports that the swarm without the whiteboard accepted no law term at all, and that every swarm result is from a single seed.

Three parts carry over to this task and were built: the shared board, the different roles, and a check outside the model on what stays on the board, which here is the check that a quotation is on its page. Two parts do not carry over: nothing here retrains a model, and no simulator can referee a status.

Statuses correct of 82, and the evidence measures. The small model is `claude-haiku-5-5` as every agent.

| | Statuses correct | Reference passages found | Labels with complete evidence | Quotations not on the cited page |
| --- | --- | --- | --- | --- |
| Development: large model, two-pass | 78, 77, 75 | 107, 108, 107 of 121 | 54, 55, 54 of 66 | 0, 0, 0 |
| Development: large model with the whiteboard | 76 | 107 | 54 | 0 |
| Development: small model, two-pass | 58, 57, 62 | 81, 86, 82 | 39, 42, 37 | 24, 24, 35 |
| Development: small model with its own whiteboard | 57, 53 | 94, 90 | 46, 42 | 5, 7 |
| Development: small model with the large model's whiteboard | 52, 57 | 88, 97 | 45, 48 | 5, 8 |
| Held-out: small model, two-pass | 67, 66 | 85, 79 of 147 | 33, 30 of 76 | 6, 13 |
| Held-out: small model with its own whiteboard | 61, 63 | 77, 78 | 28, 29 | 9, 14 |
| Held-out: large model, two-pass, as recorded | 74 | 97 | 40 | 0 |

For the large model the one whiteboard run is inside the range of the three two-pass runs on every measure in the table: 76 statuses correct against 75 to 78, 107 reference passages against 107 to 108, and 54 complete labels against 54 to 55. Its label agents offered 242 notes and 9 of them were new, because the survey had already posted the rest and the model reads the whole SAP anyway. It was not run on held-out.

For the small model the whiteboard raised the evidence measures on development and did not raise statuses. On held-out it raised neither: statuses fell by about four labels, and the evidence gain did not appear. In the second held-out run two of the four survey agents posted nothing for one trial.

Two things in the first version were changed after a review, and the rows above were made before the change. A note used to carry a sentence by the agent that posted it, saying what the passage meant. Code checked the quotation and could not check the sentence, so a wrong reading could pass from one agent to the next behind a real quotation. A note now holds only the quotation, its page, and the section heading. And with several workers, what a label's agent was shown depended on which earlier call had returned. Labels are now assessed in rounds: every label of a round reads the board as it stood before the round, and the round's notes are posted in input order afterwards, so the same answers give the same board with one worker or with four. One development run of the changed version with the small model gave 57 statuses correct, 90 reference passages found, 45 labels with complete evidence, and 7 quotations not on their page, in line with the first version.

The whiteboard pays off in the paper where agents hold different information and a simulator settles what is right. Here every agent can already read the whole SAP, so the board carries nothing new, and the only thing code can referee is whether a quotation exists, which is not what the systems get wrong.

## The same labels every time

Six designs have now been run on the held-out trials: the one-pass LLM, the two-pass LLM, the agent, the agent with the audit and second look, the agent on retrieved passages with the reranker, and the two-pass LLM with reviewed examples. Each makes 8 or 9 mistakes.

| Held-out labels | Count |
| --- | --- |
| Right in all six designs | 69 |
| Wrong in one or two of the six | 5 |
| Wrong in five or six of the six | 8 |

Six of those eight are partially supported in the reference, one is supported, and one is not found. Four of them are wrong in all six designs and four in five of the six. Together they are 44 of the 52 mistakes the six designs make, and no change tested here got more than four of them right. A system that took the right answer whenever any of the six designs had it would have 78 of 82.

The way past them is the one taken on the development trials in November, when the team's rulings on open questions were written into the shared rule text: a reviewer says what rule decides those labels, and the rule goes into the rubric. On held-out that would turn the test trials into development trials, so it needs a new trial to be tested on.

## What the numbers support

- No change tested here beats the evaluated systems on status accuracy on held-out. The best rows match their counts in one run each, and six designs land on 73 or 74 of 82.
- With no label broken, a system has to fix at least six before an exact two-sided sign test puts the difference beyond chance at the 5% level, and more when it also breaks some (eight fixed and one broken gives p = 0.04). The test counts only the labels that change and treats them as independent. The systems make eight or nine mistakes on held-out, so a real improvement of two or three labels cannot be shown on these trials. More labelled trials would do more for the next comparison than another change to a system.
- The remaining mistakes on development are close calls about how the reference reads a label, such as whether a combined column needs its own rule. A general method does not settle those. A second annotator would show how many of them two people would label the same way.

## What was not tried

The reading turned up more than was tested: a tournament over the BM25 top 100 for the reranker ([TourRank, 2024](https://arxiv.org/abs/2406.11678)), rewriting the search query with reasoning about it ([BRIGHT, 2024](https://arxiv.org/abs/2407.12883)), reading the SAP once into a typed list of populations, endpoints, visits, and methods and checking labels against that, and a set of deliberately altered labels with known answers to enlarge the benchmark. None of these is tested here.

## Limits

- The reranker comparison is one run for each arm on each set of trials. A run differs from the next by two or three labels, so 73 against 71 does not show a gain in accuracy.
- The held-out trials have been open since December 2 and were used on December 3 for retrieval. These checks are exploratory. `benchmark/exposure-record.json` records them.
- The audit and the second look use `claude-opus-5-5` at medium effort, the model of the systems. A cheaper model was not tried.
- Estimated cost of all the model calls: $79, of which $33 on held-out.

## Reproducing

```
python3 -m traceability.rerank --family FAMILY_ID --pdf sap.pdf --ocr --context retrieved \
  --components benchmark/development/FAMILY_ID/components.jsonl > agent-rerank-run.jsonl
python3 -m traceability.ledger --family FAMILY_ID --pdf sap.pdf --ocr \
  --components benchmark/development/FAMILY_ID/components.jsonl > ledger-run.jsonl
python3 -m traceability.audit --run agent-run.jsonl --family FAMILY_ID --pdf sap.pdf --ocr > agent-audited-run.jsonl
python3 -m traceability.whiteboard --family FAMILY_ID --pdf sap.pdf --ocr --board board.json \
  --components benchmark/development/FAMILY_ID/components.jsonl > whiteboard-run.jsonl
python3 benchmark/make_examples.py --out reviewed-examples.jsonl
python3 -m traceability.exemplars --family FAMILY_ID --pdf sap.pdf --ocr --examples reviewed-examples.jsonl \
  --components benchmark/development/FAMILY_ID/components.jsonl > exemplars-run.jsonl
python3 benchmark/compare_runs.py --run before:FAMILY_ID:agent-run.jsonl --run after:FAMILY_ID:agent-audited-run.jsonl
```

The reports and the cost of every run are in `results/v2-experiments-2026-12-08/`.
