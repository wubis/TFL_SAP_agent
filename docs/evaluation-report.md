# Evaluation Report (draft)

[Project overview](project-overview.md) · [Build guide for evaluation](build/05-evaluation-and-release.md) · [Known limitations](limitations.md)

**Status on November 15, 2026.** This draft holds the design, the scoring rules, the team's decisions on procedure, and the results that exist: keyword and hybrid retrieval, shell parsing, and the first agent and general-purpose LLM runs on the three development families. No person has reviewed a shell, no unmatched link has been adjudicated, and nothing has been run on held-out families. Sections that wait on those runs say so. Every number here was produced by a script in this repository from the original source documents.

**Status on November 29, 2026.** The agent and the general-purpose LLM were changed and rerun on the 82 development components, three runs each on the pushed code. Section 5.6 holds those results and replaces section 5.4 as the current development numbers. The reference answers are still AI-written and unsigned, no person has reviewed a shell, no unmatched link has been adjudicated, and nothing has been run on held-out families.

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
| Listing | 17 | | partially supported | 23 |
| Figure | 8 | | not found in the supplied SAP | 16 |
| | | | needs review | 8 |

Each reference record can carry `challenge_cases` tags from the proposal's list. Five follow from the record and are filled by `benchmark/challenge_tags.py`. Three need an annotator's judgment and have not been assigned yet.

| Challenge case | Development records | How it is tagged |
| --- | ---: | --- |
| Evidence across multiple sections | 25 | Derived from the record |
| Incomplete specification | 23 | Derived from the record |
| Unsupported footnote | 1 | Derived from the record |
| Convention-only component | 1 | Derived from the record |
| Alternative valid passages | 0 | Derived from the record |
| Paraphrased label | not yet tagged | Annotator |
| Similar analysis for a different population | not yet tagged | Annotator |
| General convention with an endpoint-specific exception | not yet tagged | Annotator |

Also countable from the records: 36 components need more than one passage or claim, 8 have a needs-review reference status, and 6 have evidence on a scanned page.

Unsupported footnotes, convention-only components, and alternative valid passages have one record or none. The team decided that constructed shells may be written for cases this thin, to a real SAP in a development family, before any agent output is looked at. None has been written yet. 75 development components come from authentic shells and 7 from the constructed shell. Whether that mix is acceptable has not been confirmed with the TA. Held-out coverage is not reported here because held-out records stay unread until the final evaluation.

