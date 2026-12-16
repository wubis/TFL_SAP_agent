# Retrieval experiments

December 3, 2026. The systems rank SAP passages with BM25 over chunks of 90 words. This page reports what happened when other chunk sizes, hybrid search, a small cross-encoder reranker, and a language model reranker were tried against it. No system was changed.

A language model that reads the first BM25 passages and names the 12 most useful beats BM25 on both sets of trials. On the held-out trials BM25 puts 54 of 147 reference passages in the first 900 words it returns. With `claude-haiku-5-5` on the top 30, the setting the development rule chose, the count is 77. On the top 50, a sensitivity setting named before scoring, it is 99. `claude-opus-5-5` was run on the top 50 only and found 111. No hybrid or cross-encoder setting beat BM25 on the same chunks on both sets. The two 45-word hybrids beat the systems' 90-word BM25 on both sets (90 and 90 against 85 on development, 61 and 58 against 54 on held-out). They owe the held-out gain to the chunk size: BM25 alone on 45-word chunks finds 61. Chunks of 45 words did a little better than chunks of 90.

The first paragraphs of this page were corrected on December 16, 2026 after an outside review of that date. No count in the tables changed.

## How it was measured

`benchmark/retrieval_experiments.py` reads the same SAP text and builds the same queries as the keyword search baseline. Each configuration ranks the chunks of a SAP for every label, and the script counts the reference passages (anchors) in what comes back. An anchor is found when a returned chunk is on the anchor's page and holds its quotation.

Ten chunks of 250 words hold more text than ten chunks of 90, so a count at ten chunks favours large chunks. The main measure is the number of anchors in the first 900 words returned, with the last chunk cut to fit. 900 words is ten chunks of the size the systems use. A label is complete when every evidence group of its reference is covered.

Configurations were chosen on the three development trials by one rule: most anchors in 900 words, then most complete labels, then most anchors in 450 words. The chosen ones were written to a file and committed, and then scored once on the three held-out trials. Development has 121 anchors on 66 labels with evidence. Held-out has 147 anchors on 76 labels.

## Results

| Ranking | Chunks | Development: anchors, of 121 | Development: complete labels, of 66 | Held-out: anchors, of 147 | Held-out: complete labels, of 76 |
| --- | --- | --- | --- | --- | --- |
| BM25, as the systems use it | 90 words | 85 | 40 | 54 | 14 |
| BM25 | 45 words | 87 | 42 | 61 | 16 |
| Plain hybrid: BM25 with `snowflake-arctic-embed-s`, reciprocal rank fusion, k = 60, equal weights | 90 words | 85 | 38 | 61 | 18 |
| Tuned hybrid: the same, k = 5, dense weight 0.25 | 90 words | 87 | 42 | 54 | 14 |
| Tuned hybrid with `bge-base-en-v1.5` | 45 words | 90 | 43 | 61 | 15 |
| Tuned hybrid with `all-MiniLM-L6-v2` | 45 words | 90 | 43 | 58 | 14 |
| Cross-encoder `jina-reranker-v1-tiny-en` on the BM25 top 20, blended | 45 words | 87 | 42 | 61 | 16 |
| The same cross-encoder on the BM25 top 50, blended | 90 words | 84 | 39 | 51 | 13 |
| `claude-haiku-5-5` names 12 of the BM25 top 30 | 90 words | 93 | 48 | 77 | 23 |
| `claude-haiku-5-5` names 12 of the BM25 top 50 | 90 words | 91 | 46 | 99 | 38 |
| `claude-haiku-5-5` names 12 of the BM25 top 100 | 90 words | 93 | 48 | 92 | 39 |
| `claude-haiku-5-5` names 24 of the BM25 top 100 | 45 words | 98 | 50 | 96 | 35 |
| `claude-opus-5-5` names 12 of the BM25 top 50 | 90 words | 101 | 52 | 111 | 48 |

Every configuration tried is in `results/retrieval-experiments-2026-12-03/`: 235 on development and 12 on held-out, each beside the BM25 baseline on 90-word chunks.

## Chunk size

Ten ways to cut the text were tried with BM25: windows of 45, 90, 150, and 250 words inside a paragraph, windows over a whole section, windows over a whole page, and whole pages. At equal text the smaller chunks did better. Whole pages find 66 of 121 development anchors in 900 words and 45-word chunks find 87.

BM25 on 45-word chunks beat BM25 on 90-word chunks on both sets: by 2 anchors on development and by 7 on held-out. All 7 are in one trial, E-SEE, where it finds 28 of 60 against 21. MARCH-PFIC and TAPS-2 are unchanged at 26 of 76 and 7 of 11.

## Hybrid search

Four embedding models were fused with BM25 on each of the ten chunkings: `bge-small-en-v1.5`, `bge-base-en-v1.5`, `snowflake-arctic-embed-s`, and `all-MiniLM-L6-v2`. The best plain hybrid ties BM25 on development anchors, with 38 complete labels against 40, and finds 7 more anchors on held-out.

Fusion was then tuned on the three best plain hybrids, 26 settings each. The best setting on development found 87 of 121. On held-out it found 54, the same as BM25. On 45-word chunks the tuned fusion reached 90 on development with two embedders. On held-out those two found 61 and 58, and BM25 alone on the same chunks found 61.

On held-out no hybrid found more anchors than BM25 alone on 45-word chunks. The plain hybrid on 90-word chunks found as many, 61, with 18 complete labels against 16.

## Cross-encoder rerankers

