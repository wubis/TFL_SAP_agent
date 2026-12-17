# Evaluation Methods and Historical Results

**Current evaluation status.** Richa Singh reviewed all 164 records. All six families have signed reference answers in the [source manifest](../data/source-manifest.json). The December 2 evaluation remains the historical result. The [reproducibility repeat and exploratory hybrid comparison](../results/repeat-2026-12-17/README.md) supply new component-level predictions. The original predictions were lost. Sections below preserve dated development decisions, including proposals superseded by the final review in sections 5.10 and 8.

[Project overview](project-overview.md) · [Build guide for evaluation](build/05-evaluation-and-release.md) · [Known limitations](limitations.md)

**Status on November 15, 2026.** This draft holds the design, the scoring rules, the team's decisions on procedure, and the results that exist: keyword and hybrid retrieval, shell parsing, and the first agent and general-purpose LLM runs on the three development families. No person has reviewed a shell, no unmatched link has been adjudicated, and nothing has been run on held-out families. Sections that wait on those runs say so. Every number here was produced by a script in this repository from the original source documents.

**Status on November 29, 2026.** The agent and the general-purpose LLM were changed and rerun on the 82 development components, three runs each on the pushed code. Section 5.6 holds those results and replaces section 5.4 as the current development numbers. The reference answers are still AI-written and unsigned, no person has reviewed a shell, no unmatched link has been adjudicated, and nothing has been run on held-out families.

**Later on November 29, 2026.** The project received rulings on seven questions this report had listed as open. They were applied as section 5.7 describes: the retrieval rules that named development trials were replaced with a general one, the rulings were written into the shared rule text and proposed for the guides, the development references were rechecked by AI reviewers who saw no system output, and both systems were rerun. Section 5.7 holds the current development numbers. The guide changes and the reference changes await a teammate's approval, and the held-out references still follow the earlier guide.

Status on November 30, 2026. A teammate's review of the pull request found two faults in the conflict check and asked for a stricter evidence measure, a different treatment of uncertainty, and a two-pass LLM baseline. Section 5.8 describes the changes and the results with the references as they are on main. Section 5.9 gives the same code with the benchmark revision of November 29, which is proposed in its own pull request and awaits a teammate's sign-off. The main finding is new: a general-purpose LLM that makes the agent's second call scores within one component of the agent.

Status on December 1, 2026. Richa Singh reviewed the reference answers, and the team confirmed them as the ground truth. Section 5.10 applies her development decisions and gives the current development numbers, from runs made after two proposed display conventions were taken out of force. Some held-out answers were exposed to development that day, and section 8 sets out how that is handled. The team subsequently authorized the development session to apply her decisions under the waiver documented in section 8.

Status on December 16, 2026. An outside review of December 16, 2026 was checked claim by claim against the committed reports. Section 8 gained a subsection on readings of the held-out result that the numbers do not support, and sections 3, 5.10, and 8 gained corrections. No score changed.

## 1. Question

Can an agent link individual components of table, figure, and listing (TFL) shells to the statistical analysis plan (SAP) passages that support them, so reviewers can inspect the basis for each reporting specification?

## 2. Data

Six trial families, frozen on November 13, 2026 in the [source manifest](../data/source-manifest.json), split by whole family.

| Partition | Family | Shells | Components |
| --- | --- | --- | ---: |
| Development | ANB020-004 (`NCT03469934`) | FEV1 table, mean eosinophil profile figure, spirometry listing, one constructed FEV1 table | 64 |
| Development | TARVA (`NCT02128555`) | Table S4, MOXFQ walking/standing rows | 7 |
| Development | APRIL (`ISRCTN12368131`) | Appendix Table 3, continuous key secondary rows | 11 |
| Held out | MARCH-PFIC (`NCT03905330`) | Serum bile acid table and listing | 41 |
| Held out | E-SEE (`ISRCTN11079129`) | Summary table and mean profile figure | 33 |
| Held out | TAPS-2 (`NCT03975894`) | Table 4, birthweight row and headers | 8 |

`benchmark/coverage_report.py` counts the following in the 82 development records.

| Shell type | Components | | Reference status | Components |
| --- | ---: | --- | --- | ---: |
| Table | 57 | | supported | 35 |
| Listing | 17 | | partially supported | 22 |
| Figure | 8 | | not found in the supplied SAP | 16 |
| | | | needs review | 9 |

The status counts are those after the human review of December 1, 2026 (section 5.10). Before it, on main, they were 35, 23, 16, and 8. The AI recheck of November 29 (section 5.7) had proposed 39, 21, 15, and 7.

Each reference record can carry `challenge_cases` tags from the proposal's list. Five follow from the record and are filled by `benchmark/challenge_tags.py`. Three need an annotator's judgment. The review of December 1 assigned one of them to one development record.

| Challenge case | Development records | How it is tagged |
| --- | ---: | --- |
| Evidence across multiple sections | 25 | Derived from the record |
| Incomplete specification | 22 | Derived from the record |
| Unsupported footnote | 1 | Derived from the record |
| Convention-only component | 1 | Derived from the record |
| Alternative valid passages | 0 | Derived from the record |
| Paraphrased label | not yet tagged | Annotator |
| Similar analysis for a different population | 1 | Annotator |
| General convention with an endpoint-specific exception | not yet tagged | Annotator |

Also countable from the records: 37 components need more than one passage or claim, 9 have a needs-review reference status, and 6 have evidence on a scanned page. The review made the constructed FEV1 footnote a needs-review record and the ANB020-004 plot note the one unsupported footnote.

Unsupported footnotes, convention-only components, and alternative valid passages have one record or none. The team decided that constructed shells may be written for cases this thin, to a real SAP in a development family, before any agent output is looked at. The development set contains 75 components from authentic shells and seven from one constructed FEV1 table. Section 8 reports test coverage.

