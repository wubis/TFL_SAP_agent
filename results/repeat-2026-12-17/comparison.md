# Comparison Across Runs

All systems use the same 82 test inputs. The December 2 rows are historical aggregates. The repeat uses the tagged systems. Hybrid is exploratory. The original predictions are unavailable, so only the new rows support paired case analysis.

| Run | System | Correct /82 | Accuracy | Anchors /147 | Quoted /147 | Full passage /76 | Full quote /76 | Abstain /6 | Verified | Lookups | Opus calls | Haiku calls | Est. USD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| December 2 | agent | 73 | 89.0% | 102 | 93 | 45 | 38 | 4 | 265/265 | 13 | 172 | 0 | 6.9846 |
| December 2 | llm_baseline | 73 | 89.0% | 96 | 85 | 39 | 32 | 5 | 235/235 | 0 | 82 | 0 | 3.4426 |
| December 2 | llm_two_pass | 74 | 90.2% | 97 | 87 | 40 | 32 | 5 | 240/240 | 0 | 156 | 0 | 5.6968 |
| Repeat | agent | 73 | 89.0% | 103 | 93 | 44 | 38 | 3 | 277/277 | 12 | 171 | 0 | 7.7392 |
| Repeat | llm_baseline | 77 | 93.9% | 93 | 83 | 39 | 31 | 5 | 235/236 | 0 | 82 | 0 | 3.4174 |
| Repeat | llm_two_pass | 76 | 92.7% | 95 | 85 | 39 | 34 | 5 | 244/245 | 0 | 157 | 0 | 4.6242 |
| Exploratory | hybrid | 73 | 89.0% | 91 | 78 | 38 | 29 | 3 | 259/262 | 201 | 246 | 88 | 8.5299 |

The agent and baselines use the full SAP. The one-pass baseline is llm_baseline. The two-pass baseline adds the conflict check. Hybrid starts with retrieved text and omits that separate check. A lookup is an additional search, page or section read. The Haiku column includes incomplete requests.

The comparison uses the project’s conservative token rates, including cache writes at twice the input price. Concurrent runs can reuse the same cached SAP, so costs describe these sessions and may differ from isolated runs. Quote overlap uses the published substring rule. Page verification checks whole words and cannot establish that the text applies.

## BM25 Keyword Search

| Run | k | Anchors /147 | Complete /76 |
|---|---:|---:|---:|
| December 2 | 1 | 9 | 4 |
| December 2 | 5 | 32 | 7 |
| December 2 | 10 | 46 | 12 |
| Repeat | 1 | 9 | 4 |
| Repeat | 5 | 32 | 7 |
| Repeat | 10 | 47 | 13 |

BM25 returns passages only. It assigns no status, makes no model calls and has no model cost.

## New Decisions by Trial and Shell Type

| System | Group | Correct | Complete passage | Complete quotation |
|---|---|---:|---:|---:|
| agent | NCT03905330 | 35/41 | 15/36 | 14/36 |
| agent | ISRCTN11079129 | 31/33 | 25/33 | 20/33 |
| agent | NCT03975894 | 7/8 | 4/7 | 4/7 |
| agent | all | 73/82 | 44/76 | 38/76 |
| agent | answers exposed to development | 14/18 | 13/14 | 10/14 |
| agent | answers not directly exposed | 59/64 | 31/62 | 28/62 |
| agent | case: evidence_across_multiple_sections | 42/45 | 16/45 | 14/45 |
| agent | case: incomplete_specification | 9/14 | 10/14 | 8/14 |
| agent | case: similar_analysis_different_population | 10/11 | 9/9 | 6/9 |
| agent | case: unsupported_footnote | 0/2 | — | — |
| agent | figure | 7/7 | 5/7 | 4/7 |
| agent | listing | 15/20 | 11/16 | 10/16 |
| agent | table | 51/55 | 28/53 | 24/53 |
| agent | trial with no exposed answer | 7/8 | 4/7 | 4/7 |
| llm_baseline | NCT03905330 | 38/41 | 17/36 | 15/36 |
| llm_baseline | ISRCTN11079129 | 32/33 | 19/33 | 13/33 |
| llm_baseline | NCT03975894 | 7/8 | 3/7 | 3/7 |
| llm_baseline | all | 77/82 | 39/76 | 31/76 |
| llm_baseline | answers exposed to development | 16/18 | 12/14 | 9/14 |
| llm_baseline | answers not directly exposed | 61/64 | 27/62 | 22/62 |
| llm_baseline | case: evidence_across_multiple_sections | 43/45 | 13/45 | 10/45 |
| llm_baseline | case: incomplete_specification | 12/14 | 10/14 | 8/14 |
| llm_baseline | case: similar_analysis_different_population | 10/11 | 9/9 | 6/9 |
| llm_baseline | case: unsupported_footnote | 1/2 | — | — |
| llm_baseline | figure | 6/7 | 2/7 | 1/7 |
| llm_baseline | listing | 17/20 | 11/16 | 10/16 |
| llm_baseline | table | 54/55 | 26/53 | 20/53 |
| llm_baseline | trial with no exposed answer | 7/8 | 3/7 | 3/7 |
| llm_two_pass | NCT03905330 | 37/41 | 15/36 | 15/36 |
| llm_two_pass | ISRCTN11079129 | 32/33 | 21/33 | 16/33 |
| llm_two_pass | NCT03975894 | 7/8 | 3/7 | 3/7 |
| llm_two_pass | all | 76/82 | 39/76 | 34/76 |
| llm_two_pass | answers exposed to development | 16/18 | 13/14 | 10/14 |
| llm_two_pass | answers not directly exposed | 60/64 | 26/62 | 24/62 |
| llm_two_pass | case: evidence_across_multiple_sections | 43/45 | 13/45 | 12/45 |
| llm_two_pass | case: incomplete_specification | 10/14 | 8/14 | 8/14 |
| llm_two_pass | case: similar_analysis_different_population | 11/11 | 9/9 | 6/9 |
| llm_two_pass | case: unsupported_footnote | 2/2 | — | — |
| llm_two_pass | figure | 7/7 | 3/7 | 2/7 |
| llm_two_pass | listing | 16/20 | 11/16 | 11/16 |
| llm_two_pass | table | 53/55 | 25/53 | 21/53 |
| llm_two_pass | trial with no exposed answer | 7/8 | 3/7 | 3/7 |
| hybrid | NCT03905330 | 37/41 | 13/36 | 11/36 |
| hybrid | ISRCTN11079129 | 30/33 | 20/33 | 14/33 |
| hybrid | NCT03975894 | 6/8 | 5/7 | 4/7 |
| hybrid | all | 73/82 | 38/76 | 29/76 |
| hybrid | answers exposed to development | 14/18 | 13/14 | 9/14 |
| hybrid | answers not directly exposed | 59/64 | 25/62 | 20/62 |
| hybrid | case: evidence_across_multiple_sections | 42/45 | 11/45 | 8/45 |
| hybrid | case: incomplete_specification | 10/14 | 10/14 | 7/14 |
| hybrid | case: similar_analysis_different_population | 10/11 | 9/9 | 6/9 |
| hybrid | case: unsupported_footnote | 1/2 | — | — |
| hybrid | figure | 6/7 | 3/7 | 2/7 |
| hybrid | listing | 16/20 | 10/16 | 9/16 |
| hybrid | table | 51/55 | 25/53 | 18/53 |
| hybrid | trial with no exposed answer | 6/8 | 5/7 | 4/7 |