Four were tried over the first 20 and the first 50 candidates, alone and blended with the first ranking: `ms-marco-MiniLM-L-6-v2`, `ms-marco-MiniLM-L-12-v2`, `jina-reranker-v1-tiny-en`, and `jina-reranker-v1-turbo-en`. Reranking the BM25 ranking on 90-word chunks, every setting found fewer development anchors than BM25: 79 to 84 against 85. Reranking the tuned hybrid, every setting found fewer than the hybrid without a reranker: 78 to 86 against 87. The setting the rule chose on 90-word chunks found 51 on held-out against 54.

The row on 45-word chunks says nothing about the reranker. Twenty chunks of 45 words fit inside 900 words in any order, so its count is BM25's count on those chunks.

## Language model reranker

One model call for a label. The model is shown the label with its context and the candidate passages in BM25 order, and it returns the numbers of the most useful, best first. Those go to the front and every other passage keeps its place.

BM25 holds most of the reference passages and ranks them too low. On held-out it has 46 of the 147 anchors in its first 10 chunks, 114 in its first 50, and 132 in its first 100. On development the counts are 82, 103, and 114 of 121. `claude-opus-5-5` found 111 on held-out where its 50 candidates hold 114. `claude-haiku-5-5` on the top 30 was limited by the pool, which holds 81. Of these, only the counts in the first 10 chunks are in the committed reports. The pool-depth counts here, and the per-label and distinct-passage counts below, were computed when the study was run and are not in the committed reports.

By trial on held-out, anchors in 900 words: BM25 finds 26 of 76 on MARCH-PFIC, 21 of 60 on E-SEE, and 7 of 11 on TAPS-2. `claude-haiku-5-5` on the top 50 finds 44, 48, and 7. `claude-opus-5-5` finds 48, 56, and 7.

Counted by label, BM25 returns at least one reference passage for 43 of the 76 held-out labels, `claude-haiku-5-5` on the top 50 for 68, and `claude-opus-5-5` for 69. On development the counts are 54, 57, and 63 of 66.

A call on the top 50 reads about 9,500 tokens and writes about 40. For the 76 held-out labels that have reference evidence the estimated cost is $0.07 with `claude-haiku-5-5` and $2.99 with `claude-opus-5-5`. The script reranks only those, because a label with no reference evidence is not scored. In use every label would be reranked: scaled to all 82 held-out labels the cost is $0.08 and $3.22. The reports give both figures. The 380 held-out calls took 82 seconds, six at a time. All the model calls of these experiments are estimated at $6.25.

## What this does not show

- These are counts of passages returned. No status was produced, so the effect on status accuracy is not measured.
- The agent that was evaluated reads the whole SAP in cached context, so a different retriever does not change its reported results. Retrieval is in the path of three things: the agent's `--context retrieved` mode, which `--context auto` picks for a SAP of more than 600,000 characters, the keyword search baseline, and the search box on the review page. On development the agent on retrieved passages had 73 of 82 statuses correct (69 of 82 against the reviewed references) in one run at $8.17, against 75 to 77 with the whole SAP at about $4.05 ([section 5.7 of the evaluation report](evaluation-report.md#57-after-the-rulings)). On December 8 the reranker was put in front of the agent's first candidates in a module of its own, with no change to a frozen file, and tested: see [the experiments after the evaluation](v2-experiments.md).
- Many labels share a reference passage. The 121 development anchors are 35 distinct passages and the 147 held-out anchors are 42. On held-out BM25 finds 28 of the 42 for at least one label, `claude-haiku-5-5` on the top 50 finds 32, and `claude-opus-5-5` 33. Most of the gain is the same passages reaching more of the labels that need them.
- Four of the 147 held-out anchors are in no chunk of either size, so no ranking can find them.
- Each language model setting was run once. Its answers are stored, and a new run can differ.
- The held-out trials were opened on December 2. Before the language model settings were named, the depth at which BM25 holds the held-out anchors had been counted. The settings were taken from the development rule, which chose the top 30 on 90-word chunks. The top 50 and top 100 rows were named as a sensitivity check before scoring, and neither is the chosen setting. A retriever picked with these held-out numbers in view cannot be given a clean score on the same three trials.
- The rerankers send the label and SAP passages to the Anthropic API, as the systems do.

## Reproducing

The grid on the development trials, with local models only:

```
python3 benchmark/retrieval_experiments.py --partition development \
  --pdf NCT03469934:anb020.pdf --pdf NCT02128555:tarva.pdf --pdf ISRCTN12368131:april.pdf \
  --out results/retrieval-experiments-2026-12-03/development
```

A named list on another partition, with no choosing. The script refuses the held-out partition without `--configs`, so the grid cannot be run there by mistake. A list that holds a language model configuration needs `ANTHROPIC_API_KEY`:

```
python3 benchmark/retrieval_experiments.py --partition held_out \
  --pdf NCT03905330:march.pdf --pdf ISRCTN11079129:esee.pdf --pdf NCT03975894:taps2.pdf \
  --configs results/retrieval-experiments-2026-12-03/picks-llm.json \
  --out results/retrieval-experiments-2026-12-03/held_out-llm
```

The script needs `numpy` and `fastembed` (versions 2.5.3 and 0.9.1 here), which the systems do not need and `requirements.txt` does not install. `requirements-experiments.txt` lists `numpy`, and the checks on GitHub install it, so the tests of this script run there. The tests put stand-ins in place of the models and do not need `fastembed`. The text of each SAP is kept under a name that carries the file's checksum, the text recognition setting, and the extractor's version, so a changed file or setting is read again. The embedding and cross-encoder models run on the computer through `fastembed`. Vectors, scores, and model answers are cached under `runs/retrieval-experiments/`, which is not committed.