Six families is the final count unless a new family fills a gap. A rule in the [source notes](../data/README.md#adding-a-family-after-the-freeze) fixes the partition of any added family before its documents are opened.

Reference annotations were written and source-audited by AI annotators. ANB020-004 also had a blind second AI annotation, which agreed with the first on 16 of the original 20 statuses before reconciliation. Richa Singh checked the drafts against the SAPs and approved all three development families on December 1 and all three held-out families on December 2. The manifest records the approvals. The group accepted her decisions, including 20 corrected statuses.

## 3. Systems

| System | What it gets | What it does | State |
| --- | --- | --- | --- |
| Keyword search | Component label and context, the paired SAP | BM25 over 90-word SAP passages. Ranks passages. Assigns no status. | Run on development |
| Hybrid retrieval | The same | BM25 and embedding rankings combined by reciprocal rank fusion, with a local embedding model. | Run on development with two models |
| General-purpose LLM | One component, the whole paired SAP as text, display conventions | One model call. No tools, no quote check before the answer is accepted, no retry. Records the same two findings as the agent, and code derives the status. | Run on development, 3 runs |
| Agent | One component, the whole paired SAP as cached text, first candidates from BM25 as pointers, display conventions | One model with three lookup tools and a submit tool. It records two findings and code derives the status. Code locates every quotation on its cited page. At most 6 lookups and 2 submissions per component, then needs review. A second call checks answers that found support for a conflict with the SAP. | Run on development, 3 runs |
| Two-pass LLM | The same as the general-purpose LLM | The general-purpose LLM's one call, then the agent's conflict check on answers that found support. No tools, no lookups, and no second attempt at a rejected answer. It separates what the second call adds from what the agent's loop adds. The agent also differs in where the SAP is placed, in being shown BM25 first candidates, in its instructions, and in answering through a tool, so the comparison measures that whole package and not lookups alone. | Run on development, 3 runs |
| Assessor only | One component, the top candidates | One model call on retrieved candidates with a quote check and one retry. An ablation of the agent without lookups. | Written, not run |

All three language-model systems use the same model at the same effort, which the team confirmed for a fair comparison. Each logs the model, full prompt, output, and token usage of every call, and every run file records its settings and a fingerprint of the code that produced it. The settings to freeze are in `benchmark/evaluation-config.draft.json`. The limits of 8 first candidates, 6 lookups, and 2 submissions were set as defaults before any model run and have not been tuned on any family. The instructions, the two-finding rubric, the whole-SAP context, and the conflict check were all developed on the development families after reading mistakes there, as section 5.6 describes.

All three may answer not found in the supplied SAP after a documented search, and the record lists the searches that were run. A component that rests only on a display convention takes the same status with the convention ID and no SAP passage. The team adopted this rule on November 15, 2026, because the proposal measures correct abstention and the earlier assessor instruction made every such reference component unanswerable.

## 4. Measures

| Proposal requirement | Measure | Script |
| --- | --- | --- |
| Component identification, scored apart from retrieval | Parsed component IDs, kinds, and labels against the inventory | Comparison in section 5.1 |
| Retrieval on reference components | Citation anchors found and components with every evidence group covered, at 1, 5, and 10 candidates | `score_development_retrieval.py` |
| Link precision and recall | Proposed links that match a reference anchor, and reference anchors found | `score_development_mappings.py` |
| All required passages found | Components whose every evidence group is covered | same |
| Equivalent valid spans | Unmatched links ruled on blind by a person who built none of the systems, before they count as unsupported | `adjudication.py` |
| Support-status classification | Status accuracy and the reference-to-proposed confusion table | same |
| Citation accuracy | Quotations found verbatim at the cited location. With the SAP PDF supplied, the check is against the SAP page text and passage text is rebuilt from the SAP. A link whose source passage is missing, or whose quotation is not in it, is counted as unverified and never matched. | `evaluate.py`, `score_development_mappings.py` |
| Links that do not substantiate | Unmatched links after adjudication, and links on components whose reference has no evidence | `score_development_mappings.py` |
| Correct abstention | Reference not-found components answered not found, and those deferred with no link | same |
| Right context when similar language appears elsewhere | Every measure reported by tagged challenge case, plus the failure review of wrong population, endpoint, visit, and method links | `score_development_mappings.py`, section 7 |
| Baselines on the same materials | Keyword search and the general-purpose LLM, same SAP pages and components | `evaluate.py` |
| Reviewer time and corrections | Decisions, status changes, links added and removed, seconds per component | `reviewer_effort.py` |
| Unsupported links remaining after review | The mapping scorer applied to the assessments that stand after review | `score_development_mappings.py --reviews` |
| Held-out families, by shell type | Pooled and per-type tables for the held-out partition, under a frozen configuration | `evaluate.py --partition held_out` |
| Parsing-to-linking workflow as well as reference components | The same scorers on components produced by the shell readers | section 5.3 |

Evidence is measured at three levels, reported apart and for every system:

- Passage level. A link matches a reference anchor when it cites the same SAP page and its 90-word passage window contains the anchor. This says the right passage was found. It credits a quotation that sits in that passage beside the anchor.
- Quotation level. The link counts only when its own quotation overlaps the anchor.
- Verification. The quotation is whole words of the page it cites.

None of the three says whether the quoted words carry the claim. A verified quotation that overlaps no reference anchor may be a valid alternative or may be irrelevant, and a person has to adjudicate it (section 6a).

Uncertainty is reported without a confidence interval. Repeated runs of one component are not independent, and components of one trial share a SAP and its shells, so an interval that treats 82 components as independent draws would be too narrow, and three trials are too few for a bootstrap over trials. The reports give the range over runs, the difference for every run of one system against every run of another, the components only one system gets right by majority of its runs with an exact sign test on those, and the difference by trial.

## 5. Results on development data

### 5.1 Component identification

| Family | Shells read | Components in inventory | IDs, kinds, and labels reproduced | Context reproduced |
| --- | --- | ---: | ---: | ---: |
| ANB020-004 | Table, figure, listing (authentic) | 57 | 57 | 0 |
| ANB020-004 | Constructed FEV1 table | 7 | 7 | not compared |
| TARVA | Table S4 slice | 7 | 7 | 7 |
| APRIL | Appendix Table 3 slice | 11 | 11 | 11 |

The readers are written for these registered layouts, so this table shows that they reproduce the annotated inventory. It does not show how a reader would do on an unseen layout. For ANB020-004 the only context field that differs is the nearby-label list, which the reader fills with the same shell-wide labels for every component.

### 5.2 Keyword retrieval on reference components

Pooled over the three development families, 120 citation anchors and 66 components with citations.

| System | Candidates | Citation anchors found | Components with every evidence group covered |
| --- | ---: | --- | --- |
| BM25, text layer only | 1 | 27/120 (22%) | 9/66 (14%) |
| BM25, text layer only | 5 | 68/120 (57%) | 27/66 (41%) |
| BM25, text layer only | 10 | 83/120 (69%) | 39/66 (59%) |
| BM25 with OCR pages | 1 | 30/120 (25%) | 9/66 (14%) |
| BM25 with OCR pages | 5 | 71/120 (59%) | 28/66 (42%) |
| BM25 with OCR pages | 10 | 84/120 (70%) | 36/66 (55%) |

By family at ten candidates, text layer only: ANB020-004 65/95 anchors and 27/49 components, TARVA 6/11 and 4/7, APRIL 12/14 and 8/10.

Keyword search alone leaves about two in five components without complete evidence at ten candidates. OCR adds one anchor and loses three complete components, because scanned passages push text-layer passages below the cutoff.

Hybrid retrieval, text layer only, same components:

| System | Candidates | Citation anchors found | Components with every evidence group covered |
| --- | ---: | --- | --- |
| BM25 with `BAAI/bge-small-en-v1.5` | 1 | 31/120 (26%) | 8/66 (12%) |
| BM25 with `BAAI/bge-small-en-v1.5` | 5 | 67/120 (56%) | 27/66 (41%) |
| BM25 with `BAAI/bge-small-en-v1.5` | 10 | 78/120 (65%) | 35/66 (53%) |
| BM25 with MedCPT | 1 | 22/120 (18%) | 5/66 (8%) |
| BM25 with MedCPT | 5 | 58/120 (48%) | 23/66 (35%) |
| BM25 with MedCPT | 10 | 69/120 (57%) | 29/66 (44%) |

With OCR pages at ten candidates the small general model found 78/120 anchors and 35/66 complete components, and MedCPT found 71/120 and 31/66.

Neither hybrid beat BM25 at five or ten candidates on development data. The small general model found four more anchors than BM25 at one candidate and five fewer at ten. MedCPT was lower at every cutoff. MedCPT was trained on biomedical literature search, and SAP passages are procedural text, which may explain the gap. The agent therefore keeps BM25 for its first candidates and its `search_sap` tool. Rankings are fused with reciprocal rank fusion at k = 60 over the top 50 of each ranking, and neither value was tuned. MedCPT's article encoder takes a title and a text, and the SAP section heading was used as the title.

### 5.3 Retrieval from parsed components

ANB020-004, BM25 with OCR, ten candidates: 64/95 anchors and 22/49 complete components from the reader's components, against 66/95 and 24/49 from the annotated components. The difference comes from the nearby-label context.

### 5.4 Mappings

First runs against the live API, November 15, 2026. Model `claude-opus-5-5` at medium effort served every call. The agent used its default limits. All 82 development components were run by both systems, and no component was handed off or cut by a spending cap. Quotations were checked against the SAP PDFs. Files are in `results/development-2026-11-15/`.

| Measure | Keyword search (BM25, 10 candidates) | General-purpose LLM | Agent |
| --- | --- | --- | --- |
| Status correct | not applicable | 51/82 (62%) | 50/82 (61%) |
| Reference anchors found | 84/120 (70%) | 94/120 (78%) | 100/120 (83%) |
| Components with every evidence group covered | 36/66 (55%) | 50/66 (76%) | 52/66 (79%) |
| Proposed links matched to a reference anchor | not applicable | 114/267 (43%) | 121/304 (40%) |
| Links on components whose reference has no evidence | not applicable | 38 | 53 |
| Correct abstention (reference not found) | not applicable | 5/16 (31%) | 2/16 (12%) |
| Quotations verified against the SAP | not applicable | 249/267 (93%) | 304/304 (100%) |

| Status correct by shell type | General-purpose LLM | Agent |
| --- | --- | --- |
| Table | 38/57 (67%) | 38/57 (67%) |
| Listing | 9/17 (53%) | 8/17 (47%) |
| Figure | 4/8 (50%) | 4/8 (50%) |

By tagged challenge case, status correct for the agent and the LLM: evidence across multiple sections 17/25 and 16/25, incomplete specification 17/23 and 18/23. The unsupported footnote and the convention-only component, one record each, were answered correctly by both.

What these first runs show:

- Both language-model systems find more of the required evidence than keyword search. The agent finds the most, and every quotation it cites is verbatim, because code checks each one before the answer is accepted.
- On status, the agent and the general-purpose LLM are level. The agent is not better than the baseline on development data.
- Both abstain too rarely. Of the 16 components whose reference is not found, the agent called 14 partially supported. In the cases read, it reached the right finding, for example that the SAP gives no 95% CI for that row, and still chose partially supported because the surrounding context (population, endpoint) has support. It treats support for a component's context as partial support for the component's own claim.
- Neither system ever answered needs review for the 8 components whose reference is needs review.
- Fewer than half the proposed links match a reference anchor at passage level. These are not yet unsupported links: they need the blind adjudication in section 6a. Many are context passages cited alongside the passage that carries the claim.
- TARVA is the weakest family for both systems (status 2/7 each). Its SAP is a two-column journal article, and the page text extracted from it interleaves the columns. The agent found 6 of 11 anchors there. All 18 of the baseline's unverified quotations are on TARVA: the model reassembled sentences from the interleaved text, so they are not contiguous in the extracted page. This is a document-processing limit, and the held-out TAPS-2 SAP has the same layout.

The assessor-only ablation has not been run. Estimated API spend for the live check and these runs is about $9.20, using list prices and counting cache writes at twice the input rate, so the real figure is lower.

### 5.5 One instruction change, checked on 32 components

After those runs the instructions of every system were changed once, with the same wording for each: judge the component's own claim, treat support for the context alone as no support, cite only passages that establish the claim, and send conflicting passages or readings to needs review. The change was made on development data, which is what development data is for.

It was checked on 32 ANB020-004 components: all 15 whose reference is not found, all 5 whose reference is needs review, and 6 supported and 6 partially supported controls drawn at random with a fixed seed. Both systems were rerun on those 32. Files are in `results/development-2026-11-15/instruction-check/`.

| On the same 32 components | Agent before | Agent after | LLM before | LLM after |
| --- | --- | --- | --- | --- |
| Status correct | 13 | 17 | 16 | 22 |
| Reference not found, answered not found | 2/15 | 8/15 | 5/15 | 13/15 |
| Reference needs review, answered needs review | 0/5 | 0/5 | 0/5 | 0/5 |
| Supported controls still correct | 6/6 | 6/6 | 5/6 | 6/6 |
| Partially supported controls still correct | 5/6 | 3/6 | 6/6 | 3/6 |
| Proposed links | 115 | 57 | 97 | 49 |
| Links matched to a reference anchor | 34 | 28 | 31 | 25 |
| Links on components whose reference has no evidence | 49 | 16 | 34 | 5 |
| Reference anchors found | 31/40 | 29/40 | 28/40 | 27/40 |

The change is kept. It raised status accuracy for both systems, halved the number of links, and cut links on components with no reference evidence by two thirds or more, at a cost of one or two anchors and of some partially supported controls now answered supported.

Three things stand out, and none was tuned further:

- The general-purpose LLM gained more than the agent and is ahead of it on status in this check (22 against 17). With the whole SAP in view it is more willing to conclude that nothing supports a claim.
- Several of the agent's remaining misses on not-found components are answers of needs review. For a row such as a 95% CI in a descriptive summary, the SAP's general rule for descriptive statistics leaves the CI out. The reference calls that not found. The agent calls it a conflict between the shell and the SAP. The annotation guide does not yet say which is right, and the team should decide before sign-off.
- Neither system identified the five needs-review references. Four of them are treatment header and legend labels whose rule sits in a scanned appendix.

This check ran 32 components once per system. It shows direction, not a precise effect. Estimated spend for it was $3.38, bringing the running estimate to about $12.60.

### 5.6 Second round of changes, measured on all 82 components

November 29, 2026. Model `claude-opus-5-5` at medium effort served every call. Each system ran three times on the pushed code (commit `63752de`), after the review fixes described below. Counts are in `results/development-2026-11-29/`, and `benchmark/development_report.py` rebuilds the tables below from the run files.

| System | Status correct | Reference anchors found | Components with every evidence group covered | Quotations not verified |
| --- | --- | --- | --- | --- |
| Keyword search (BM25, 10 candidates) | not applicable | 85/120 | 37/66 | none cited |
| General-purpose LLM | 70, 70, 71 of 82 | 98, 104, 100 of 120 | 53, 53, 53 of 66 | 0, 0, 0 |
| Agent | 75, 74, 75 of 82 | 106, 105, 107 of 120 | 54, 53, 55 of 66 | 0, 0, 0 |

An earlier version of this report gave a 95% Wilson interval here. It was computed on the rounded mean of three runs and treated the components as independent, so it is withdrawn. The agent's lead is four or five components, run by run. Four are the same in every run: the two treatment columns and the two legend entries of ANB020-004.

An earlier set of three runs of each system, made at commit `510e298` before the review fixes, gave 74, 74, 74 for the agent and 70, 70, 71 for the LLM. The prompts are the same in both sets, so the two sets together show the run-to-run variation: the agent's total moves by one component, and three APRIL components change answer between runs.

| Reference answer | Components | General-purpose LLM | Agent |
| --- | ---: | --- | --- |
| supported | 35 | 35, 35, 35 | 34, 34, 35 |
| partially supported | 23 | 18, 18, 19 | 20, 19, 19 |
| not found in the supplied SAP | 16 | 15, 15, 15 | 15, 15, 15 |
| needs review | 8 | 2, 2, 2 | 6, 6, 6 |

| Shell type | Components | General-purpose LLM, status | Agent, status | General-purpose LLM, anchors | Agent, anchors |
| --- | ---: | --- | --- | --- | --- |
| Table | 57 | 50, 50, 51 | 53, 52, 53 | 69, 74, 70 of 82 | 75, 75, 76 of 82 |
| Figure | 8 | 4, 4, 4 | 6, 6, 6 | 12, 13, 13 of 18 | 13 of 18 |
| Listing | 17 | 16, 16, 16 | 16, 16, 16 | 17 of 20 | 18, 17, 18 of 20 |

What changed between section 5.4 and these runs, with status correct out of 82 after each step:

| Step | General-purpose LLM | Agent |
| --- | --- | --- |
| November 15 first run | 51 | 50 |
| Claim-not-context wording (section 5.5), full set | 57, 60 | 47, 54 |
| Two recorded findings, status derived by code | 70, 71 | not run alone |
| Agent reads the whole SAP, cached | 70, 71 | 69, 70 |
| Output type shown to every system | 69, 71 | 70, 71 |
| Conflict check, and column order on two-column pages | 70 | 74, 75 |
| Before the review fixes (commit `510e298`) | 70, 70, 71 | 74, 74, 74 |
| Pushed code (commit `63752de`) | 70, 70, 71 | 75, 74, 75 |

The two-finding rubric was the largest single change, and it helped both systems equally. Each system records whether the label's own claim is established and whether the SAP provides for the item the claim applies to, and code turns that pair into the status. Before this change the agent moved by 7 components between two identical runs. After it, six runs gave totals of 74 or 75.

Two ablations, one run each:

| Configuration | Status correct | Reference anchors found | Estimated cost per run |
| --- | --- | --- | --- |
| Agent, retrieved passages only | 70/82 | 97/120 | $6.96 |
| Agent, whole SAP, no conflict check | 71/82 | 105/120 | $2.96 |
| Agent, whole SAP and conflict check | 74 to 75 of 82 | 105 to 107 of 120 | about $3.90, or $6.69 from a cold prompt cache |
| General-purpose LLM | 70 to 71 of 82 | 98 to 104 of 120 | $1.92 to $2.43 |

What these runs show:

- Without the conflict check the agent is level with the general-purpose LLM on status. The check accounts for the lead: it turns six of the eight needs-review references into needs-review answers, against two for the LLM.
- Reading the whole SAP from cached context costs less than repeated lookups over retrieved passages and finds more anchors.
- The agent has cited no quotation that code could not locate on its page. The LLM had one such quotation in six runs.
- Sending images of scanned pages made no measurable difference and is off by default.
- Extracting two-column pages in column order removed the interleaving that section 5.4 reported for TARVA.

Read these numbers with four cautions. Every change was made after reading the systems' mistakes on these same 82 components, so they are tuning numbers and the held-out families are the test. The reference answers are AI-written and no person has signed them off. ANB020-004 supplies 64 of the 82 components. And the agent's whole lead is on that one trial: by trial, status correct is 60 of 64 for the agent against 56 for the LLM on ANB020-004 in every run, 5 against 5 of 7 on TARVA, and 10, 9, 10 against 9, 9, 10 of 11 on APRIL.

The conflict check deserves the most doubt. Its instructions name no trial, section, or component, but they were written after reading ANB020-004's missed needs-review cases, four of which are treatment labels governed by a presentation table in a scanned appendix. The instruction to read a presentation table column by column comes from that case. Whether the check helps on a SAP with no such table is not known from these data.

Estimated API spend for this round is about $129, and about $141 since the first live call, using list prices.

### 5.7 After the rulings

This section and section 5.9 are scored against the development references as rechecked on November 29. The recheck, the amended annotation and terminology guides, the two proposed display conventions, and the rulings in the shared rule text form the benchmark revision, which is proposed in its own pull request apart from the changes to the systems. The general retrieval rule in point 1 below belongs to the systems.

November 29, 2026. The project received answers to seven questions this report had listed as open: five about recurring annotation cases, one about adopting the two-finding rule in the guides, and one about the retrieval rules that named development trials. Four things followed, in this order.

1. Retrieval. The patterns that named one sponsor, one protocol, and one trial's header were replaced by a rule that needs no knowledge of the document: a line that recurs within eight lines of the top or bottom of at least four pages in ten, with its numbers masked, is a running header or footer. A page is sent to OCR when its text layer has fewer than twenty words of its own. The heading rule for "Presentation of Treatment Groups" and the query boost for treatment columns were removed. On the three development SAPs the general rule removes the same lines as before, sends the same ten ANB020-004 pages to OCR, and also removes the TARVA article's running header. A test fails if any trial identifier from the manifest appears in the code every system runs. The scorer matches a link to a reference by page and quotation, never by passage ID (`benchmark/score_development_mappings.py`, `matched_reference_ids`).
2. Rule text. The rulings were written into the one rule text all three systems are given, and proposed for the annotation guide and the terminology guide. Two display conventions were proposed for every shell: identifier and layout columns of a listing, and figure styling.
3. References. Two AI annotators who saw no system output rechecked all 82 development references independently under the amended guide, and an AI adjudicator reconciled each batch. Seven records changed and 75 stood. Each family has a log of both annotators' decisions and the adjudicator's reason in `recheck-2026-11-29.jsonl`.
4. Reruns. Each system ran three times on the code as pushed (commit `16c2946`), and the two ablations ran once.

The seven reference changes:

| Component | Trial | Before | After | Ruling |
| --- | --- | --- | --- | --- |
| Control arm (N=), Intervention arm (N=) | APRIL | partially supported | supported | Unfilled slot |
| Patient No./Treatment | ANB020-004 | partially supported | supported | Listing column: the listing rule in Appendix 2 names both variables |
| Actual plot will have x- and y-axes and time points modified according to actual study data | ANB020-004 | partially supported | supported | Figure note. The annotators disagreed and the adjudicator chose supported |
| Omit visits with fewer than five observed participants in either treatment arm | ANB020-004, constructed shell | not found | needs review | A general rule that leaves no room for the label |
| At 26 weeks, mean (sd); At 52 weeks, mean (sd) | TARVA | needs review | partially supported | Two findings: the visit is prescribed, and the SAP is silent on mean and SD for follow-up outcomes |

Results against the rechecked references:

| System | Status correct | Reference anchors found | Components with every evidence group covered | Quotations not verified |
| --- | --- | --- | --- | --- |
| Keyword search (BM25, 10 candidates) | not applicable | 86/127 | 37/67 | none cited |
| General-purpose LLM | 74, 72, 73 of 82 | 106, 105, 109 of 127 | 55, 53, 56 of 67 | 0, 0, 0 |
| Agent | 75, 77, 76 of 82 | 110, 108, 108 of 127 | 55, 53, 53 of 67 | 0, 0, 0 |

An earlier version of this report gave a 95% Wilson interval here. It is withdrawn for the reason given in section 4. Each run of the agent against each run of the general-purpose LLM gives a difference of one to five components, three on average. By majority of three runs the agent alone gets four components right and the LLM alone gets one, which gives a sign test p of 0.38.

| Reference answer | Components | General-purpose LLM | Agent |
| --- | ---: | --- | --- |
| supported | 39 | 37, 36, 37 | 36, 38, 37 |
| partially supported | 21 | 19, 19, 19 | 18, 18, 18 |
| not found in the supplied SAP | 15 | 15, 14, 14 | 14, 15, 14 |
| needs review | 7 | 3, 3, 3 | 7, 6, 7 |

| Trial | Components | General-purpose LLM | Agent |
| --- | ---: | --- | --- |
| ANB020-004 | 64 | 59, 58, 59 | 62, 61, 62 |
| TARVA | 7 | 5, 5, 5 | 5, 5, 5 |
| APRIL | 11 | 10, 9, 9 | 8, 11, 9 |

| Shell type | Components | General-purpose LLM, status | Agent, status |
| --- | ---: | --- | --- |
| Table | 57 | 52, 51, 51 | 52, 54, 53 |
| Figure | 8 | 5, 5, 5 | 6, 6, 6 |
| Listing | 17 | 17, 16, 17 | 17, 17, 17 |

| Configuration, one run each for the ablations | Status correct | Reference anchors found | Estimated cost per run |
| --- | --- | --- | --- |
| Agent, retrieved passages only | 73/82 | 98/127 | $8.17 |
| Agent, whole SAP, no conflict check | 71/82 | 109/127 | $3.09 |
| Agent, whole SAP and conflict check | 75 to 77 of 82 | 108 to 110 of 127 | about $4.05, or $6.81 from a cold prompt cache |
| General-purpose LLM | 72 to 74 of 82 | 105 to 109 of 127 | $2.07 to $2.62 |

How much of the change in the totals comes from the references and how much from the systems:

| Step | General-purpose LLM | Agent |
| --- | --- | --- |
| Before the rulings, earlier references (section 5.6) | 70, 70, 71 | 75, 74, 75 |
| The same runs against the rechecked references | 74, 74, 74 | 75, 76, 77 |
| Rulings in the rule text and general retrieval rules, first wording (commit `a3bad2c`) | 72, 70, 71 | 76, 74, 76 |
| Listing-column rule narrowed (commit `9f520d9`) | 75, 74, 73 | 78, 78, 77 |
| Rule text in the rulings' own terms (commit `16c2946`, the code as pushed) | 74, 72, 73 | 75, 77, 76 |

What these runs show:

- The reference changes alone, with no change to either system, raise the general-purpose LLM by three or four components and the agent by none to two. Two of the seven changed references moved to an answer both systems gave in every run. The two APRIL arm columns moved to supported, which the LLM had given in five of six answers and the agent in two of six. So the agent's lead narrows: it was four or five components before the rulings and is one to five now.
- The lead is still the conflict check. Without it the agent scores 71. The agent answers needs review for six or seven of the seven such references and the LLM for three.
- The lead is still on ANB020-004. On TARVA the two systems are level, and on APRIL the agent ranges from 8 to 11 of 11.
- The effect of the general retrieval rules on status was not measured apart from the rule text, because both changed in the same step. Keyword search alone found 81 of 120 anchors under the earlier references after the first version of the change, against 85 before. The four it lost had been found only through the query boost.
- The wording of the shared rule text moves the totals by up to three components. Between the third and fourth rows of the table only that wording changed. Between the fourth and fifth, the wording changed again, the conflict-check instruction gained one sentence about unfilled placeholders, and the header rule was narrowed, which left the number of passages and the keyword results on the development SAPs as they were. The first wording was broader than the ruling on listing columns, and both systems credited a demographics definition of age toward a spirometry listing. The second narrowed it after those answers were seen, which is one more piece of tuning on development data. The third was written after a sentence-by-sentence check against the rulings, without regard to its effect on the score, and it is the one in the code as pushed.
- Where the rule text now follows a ruling word for word and the rechecked reference took another reading, the agent loses credit. The ruling asks whether the SAP says which population count heads a column. For the APRIL arm columns the SAP does not say whether the count is the randomised or the analysed number, the agent answers partially supported in three of six answers, and the reference says supported.

The cautions of section 5.6 all still apply. The references are AI-written, AI-rechecked, and unsigned. The same work that tuned the agent also wrote the guide text the annotators followed. ANB020-004 supplies 64 of the 82 components. Two cautions are new. The held-out references were written under the earlier guide and have not been opened: before the freeze, a person who is not tuning the agent has to recheck them under the amended guide, or the held-out scores will measure the difference between the two guides. And the guide and the recheck decide six points the rulings left open, which section 7 lists.

Estimated API spend for this step is about $94, and about $235 since the first live call, using list prices.

### 5.8 After the review of the pull request

November 29 and 30, 2026. A teammate reviewed the pull request and asked for changes. This section covers the ones that touch the systems and the measurement. The annotation guide, the display conventions, and the references are as on main for every number in this section, and the shared rule text is the one from before the rulings.

What changed:

1. The status always follows from the findings on record. A conflict used to set the status to needs review and leave the two findings as the assessor wrote them, so a record could show an established claim beside a needs review status. A conflict now sets the claim finding to conflicting, code derives the status from the findings again, and the assessor's own findings are kept beside the check. A run entry whose status does not follow from its findings is refused.
2. The conflict check has to show more before a difference counts. It used to need the disputed value in the component's own label and the SAP quotation on its page. It now also needs the prescribed value to be words of that quotation and different from the label's value, the model's explicit record that the rule is stated for this component and not for another population, endpoint, visit, or analysis, and a located quotation of the words that say what the rule applies to. A difference that fails a check is set aside, counted, and shown with the reason. Code cannot judge whether a rule governs a component. It can refuse a claim whose parts do not check out, and it puts the words about scope in front of the reviewer.
3. A two-pass LLM baseline. `python3 -m traceability.llm_baseline --conflict-check` makes the general-purpose LLM's one call and then the same second call, with no tools, no lookups, and no second attempt.
4. Evidence is reported at three levels and uncertainty without an interval, as section 4 now describes.
5. The spending limit is checked before every model call and is described as a soft limit: a call in flight finishes, so spend can pass the limit by one call per worker.

#### A probe of the conflict check

The development trials hold few conflicts and no labelled traps, so they cannot show whether the check tells a rule that governs a component from one that only looks like it. `benchmark/conflict_probe.py` runs the check on a fictional SAP of five pages with 18 cases: seven components that state a value the SAP overrules, and eleven traps where the SAP gives another value for another population, endpoint, visit, or analysis, names an exception that covers the component, says the same thing in other words, or says nothing.

| Check | True conflicts reported | Traps left alone |
| --- | --- | --- |
| As pushed, three calls per case | 21 of 21 | 33 of 33 |
| As it stood before the review, three calls per case | 21 of 21 | 33 of 33 |

Both versions answer every call correctly, and in neither did a code check set a difference aside. So the probe does not reproduce the failure the review describes, and it shows no measured gain in accuracy from the new checks. What the change provides is a guard that fires if the model does make that mistake, a record of what each rule was taken to apply to, and a regression test. The cases were written by the authors of the check and say nothing about how often real SAPs produce these patterns. Results are in `results/conflict-probe/`.

#### A side effect, and one sentence added for it

In the first three runs with the stricter instruction the check changed the status of 2, 2, and 3 components per run, where the check before it had changed 3 or 4. The cause was one pattern: the model now set aside the display labels in the ANB020-004 SAP's own presentation table as placeholders, and so reported no difference. One sentence was added to the instruction: a value the governing passage gives is the prescribed value however unexpected, and whether it should stand is for the reviewer. Replaying only the second call on the saved first-pass answers of one run, the four treatment labels were reported in 20 of 20 replays, no conflict was reported on 57 other components, and the probe still gave 54 of 54. In the final runs the check changes 4 or 5 components per run. That sentence was written after seeing an error on a development trial, like every other change here.

#### Results with the references as on main

Three runs of each system. The run folders are `a1_*` in `results/development-2026-11-30-implementation/`.

| System | Status correct | Reference passages found | A quotation overlaps the reference passage | Components with every evidence group covered | Quotations not verified | Model calls per run | Estimated cost per run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Keyword search (BM25, 10 candidates) | not applicable | 81/120 | not applicable | 37/66 | none cited | none | none |
| General-purpose LLM | 71, 70, 71 of 82 | 103, 101, 101 of 120 | 83, 81, 83 | 53, 52, 51 of 66 | 0, 0, 1 | 82 | $1.92 to $1.96 |
| Two-pass LLM | 74, 74, 74 | 99, 104, 103 | 81, 82, 83 | 51, 53, 54 | 1, 0, 0 | 143 | $2.82 to $4.02 |
| Agent | 75, 74, 74 | 107, 106, 106 | 86, 89, 86 | 55, 54, 54 | 0, 0, 0 | 172 to 174 | $3.84 to $5.75 |

The dearer run of each system is the one that wrote the SAP to the prompt cache.

| Comparison | Difference, each run against each run | Components only the first gets right, by majority of runs | Only the second | Sign test p | Mean difference by trial |
| --- | --- | ---: | ---: | ---: | --- |
| Two-pass LLM against general-purpose LLM | +3 to +4, mean +3.3 | 4 | 0 | 0.12 | ANB020-004 +3.7, TARVA 0, APRIL -0.3 |
| Agent against general-purpose LLM | +3 to +5, mean +3.7 | 5 | 0 | 0.06 | ANB020-004 +3.0, TARVA 0, APRIL +0.7 |
| Agent against two-pass LLM | 0 to +1, mean +0.3 | 1 | 0 | 1.00 | ANB020-004 -0.7, TARVA 0, APRIL +1.0 |

| Reference answer | Components | General-purpose LLM | Two-pass LLM | Agent |
| --- | ---: | --- | --- | --- |
| supported | 35 | 35, 35, 35 | 35, 34, 35 | 35, 35, 35 |
| partially supported | 23 | 19, 18, 18 | 18, 19, 18 | 19, 18, 18 |
| not found in the supplied SAP | 16 | 15, 15, 16 | 15, 15, 15 | 15, 15, 15 |
| needs review | 8 | 2, 2, 2 | 6, 6, 6 | 6, 6, 6 |

What these runs show:

- The second call accounts for the gain over a one-pass LLM. It moves the needs review class from 2 of 8 to 6 of 8 for both systems that make it, and leaves the other classes where they were.
- The agent's own loop adds about a third of a component over the two-pass LLM. The loop is the lookups, the check of every quotation before an answer is accepted, and the second attempt. An earlier single run of the agent without the second call scored 71, at or below the one-pass LLM. On these three trials, whose SAPs fit in the model's context, the loop is not shown to improve the status.
- The agent does find more of the reference evidence: 106 or 107 reference passages against 99 to 104, and 86 to 89 at the quotation level against 81 to 83. It cites about 200 quotations per run, where the LLM systems cite about 180.
- The agent costs about 1.4 times the two-pass LLM per run and makes about 30 more model calls.
- The passage-level measure overstates agreement with the reference evidence. About 20 reference passages per run are counted as found where no quotation touches the anchor. More than half of each system's verified quotations overlap no reference anchor: about 94 for the general-purpose LLM, 97 for the two-pass LLM, and 114 for the agent. Nobody has adjudicated them, so these runs cannot say how many are valid alternatives.
- The gain from the second call is on one trial, ANB020-004, and four of its components are the treatment labels that the check was written for.

The cautions of section 5.6 still apply: the references are AI-written and unsigned, every change was made after reading mistakes on these same components, and ANB020-004 supplies 64 of the 82.

Estimated API spend for this step is about $89, using list prices: $83 recorded by the nine development runs of each state and the three runs with the first wording, $1.21 recorded by the probes, $1.59 for the fictional trial, and an estimated $3 for 177 probe and replay calls that kept no spend record. That makes about $324 since the first live call.

### 5.9 The same code with the benchmark revision

The benchmark revision of November 29 (section 5.7) is proposed in its own pull request: the amended guide and terminology, two display conventions, seven changed references, and the rulings in the shared rule text. [The sign-off request](../benchmark/development/sign-off-request-2026-11-29.md) lists every item a teammate has to approve. With that revision in place, the same code gives:

| System | Status correct | Reference passages found | A quotation overlaps the reference passage | Components with every evidence group covered | Quotations not verified | Model calls per run | Estimated cost per run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Keyword search (BM25, 10 candidates) | not applicable | 86/127 | not applicable | 37/67 | none cited | none | none |
| General-purpose LLM | 73, 73, 72 of 82 | 108, 104, 105 of 127 | 88, 86, 86 | 55, 53, 54 of 67 | 0, 0, 0 | 82 | $2.06 to $2.08 |
| Two-pass LLM | 76, 78, 76 | 107, 114, 111 | 88, 95, 91 | 54, 58, 56 | 0, 0, 0 | 141 to 144 | $2.98 to $3.25 |
| Agent | 77, 77, 77 | 108, 111, 109 | 93, 93, 92 | 53, 55, 53 | 0, 0, 0 | 179 to 182 | $4.10 to $5.98 |

| Comparison | Difference, each run against each run | Components only the first gets right, by majority of runs | Only the second | Sign test p | Mean difference by trial |
| --- | --- | ---: | ---: | ---: | --- |
| Two-pass LLM against general-purpose LLM | +3 to +6, mean +4.0 | 6 | 0 | 0.03 | ANB020-004 +3.7, TARVA +0.3, APRIL 0 |
| Agent against general-purpose LLM | +4 to +5, mean +4.3 | 6 | 1 | 0.12 | ANB020-004 +3.7, TARVA 0, APRIL +0.7 |
| Agent against two-pass LLM | -1 to +1, mean +0.3 | 0 | 1 | 1.00 | ANB020-004 0, TARVA -0.3, APRIL +0.7 |

| Reference answer | Components | General-purpose LLM | Two-pass LLM | Agent |
| --- | ---: | --- | --- | --- |
| supported | 39 | 37, 37, 37 | 36, 36, 37 | 37, 37, 37 |
| partially supported | 21 | 19, 18, 18 | 18, 20, 18 | 18, 18, 18 |
| not found in the supplied SAP | 15 | 14, 15, 14 | 15, 15, 14 | 15, 15, 15 |
| needs review | 7 | 3, 3, 3 | 7, 7, 7 | 7, 7, 7 |

The picture is the same as in section 5.8. The second call gives the gain, and the agent is within one component of the two-pass LLM in every pairing of runs. With the first wording of the stricter check, before the sentence described in section 5.8 was added, the agent scored 75, 76, and 75 and the two-pass LLM 76, 73, and 75.

How much of the difference from section 5.8 is the references: the same runs scored against the references on main give 71, 71, 70 for the general-purpose LLM, 74, 75, 74 for the two-pass LLM, and 75, 76, 76 for the agent. So the reference changes add about two components to each LLM system and about one to the agent.

Two of the seven changed references need a decision before any of these numbers is final. The TARVA rows "At 26 weeks, mean (sd)" and "At 52 weeks, mean (sd)" were rechecked as partially supported. Every system answers not found on both in every run, and the ruling on silence supports that answer. If a teammate decides they are not found, every system gains two components in every run and no comparison changes. The sign-off request sets out both readings. The references were left as rechecked, because changing the key after the systems' answers were known is a decision for a person.

The agent ablations were not rerun. Neither makes the second call, and the code they use has not changed: on retrieved passages only the agent scored 73 in one run, and without the conflict check 71.

### 5.10 After the human review of the references

December 1, 2026. Richa Singh reviewed the reference answers and changed the status of two development records and eighteen held-out records. The development references are now the references on main with her two changes:

| Component | Before | After | Her reason, in short |
| --- | --- | --- | --- |
| ANB020-004 plot note: "Actual plot will have x- and y-axes and time points modified according to actual study data" | partially supported | not found | The note's claim appears nowhere in the SAP. Section 20 supports the x-axis itself, not this note. |
| ANB020-004 FEV1 footnote: "Omit visits with fewer than five observed participants in either treatment arm." | not found | needs review | Section 17.2.1.1 summarizes FEV1 at all time points where assessment is done, and no exception sets a minimum count. |

The five other changes the AI recheck of November 29 proposed are not adopted. She signed off the three development families on December 1, and the sign-off is recorded in the source manifest. Her full reasons are in `benchmark/development/review-2026-12-01.json`. For the footnote the record keeps the evidence of the AI recheck record, which cites the passage her reason cites. The three development families validate against their SAP PDFs.

The team confirmed on December 1 that the reviewed references are the ground truth.

A review of the benchmark revision then found that the two display conventions marked proposed were still being sent to every system, because the code filtered conventions by scope and not by approval. They were taken out of force (commit `842b466`): a proposed convention is not sent to any system, cannot be recorded by a reviewer, and may not appear in a reference. Each system was then run three more times. These are the current development numbers, scored against the reviewed references:

| System | Status correct | Reference passages found | A quotation overlaps the reference passage | Components with every evidence group covered | Quotations not verified | Estimated cost per run |
| --- | --- | --- | --- | --- | --- | --- |
| Keyword search (BM25, 10 candidates) | not applicable | 82/121 | not applicable | 37/66 | none cited | none |
| General-purpose LLM | 74, 74, 73 of 82 | 106, 104, 104 of 121 | 83, 83, 85 | 55, 53, 54 of 66 | 0, 1, 0 | about $2.00 |
| Two-pass LLM | 78, 77, 75 | 107, 108, 107 | 87, 87, 87 | 54, 55, 54 | 0, 0, 0 | about $3.20 as a mean: $3.94 on the first run, which wrote the prompt cache, then $2.87 and $2.90 |
| Agent | 77, 77, 76 | 108, 109, 108 | 89, 89, 88 | 55, 56, 56 | 0, 0, 0 | about $4.70 as a mean: $5.95 on the first run, then $4.04 and $4.02 |

| Comparison | Difference, each run against each run | Only the first gets right, by majority of runs | Only the second | Sign test p |
| --- | --- | ---: | ---: | ---: |
| Two-pass LLM against general-purpose LLM | +1 to +5, mean +3.0 | 4 | 1 | 0.38 |
| Agent against general-purpose LLM | +2 to +4, mean +3.0 | 4 | 1 | 0.38 |
| Agent against two-pass LLM | -2 to +2, mean 0.0 | 0 | 0 | 1.00 |

| Reference answer | Components | General-purpose LLM | Two-pass LLM | Agent |
| --- | ---: | --- | --- | --- |
| supported | 35 | 35, 35, 34 | 35, 35, 35 | 35, 35, 34 |
| partially supported | 22 | 21, 21, 21 | 21, 20, 18 | 20, 19, 20 |
| not found in the supplied SAP | 16 | 15, 15, 15 | 15, 15, 15 | 15, 16, 15 |
| needs review | 9 | 3, 3, 3 | 7, 7, 7 | 7, 7, 7 |

| Trial | Components | General-purpose LLM | Two-pass LLM | Agent |
| --- | ---: | --- | --- | --- |
| ANB020-004 | 64 | 59, 59, 59 | 63, 63, 62 | 63, 63, 63 |
| TARVA | 7 | 5, 5, 5 | 5, 5, 5 | 5, 5, 5 |
| APRIL | 11 | 10, 10, 9 | 10, 9, 8 | 9, 9, 8 |

Added December 16, 2026. Three notes on these tables, none of which changes a count.

- Trial weight. ANB020-004 supplies 64 of the 82 components. Weighting the three trials equally gives 83.8%, 83.7%, and 82.9% for the general-purpose LLM, the two-pass LLM, and the agent, against 89.8%, 93.5%, and 93.5% pooled. The pooled figure remains the reported measure, and the equal-weight figure is a sensitivity measure. TARVA has seven components, so one of its components moves the equal-weight figure by almost five points.
- Cost. The general-purpose LLM's three runs all read an existing prompt cache and wrote none. The first run of the two-pass LLM and of the agent wrote the cache (135,652 and 314,767 tokens), so the three means in the cost column are not on an equal footing. Section 8 gives the costs by run.
- By reference answer. The generated report of this step, `results/development-2026-12-01-reviewed/report.md`, ends its paragraph on reference answers with "On the other three classes the three systems are within one component of each other." That holds for supported and not found. On partially supported the one-pass LLM has 21 of 22 in every run, and the two-pass LLM and the agent average 19.7, with single runs as low as 18. The table above has the counts. The generated file is left as it was written.

The earlier runs scored against the same reviewed references, statuses correct of 82:

| State of the systems | General-purpose LLM | Two-pass LLM | Agent |
| --- | --- | --- | --- |
| Rule text with the rulings, proposed conventions still sent (the runs of section 5.9) | 73, 73, 72 | 76, 77, 76 | 77, 76, 76 |
| Rule text before the rulings, as on main (the runs of section 5.8) | 73, 72, 71 | 76, 76, 76 | 77, 76, 76 |

What these runs show:

- The comparison does not change. The second call gives the gain over a one-pass LLM, and the agent and the two-pass LLM are level: no component is right for one and wrong for the other by majority of runs.
- Neither the rulings in the rule text nor the two proposed conventions move any system by more than about one component on these trials.
- The gain from the second call is on ANB020-004. On APRIL the one-pass LLM is the highest of the three in these runs, by one component or less.
- The plot note is now a not-found footnote, so development again has an unsupported-footnote case. The FEV1 footnote is a conflict case.
- The agent is wrong in at least two of three runs on five components: the two TARVA rows, the APRIL control arm, Patient No./Treatment, and P-value. On the two TARVA rows the record says needs review and every system answers not found in every run, which is what the shared rule text gives. The reviewed record is the ground truth, so these are errors of the systems. The rule text was not changed to remove them, because the systems are frozen after held-out answers were exposed to development (section 8).

Full tables are in `results/development-2026-12-01-reviewed/report.md`. Estimated API spend for this step is about $31, using list prices: $29.69 for the nine runs and $1.46 for new runs on the fictional trial. That makes about $355 since the first live call.

## 6. Reviewer effort

Deferred for now by Justin's December 2 closeout confirmation. No reviewer-efficiency claim is measured. The design retained for future work is a small crossover on development families.

- **Reviewers.** Two teammates who did not annotate the family they review.
- **Material.** One table, one figure, and one listing, 20 to 30 components per reviewer.
- **Conditions.** Each reviewer does half the components with the agent's proposals and half without. The halves swap between the two reviewers, so every component is reviewed once in each condition. Without proposals the page shows no status, rationale, evidence, or candidates, and the reviewer searches the SAP.
- **Measures.** Minutes per component in each condition, and the number of corrections to proposals. Also reported: status changes, links added and removed, and links still unmatched after review.

`benchmark/crossover_plan.py` builds the assignment from a run file with a fixed seed. On the authentic ANB020-004 shells it drew 8 table, 8 figure, and 8 listing components per reviewer, 12 in each condition. The reviewer interface takes the plan and a reviewer name, and `benchmark/reviewer_effort.py` reports the measures by condition. Time is measured from opening a component to saving it.

The workflow itself was run in a real browser on the 64 ANB020-004 components, with the script in `tests/browser/`. It corrected the table's population label with two candidate passages, corrected the listing's population label with a passage found by searching the SAP, accepted one proposal, and rejected one. The application was then stopped and started again. The decisions, the correction, and the searched passage with its highlighted quotation were all shown again, and the matrix was downloaded from the page. The export had 65 rows, with final evidence only on the corrected rows. Scoring the reviewed assessments gave 3 links, 2 matched to reference anchors, none unverified, and 1 component with complete evidence, against 0 links before review. The run was driven by a script, so it shows the workflow works. No person has done a review session yet.

## 6a. Adjudicating unmatched links

Deferred for now by Justin's December 2 closeout confirmation. A link the scorer leaves unmatched may still be an equivalent valid span, so evidence precision is not established. The retained procedure for future work is:

1. `benchmark/adjudication.py export` writes one row per unmatched link, with the component, its context, the proposed quotation and passage, and the reference rationale and quotations. Links proposed by several systems appear once. The system name is kept in a separate key file.
2. A person who built none of the three systems rules on each row as equivalent, unsupported, or unsure, with a reason, and does not see the key.
3. A second person rules on every unsure row, with a reason.
4. `benchmark/adjudication.py apply` checks that every ruling has a reason and a name and reports the rulings per system.

The procedure is run on development runs first so it is settled, then once on the held-out runs. Held-out links can be exported only after the final evaluation record shows it completed. A link that fails quotation verification is already unsupported and is not sent for adjudication. A baseline quotation that crosses a paragraph break is given a source span cut from the page, so it is verified and adjudicated like any other link.

## 7. Failure review

An earlier version of this section listed the agent's misses as questions for the team. The project received rulings on them on November 29, 2026, and section 5.7 describes how they were applied. One of the earlier questions got no ruling and needs none now: whether "unless otherwise specified" in the APRIL effect-size footnote leaves something the SAP must settle. The reference stayed supported in the recheck.

The table below is from the runs of section 5.7. In the runs of section 5.9 the agent is wrong in at least two of three runs on five components: the same rows without P-value, which the agent now gets right in at least two of its three runs. Against the rechecked references the agent was wrong in at least two of three runs on six components:

| Component | Trial | Reference | Agent | What separates them |
| --- | --- | --- | --- | --- |
| At 26 weeks, mean (sd); At 52 weeks, mean (sd) | TARVA | partially supported | not found | The reference credits the visit, which the SAP prescribes, and finds mean and SD unsupported. The agent treats the row as a statistic that the SAP never prescribes, which is what the ruling on silence gives when the visit is taken as the item and not the claim. The adjudicator recorded doubt between the two. |
| Intervention arm (N=) | APRIL | supported | partially supported in two of three runs | The agent asks the ruling's question, which population count heads the column, and finds that the SAP does not say whether it is the randomised or the analysed number. The reference treats the empty count as layout and the arm as provided for. The Control arm column varies the same way in one run. |
| Mean Eosinophil Counts (units) | ANB020-004 | partially supported | supported | Both find that the SAP names the measure and gives no unit for it. The agent treats the empty (units) as layout and stops there. The reference leaves the unit unsupported. The two annotators disagreed on this one. |
| Actual plot will have x- and y-axes and time points modified according to actual study data | ANB020-004 | supported | not found | The reference reads the time points as prescribed by Section 20 and the axes as styling. The agent reads the whole note as styling and records it under the figure-styling convention, which takes the not found status. The two annotators disagreed on this one too. |
| P-value | APRIL | not found | needs review in two of three runs | The SAP says its results table is shown in an appendix, and that appendix page is the shell itself, which is kept out of the SAP evidence. The agent applies the rule that an absence cannot be claimed when the page that would settle it cannot be read. The reference records an absence. |

The guide and the recheck decide six points that the rulings left open. They are listed in the amended `benchmark/annotation-guide.md` of the benchmark revision under "Points these texts decide that the rulings leave open", and three of the rows above turn on them: the TARVA rows, the APRIL arm column, and the plot note. The team has to confirm or correct each one before sign-off:

1. The line between a conflict and silence: a rule that prescribes all, every, or only something against a list that omits an item.
2. A count slot where the SAP names the arm and the analysis set and does not say which count is meant.
3. A row that names a visit and a statistic, where the SAP prescribes the visit and is silent on the statistic.
4. A listing column whose variable the SAP defines only for another output.
5. A figure note that is part claim and part styling.
6. The two display conventions proposed for identifier and layout columns and for figure styling.

A seventh follows from the P-value row: whether a page that holds the shell, and is therefore not supplied as SAP evidence, makes the search incomplete.

The cause list for unmatched links still applies to the adjudication in section 6a:

- wrong population, endpoint, visit, or treatment group (a relevant mention taken as support)
- a general rule applied where an endpoint-specific exception governs
- a paraphrased label that retrieval or the model did not connect
- evidence in another section that was never retrieved
- a display convention given a SAP citation, or a SAP rule treated as a convention
- a quotation that failed verification
- a valid equivalent span the reference did not list
- a scanned or tabular passage that extracted badly

## 8. Held-out evaluation

Run once, on December 2, 2026. The full report is [results/held-out-2026-12-02/report.md](../results/held-out-2026-12-02/report.md), and `benchmark/final-evaluation-record.json` is the runner's record of the single run.

### Results

One run of each system on the 82 components of the three held-out trials, from the tagged freeze `evaluation-freeze-2026-12-02` (commit `105b3e5`), scored against the signed-off references.

| System | Statuses correct, of 82 | TAPS-2, of 8 | E-SEE, of 33 | MARCH-PFIC, of 41 | Reference passages found, of 147 | Components with all evidence, of 76 | Quotations found on the cited page |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Agent | 73 | 7 | 31 | 35 | 102 | 45 | 265 of 265 |
| Two-pass LLM | 74 | 7 | 31 | 36 | 97 | 40 | 240 of 240 |
| General-purpose LLM | 73 | 7 | 30 | 36 | 96 | 39 | 235 of 235 |
| Keyword search, ten candidates | no judgment | | | | 46 | 12 | none cited |

By what development saw of the answers: on the 18 components whose answers were exposed, the agent has 14, the two-pass LLM 15, and the general-purpose LLM 14. On the 64 others each has 59. TAPS-2, the one trial with no exposed answer, is the first trial column above.

By reference answer, of 60 supported, 14 partially supported, 6 not found, and 2 needs review: every system has 59 of 60 supported and 8 of 14 partially supported. Not found is 4, 5, and 5 of 6 in the order of the table. Needs review is 2, 2, and 1 of 2. The partially supported class is the weak one for every system: the agent calls six of those labels supported, the general-purpose LLM five and one not found, and the two-pass LLM four and two not found.

What the run supports. The three systems are within one component of each other on status. On development the second call added about three correct statuses of 82. Here it adds one, on a needs-review component of E-SEE where the conflict check changed the status, and the agent adds none over one call. One run of a system on development differed from another by up to three components, so this run does not rank the systems, and a difference of one component in one run does not show that they are equivalent. The agent cites more of the reference evidence than the other two, 102 passages against 97 and 96. It also proposes more links, 265 against 240 and 235, and a smaller share of them match a reference passage: 111 of 265 (42%) against 106 of 240 (44%) and 101 of 235 (43%). At the quotation level, where the quotation itself must overlap the reference anchor, complete evidence is 38, 32, and 32 of 76 in the order of the table. No system produced a quotation that was not on its page. The subsection below sets out what these figures do not support.

Estimated API cost of the twelve runs: $16.12. By system, over the three trials: $6.98 for the agent, $5.70 for the two-pass LLM, and $3.44 for the general-purpose LLM.

### Readings of the held-out result that the numbers do not support

Added December 16, 2026, after an outside review of that date. Every figure below is in `results/held-out-2026-12-02/report.json`, the run summaries beside it, or the development report of section 5.10. No score changed. Systems are in the order of the table above.

"The agent finds more evidence." It cites more, and about the same share of what it cites matches.

| Held-out, all 82 components | Agent | Two-pass LLM | General-purpose LLM |
| --- | ---: | ---: | ---: |
| Quotations proposed | 265 | 240 | 235 |
| In a reference passage (passage level) | 111 (42%) | 106 (44%) | 101 (43%) |
| Overlapping no reference anchor (quotation level) | 171 (65%) | 152 (63%) | 150 (64%) |
| On components whose reference has no evidence | 8 | 2 | 3 |
| Reference passages found, of 147 | 102 | 97 | 96 |
| Reference passages a quotation overlaps, of 147 | 93 | 87 | 85 |
| Components with all evidence, of 76, passage level | 45 | 40 | 39 |
| Components with all evidence, of 76, quotation level | 38 | 32 | 32 |

Against the two-pass LLM the agent has 25 more quotations, 5 more reference passages, and 19 more quotations that overlap no anchor. Nobody has adjudicated those quotations, so they may be valid alternatives or beside the point. Verification says the words are on the cited page. It does not say they carry the claim. A measure that allows each system the same number of citations for a label would need the run files, which are no longer available. For the same reason no count of components with both the status and the evidence right can be given.

"The lead comes from the agent's lookups." The lead sits mostly in one trial, and the agent made no lookup there.

| Trial | Components | Reference passages found: agent, two-pass, general-purpose | All evidence, quotation level | Agent's searches | Agent's model calls |
| --- | ---: | --- | --- | ---: | ---: |
| MARCH-PFIC | 41 | 43, 42, 43 of 76 | 15, 13, 14 | 6 | 84 |
| E-SEE | 33 | 52, 48, 47 of 60 | 21, 16, 16 | 0 | 66 |
| TAPS-2 | 8 | 7, 7, 6 of 11 | 2, 3, 2 | 7 | 22 |
| All | 82 | 102, 97, 96 of 147 | 38, 32, 32 | 13 | 172 |

Of the agent's five extra reference passages over the two-pass LLM, four are on E-SEE, one is on MARCH-PFIC, and none is on TAPS-2. The agent made 13 searches over the 82 components and no other lookup, against 39 to 44 searches in each development run. On E-SEE it made none. So the lead there does not come from lookups. The agent also differs from the two-pass LLM in where the SAP is placed, in the BM25 first candidates it is shown, in its instructions, in answering through a tool, and in its second attempt, and one run cannot separate these from each other or from the variation between runs.

"About 90% correct on every kind of label." The total is carried by the supported class.

| Reference answer | Components | Agent | Two-pass LLM | General-purpose LLM |
| --- | ---: | ---: | ---: | ---: |
| supported | 60 | 59 | 59 | 59 |
| partially supported | 14 | 8 | 8 | 8 |
| not found in the supplied SAP | 6 | 4 | 5 | 5 |
| needs review | 2 | 2 | 2 | 1 |
| All | 82 | 73 | 74 | 73 |
| Mean of the four class recalls, a sensitivity measure | | 81% | 85% | 72% |

Answering supported for every component would score 60 of 82. The needs-review class has two components, so one component there moves the mean of class recalls by 12.5 points. Statuses correct of 82 remains the reported measure.

"The result is from an independent held-out set." The report keeps three groups apart.

| Group | Components | Agent | Two-pass LLM | General-purpose LLM |
| --- | ---: | ---: | ---: | ---: |
| Answers exposed to development | 18 | 14 | 15 | 14 |
| Answers not directly exposed | 64 | 59 | 59 | 59 |
| TAPS-2, the trial with no exposed answer (part of the 64) | 8 | 7 | 7 | 7 |

The two-pass LLM's lead of one component is inside the 18 exposed components. Of the 64, 56 are in the two trials whose other answers were exposed, and share a SAP with them. The 64 are not an independent set, as the plan below says.

"The systems are statistically tied." No test here shows a tie. The exact sign test in `benchmark/compare_runs.py` counts only the components that one system gets right and the other wrong. The 82 does not enter it. With none lost it needs six gained for p below 0.05 (six gives 0.031, five gives 0.0625), and more when some are lost (eight gained and one lost gives 0.039). It treats components as independent. A result inside that bar is a difference too small to detect on these trials. It is not a finding of equivalence, for which no margin was set.

"82 components are 82 observations." They are three trials: 41, 33, and 8 components, each set sharing one SAP and its shells. Many components share a reference passage, and the 147 reference anchors are 42 distinct passages. Each system ran once. No interval is reported for these reasons (section 4).

"The agent costs about 1.4 times the two-pass LLM." The ratio depends on which run wrote the prompt cache.

| Estimated cost of one run of 82 components | General-purpose LLM | Two-pass LLM | Agent |
| --- | ---: | ---: | ---: |
| Held-out, the one run | $3.44 | $5.70 | $6.98 |
| Held-out, model calls | 82 | 156 | 172 |
| Development, first run | $1.98 | $3.94 | $5.95 |
| Development, second and third runs | $1.99, $2.00 | $2.87, $2.90 | $4.04, $4.02 |
| Development, cache tokens written in the first run | 0 | 135,652 | 314,767 |

On held-out each system wrote its own cache, so those three figures are on one footing: the agent cost about twice the general-purpose LLM and about 1.2 times the two-pass LLM. On development the general-purpose LLM never paid for a cache write, and the first run of the other two did. These are estimates at list prices from the run summaries.

### How it was run, and where that departs from the plan below

- The plan was that someone who is not tuning the agent applies the reviewer's entries and runs the evaluation, and that the session developing the systems stays out of the held-out references. On December 2 the team lifted that rule so the evaluation could be run before the final presentation, and that session did all of it. Kareem Malhis reported the team's agreement to the session, which could not confirm it with the other two members. `benchmark/exposure-record.json` records this under `access_after_the_freeze`.
- What still holds: the 22 system files were frozen on December 1 and unchanged when the references were opened, the runner checked the freeze before opening any reference, and the report keeps the 18 exposed components apart.
- All 18 held-out entries of the reviewer's file were applied as written. One of them needed an open question the file did not give. It was written from the reviewer's own reason, is in `benchmark/held_out/review-2026-12-01-supplement.jsonl`, and affects no score. It had not been read by the reviewer when the test ran; Justin subsequently confirmed her approval during closeout.
- The sign-off of the three held-out trials is recorded under Richa Singh's name with the date December 2, on Kareem Malhis's report. She did not run the command herself.
- TAPS-2 fails the validator's check against its SAP file on two of its seven anchors. Its SAP is a typeset article whose text layer writes fi as one ligature character. One recorded span is five characters off. One quotation is spelled with plain letters, so no cited passage can contain it in the text the systems and the evaluation read. That is one of the 42 distinct held-out anchors, and it counts against every system alike. The records were left as reviewed, and no system file was changed to read ligatures.
- The record gives the start of the run as 2026-12-03T03:30Z. That is the evening of December 2 in US time, which is the date this report uses.
- The runner's guard against a second run is the record file in the checkout. As run on December 2, the check for the file and the writing of it were separate steps, and a SAP PDF that could not be read would have failed after the record was written and been recorded as a failure after the references were opened, though no reference had been read. Neither happened. The repository holds one recorded official evaluation, and nothing outside the checkout enforces that there was only one.
- The freeze tag was initially present only in the checkout that made the run. Closeout published `evaluation-freeze-2026-12-02` at the original commit `105b3e5`.

### Presentation closeout

Justin Wang subsequently confirmed Richa's approval of the current held-out reference records and the supplemental analysis-visit question, confirmed the evaluation waiver, and deferred the reviewer-time study and citation adjudication for now. This records Justin's explicit confirmation, rather than a direct exchange between Richa and this agent. The earlier account above describes what was known when the test ran. [The closeout record](closeout-2026-12-02.md) preserves the confirmation and current scope.

The TAPS-2 diagnostic was checked again against the checksummed source PDF. All seven distinct anchors and their spans pass on the closeout Mac with Ghostscript 10.05.1; the scorer's extraction also contains the quotations. The original failure is therefore extraction-environment dependent. No frozen score or reference was overwritten. A separate [post-hoc sensitivity analysis](../results/held-out-2026-12-02/taps2-sensitivity.md) shows the conditional denominator adjustment and bounds on an anchor-only repair for the two affected components. These are scenarios, not new measured scores or another model run.

The held-out run verifies 265/265 agent quotations, but 171 overlap no reference anchor; the analogous counts are 152 for the two-pass LLM and 150 for the one-pass LLM. Without the deferred human adjudication, these counts do not measure evidence precision. Without the deferred reviewer study, the project makes no measured efficiency claim.

The rest of this section is the plan as it was written before the run.

Before the freeze, the held-out decisions of the review of December 1 have to be applied by a person who is not tuning the agent:

```sh
python3 benchmark/apply_review.py --partition held_out --changes <the reviewer's changes file>
```

It checks every entry and writes nothing. It refuses an entry written from another status, or one that would leave a record without the evidence or the open question its new status needs, and says which. Add what it asks for to the entry, or to a supplement file passed with `--supplement`, run it again with `--write`, then run `benchmark/challenge_tags.py --partition held_out --write`, `benchmark/validate_calibration.py --family <ID> --pdf <SAP> --require-reviewed` for each held-out family, and `benchmark/sign_off.py` for each family. The team will set the freeze date several days before the report is due, so the unmatched-link check and the write-up fit. After the run nobody changes the agent.

Held-out answers that development has seen. The reviewer's changes file of December 1 gives the new status and the reason for 18 of the 82 held-out components, and it was read in the session that develops the systems. `benchmark/exposure-record.json` names those 18 components, without their answers, and sets out how the project handles this:

- Everything that can change how a system behaves is frozen as of December 1: every module the systems import, directly or through another module, the shell readers, the display conventions, the schema, the pinned dependencies in `requirements.txt`, and the evaluation settings in `benchmark/evaluation-config.draft.json`. That is 22 files, listed in `benchmark/exposure.py`. `tests/test_exposure.py` fails when one of them changes, until the change is entered in the record with its reason, and it fails when a system imports a module the freeze does not list. A change is entered only when a person requires it for a reason that does not come from held-out content. One such change was made: proposed display conventions were taken out of force at a reviewer's request. The first version of the freeze covered 15 of the 22 files. None of the seven added at a reviewer's request had changed since the last commit before the exposure.
- The source manifest is outside this freeze, because the held-out sign-off is written into it. The evaluation freeze of step 1 below covers it.
- The held-out report gives every measure for all 82 components and for three groups: the 18 components whose answers were exposed, the 64 whose answers were not directly exposed, and the components of NCT03975894, the one held-out trial in which no answer was exposed. Every measure means the status and evidence measures for each system, quotation verification for each system, and keyword retrieval at each number of candidates.
- The 64 are not an independent held-out set. The 18 exposed components belong to two of the three held-out trials, ISRCTN11079129 and NCT03905330, so the other components of those two trials share a SAP and its analysis rules with answers that development has seen. What was read could shape a later change to the systems even where a component's own answer was never read. Results on the 64 are reported as results on components whose answers were not directly exposed, with the trial that has no exposed answer beside them as the closest to an independent test. That is one trial, so it says nothing about how results vary between trials.
- An independent test needs a fresh trial family. The manifest lists two reserve trials with public SAPs, NCT02531035 (inTandem3) and NCT05345691 (DEVOTE Part 1). Neither has a verified authentic shell, so a family built from one would use a constructed shell. People who do not tune the systems would have to build it, annotate it, and sign it off, and the session that develops the systems would have to stay out of it. This has not been done.
- The shared rule text was not brought into line with the reviewed references on the two TARVA rows, because that would be tuning after the exposure.
- The runner refuses to start when a frozen file differs from the frozen state.

1. On a clean checkout at the end of development, `python3 benchmark/freeze_config.py --date <date>` writes the frozen configuration with the exact model identifiers and a fingerprint of the protected code, schema, conventions, and manifest.
2. Commit that file alone and tag the commit.
3. From the tagged commit, produce one run per system for every held-out family.
4. `python3 benchmark/evaluate.py --partition held_out --frozen-config <file>` with every run.

Before it opens any held-out reference, the runner checks that:

- the frozen file is the one committed in the repository and was never edited after it was committed;
- the protected files are unchanged since the freeze and the current commit is tagged. They are the agent package, the schema, every benchmark script and record including the reference annotations, the manifest, and the pinned dependencies;
- every held-out family's annotations are signed off by someone other than the annotator;
- runs were given for exactly the systems the frozen file names, one per held-out family, each covering exactly the components in the inventory. The draft configuration names four: keyword search, the general-purpose LLM, the two-pass LLM, and the agent;
- each run file's recorded model, effort, limits, retrieval, OCR setting, and code fingerprint equal the frozen ones, and no call is recorded as served by another model. As run on December 2, a record that named no served model was not refused, and coverage compared component IDs only, so a changed label under the same ID would have passed;
- the SAP PDF was supplied for every family, so quotations and passage text are checked against the source and not against what a run file claims.

It writes `benchmark/final-evaluation-record.json` before the references are opened and updates it with the full results. Whether the run completes or fails after that point, it will not run again while the record exists. The fingerprint depends only on the protected files, so runs made after the frozen file is committed still match. These checks guard against mistakes. They cannot stop someone who edits the checks themselves.

## 8a. Retrieval experiments after the evaluation

Run on December 3, 2026, with no change to a system. The full account is in [retrieval-experiments.md](retrieval-experiments.md). Settings were chosen on the development trials and then scored once on the held-out trials. The measure is the number of reference anchors in the first 900 words a ranking returns, which is ten chunks of the size the systems use.

| Ranking | Development, of 121 | Held-out, of 147 |
| --- | --- | --- |
| BM25 on 90-word chunks, as the systems use it | 85 | 54 |
| BM25 on 45-word chunks | 87 | 61 |
| Best plain hybrid on 90-word chunks | 85 | 61 |
| Hybrid with fusion tuned on development, 90-word chunks | 87 | 54 |
| Cross-encoder reranker on the BM25 top 50 | 84 | 51 |
| `claude-haiku-5-5` names 12 of the BM25 top 50 | 91 | 99 |
| `claude-opus-5-5` names 12 of the BM25 top 50 | 101 | 111 |

The language model reranker is the one change that beat BM25 by a wide margin on both sets. The row for `claude-haiku-5-5` on the top 50 was named before scoring as a sensitivity check. The development rule chose its top 30 setting, which found 93 and 77. The agent that was evaluated reads the whole SAP, so these numbers do not change the results of section 8. They bear on the agent's retrieved-passages mode, the keyword search baseline, and the search box of the review page.

## 9. Reproducing these results

```sh
python3 -m traceability.retrieval --family NCT03469934 --pdf SAP_001.pdf \
  --components benchmark/development/NCT03469934/components.jsonl --top-k 10 > runs/bm25-NCT03469934.jsonl

python3 benchmark/evaluate.py --partition development \
  --retrieval bm25:NCT03469934:runs/bm25-NCT03469934.jsonl \
  --out-json runs/evaluation.json --out-md runs/evaluation.md

python3 benchmark/coverage_report.py
```

The tables of sections 5.7 to 5.9 come from run files and a specification that names them. A report is scored against the references in the checkout, so build each one from a checkout whose references are the ones it names:

```sh
python3 benchmark/development_report.py --spec results/development-2026-11-30-rulings/spec.json --runs-root runs \
  --pdf NCT03469934:SAP_001.pdf --pdf NCT02128555:tarva-sap.pdf --pdf ISRCTN12368131:april-sap.pdf \
  --out-json results/development-latest.json --out-md results/development-2026-11-30-rulings/report.md
```

The two-pass LLM is `python3 -m traceability.llm_baseline --conflict-check`, with its run files named `llm_two_pass-<family>-run.jsonl`. The conflict probe is `python3 benchmark/conflict_probe.py --repeats 3`.

`benchmark/compare_runs.py` compares any two runs component by component. It reports the three evidence measures apart, a sign test, and a Wilson interval for a single run that treats components as independent and is labelled as such.

Repeat the retrieval command for `NCT02128555` and `ISRCTN12368131` with their PDFs and add a `--retrieval` argument for each. Add `--ocr` for the OCR rows. Source links and checksums are in the manifest. These runs used Ghostscript 10.02.1, Tesseract 5.3.4, and Poppler 24.02.0.