Six families is the final count unless a new family fills a gap. A rule in the [source notes](../data/README.md#adding-a-family-after-the-freeze) fixes the partition of any added family before its documents are opened.

Reference annotations were written and source-audited by AI annotators. ANB020-004 also had a blind second AI annotation, which agreed with the first on 16 of the original 20 statuses before reconciliation. The proposal asks for reviewed reference links. A second teammate who did not write the annotations signs off each family, a third person or the group settles disagreements, and names and dates are recorded in the manifest. No family is signed off yet, and the held-out evaluation will not run until every held-out family is.

## 3. Systems

| System | What it gets | What it does | State |
| --- | --- | --- | --- |
| Keyword search | Component label and context, the paired SAP | BM25 over 90-word SAP passages. Ranks passages. Assigns no status. | Run on development |
| Hybrid retrieval | The same | BM25 and embedding rankings combined by reciprocal rank fusion, with a local embedding model. | Run on development with two models |
| General-purpose LLM | One component, the whole paired SAP as text, display conventions | One model call. No tools, no quote check before the answer is accepted, no retry. Records the same two findings as the agent, and code derives the status. | Run on development, 3 runs |
| Agent | One component, the whole paired SAP as cached text, first candidates from BM25 as pointers, display conventions | One model with three lookup tools and a submit tool. It records two findings and code derives the status. Code locates every quotation on its cited page. At most 6 lookups and 2 submissions per component, then needs review. A second call checks answers that found support for a conflict with the SAP. | Run on development, 3 runs |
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

A link matches a reference anchor when it cites the same SAP page and its 90-word passage window contains the anchor. This passage-level rule is applied to every system.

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

For one run of 82 components, the 95% Wilson interval is 83% to 96% for the agent and 76% to 91% for the general-purpose LLM. The intervals overlap. The agent's lead is four or five components. Four are the same in every run: the two treatment columns and the two legend entries of ANB020-004.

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

## 6. Reviewer effort

Not yet run. The design the team agreed is a small crossover on development families.

- **Reviewers.** Two teammates who did not annotate the family they review.
- **Material.** One table, one figure, and one listing, 20 to 30 components per reviewer.
- **Conditions.** Each reviewer does half the components with the agent's proposals and half without. The halves swap between the two reviewers, so every component is reviewed once in each condition. Without proposals the page shows no status, rationale, evidence, or candidates, and the reviewer searches the SAP.
- **Measures.** Minutes per component in each condition, and the number of corrections to proposals. Also reported: status changes, links added and removed, and links still unmatched after review.

`benchmark/crossover_plan.py` builds the assignment from a run file with a fixed seed. On the authentic ANB020-004 shells it drew 8 table, 8 figure, and 8 listing components per reviewer, 12 in each condition. The reviewer interface takes the plan and a reviewer name, and `benchmark/reviewer_effort.py` reports the measures by condition. Time is measured from opening a component to saving it.

The workflow itself was run in a real browser on the 64 ANB020-004 components, with the script in `tests/browser/`. It corrected the table's population label with two candidate passages, corrected the listing's population label with a passage found by searching the SAP, accepted one proposal, and rejected one. The application was then stopped and started again. The decisions, the correction, and the searched passage with its highlighted quotation were all shown again, and the matrix was downloaded from the page. The export had 65 rows, with final evidence only on the corrected rows. Scoring the reviewed assessments gave 3 links, 2 matched to reference anchors, none unverified, and 1 component with complete evidence, against 0 links before review. The run was driven by a script, so it shows the workflow works. No person has done a review session yet.

## 6a. Adjudicating unmatched links

Not yet run. A link the scorer leaves unmatched may still be an equivalent valid span. Before it counts as unsupported:

1. `benchmark/adjudication.py export` writes one row per unmatched link, with the component, its context, the proposed quotation and passage, and the reference rationale and quotations. Links proposed by several systems appear once. The system name is kept in a separate key file.
2. A person who built none of the three systems rules on each row as equivalent, unsupported, or unsure, with a reason, and does not see the key.
3. A second person rules on every unsure row, with a reason.
4. `benchmark/adjudication.py apply` checks that every ruling has a reason and a name and reports the rulings per system.

The procedure is run on development runs first so it is settled, then once on the held-out runs. Held-out links can be exported only after the final evaluation record shows it completed. A link that fails quotation verification is already unsupported and is not sent for adjudication. A baseline quotation that crosses a paragraph break is given a source span cut from the page, so it is verified and adjudicated like any other link.

## 7. Failure review

The agent is wrong on the same six components in all three runs on the pushed code, and three APRIL components change answer between runs. Each one turns on a ruling the annotation guide does not yet give, so they are listed here as questions for the team and were not tuned further.

| Component | Trial | Reference | Agent | The open ruling |
| --- | --- | --- | --- | --- |
| Control arm (N=), Intervention arm (N=) | APRIL | partially supported | supported in 4 of 6 runs each, partially supported in the others | Is an unfilled placeholder such as (N=) a missing detail? |
| Effect sizes represent mean difference in outcome score between intervention and control arms unless otherwise specified | APRIL | supported | partially supported in 2 of the last 3 runs | Does "unless otherwise specified" leave something the SAP must settle? |
| Mean Eosinophil Counts (units) | ANB020-004 | partially supported | supported | The same question for (units). |
| Patient No./Treatment | ANB020-004 | partially supported | supported | Does a listing column need its own SAP sentence when the listing as a whole is specified? |
| Actual plot will have x- and y-axes and time points modified according to actual study data | ANB020-004 | partially supported | not found | Is a note about how the final plot will be drawn a claim the SAP should support? |
| Omit visits with fewer than five observed participants in either treatment arm | ANB020-004 | not found | needs review | When the SAP's general rule leaves no room for a footnote's rule, is that an absence or a conflict? |
| At 26 weeks, mean (sd); At 52 weeks, mean (sd) | TARVA | needs review | not found | The reference sees two competing readings of the SAP. The agent sees no statement at all. |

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

Not run. One person runs it once. The team will set the freeze date several days before the report is due, so the unmatched-link check and the write-up fit. After the run nobody changes the agent.

1. On a clean checkout at the end of development, `python3 benchmark/freeze_config.py --date <date>` writes the frozen configuration with the exact model identifiers and a fingerprint of the protected code, schema, conventions, and manifest.
2. Commit that file alone and tag the commit.
3. From the tagged commit, produce one run per system for every held-out family.
4. `python3 benchmark/evaluate.py --partition held_out --frozen-config <file>` with every run.

Before it opens any held-out reference, the runner checks that:

- the frozen file is the one committed in the repository and was never edited after it was committed;
- the protected files are unchanged since the freeze and the current commit is tagged. They are the agent package, the schema, every benchmark script and record including the reference annotations, the manifest, and the pinned dependencies;
- every held-out family's annotations are signed off by someone other than the annotator;
- runs were given for exactly the systems the frozen file names, one per held-out family, each covering exactly the components in the inventory;
- each run file's recorded model, effort, limits, retrieval, OCR setting, and code fingerprint equal the frozen ones, and the frozen model served every call;
- the SAP PDF was supplied for every family, so quotations and passage text are checked against the source and not against what a run file claims.

It writes `benchmark/final-evaluation-record.json` before the references are opened and updates it with the full results. Whether the run completes or fails after that point, it will not run again while the record exists. The fingerprint depends only on the protected files, so runs made after the frozen file is committed still match. These checks guard against mistakes. They cannot stop someone who edits the checks themselves.

## 9. Reproducing these results

```sh
python3 -m traceability.retrieval --family NCT03469934 --pdf SAP_001.pdf \
  --components benchmark/development/NCT03469934/components.jsonl --top-k 10 > runs/bm25-NCT03469934.jsonl

python3 benchmark/evaluate.py --partition development \
  --retrieval bm25:NCT03469934:runs/bm25-NCT03469934.jsonl \
  --out-json runs/evaluation.json --out-md runs/evaluation.md

python3 benchmark/coverage_report.py
```

The section 5.6 tables come from run files and a specification that names them:

```sh
python3 benchmark/development_report.py --spec results/development-2026-11-29/spec.json --runs-root runs \
  --pdf NCT03469934:SAP_001.pdf --pdf NCT02128555:tarva-sap.pdf --pdf ISRCTN12368131:april-sap.pdf \
  --out-json results/development-latest.json --out-md results/development-2026-11-29/report.md
```

`benchmark/compare_runs.py` compares any two runs component by component, with a Wilson interval and a sign test.

Repeat the retrieval command for `NCT02128555` and `ISRCTN12368131` with their PDFs and add a `--retrieval` argument for each. Add `--ocr` for the OCR rows. Source links and checksums are in the manifest. These runs used Ghostscript 10.02.1, Tesseract 5.3.4, and Poppler 24.02.0.
