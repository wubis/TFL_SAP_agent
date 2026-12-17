# What the New Predictions Show

Read the [comparison](comparison.md) with [components.csv](components.csv). The repeat and exploratory run share the same 82 test inputs and 76 evidence-bearing references. No status was inferred from the old aggregates.

## Decisions and Documentation

In the repeat, one pass matched 77 statuses, two passes matched 76 and the full-plan agent matched 73. The full-plan count was unchanged from December 2. One pass improved by four in total and matched 12 of 14 partial cases, up from eight. The two-pass result rose by two. The one-pass result illustrates the risk of choosing a system by accuracy alone. Its own quotations covered all required claims for 31 components, compared with 38 for the full-plan agent.

| New system | Correct /82 | Complete quoted evidence /76 | Both on the same component /76 |
|---|---:|---:|---:|
| agent | 73 | 38 | 34 |
| llm_baseline | 77 | 31 | 30 |
| llm_two_pass | 76 | 34 | 32 |
| hybrid | 73 | 29 | 26 |

The repeated full-plan and hybrid agents agreed on 78 statuses. The hybrid agent made 201 follow-up lookups, compared with 12 for the repeated full-plan agent and 13 in the original run. The hybrid model sees only selected passages initially. It also lacks the separate full-document conflict call. The comparison does not isolate retrieval quality.

## First Attempts and Recovery

The 82 hybrid inputs produced 80 complete proposals on their first attempt. Two MARCH-PFIC rankings exhausted Haiku’s 512-token response limit before Opus could assess the component. The PFIC cohort heading exhausted four ranking calls and the precision note exhausted two. Only unfinished inputs were resumed. We retained each first completed assessment, with no change to model settings or selection based on scores. There were 6 incomplete ranking calls across the two inputs. Counting both first-attempt failures as incorrect yields 71/82, compared with 73/82 after completion. A production interface should retain this distinction.

All 744 recorded model calls cost an estimated $24.3108 under the repository rates. The total includes $0.007643 in incomplete ranking calls. This estimate excludes the historical runs, uses actual returned token counts, and may differ from provider billing.

## Quotation Verification

The repeated agent verified 277/277 quotations. One pass verified 235/236 and two passes verified 244/245. Hybrid verified 259/262. The three hybrid failures all involve MARCH-PFIC page 61 (primary-maralixibat, primary-placebo and pfic-maralixibat). The selected text matches segmented passages but does not occur contiguously in the whole-page extraction used for verification. The archived scoring rules check matched anchors against passages and verified citations against pages. These are distinct measures. No page or quotation was edited.

## Representative Decisions

- **E-SEE Figure 3.** The SAP calls for 95% confidence intervals on the line plot. All four proposals correctly supported the interval. On the same figure the time axis counts from randomization, while the plan counts from baseline. The full-plan and two-pass systems correctly requested review. One pass and hybrid returned partial support.
- **MARCH-PFIC Listing 16.7.1.** All four systems accepted the Day 0 footnote. The reference is partial because the plan also allows a last available pre-dose measurement when the visit value is missing. Even complete anchor overlap did not guarantee correct reasoning.
- **MARCH-PFIC Table 14.2.2.2.1.** The plan describes a listing but does not require a source-listing line in the table. Hybrid correctly abstained. The repeated full-plan agent inferred partial support from related text.
- **TAPS-2.** Both repeated language model baselines assigned the correct partial status to the birthweight difference. Each supplied one page-4 quotation that failed whole-word verification. The top-ten BM25 gain of one anchor and one complete component occurred in this trial. Differences in PDF extraction are possible, but the original rankings are unavailable for a direct diagnosis.

The [review history](../../docs/closeout-2026-12-02.md) explains prior reference exposure. Only three trials contribute test cases, observations within a trial share rules, and no human timing or equivalent-span adjudication study was completed.
