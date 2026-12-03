# Retrieval experiments: held_out partition

Written by `benchmark/retrieval_experiments.py`. 8 configurations, 147 reference anchors on 76 components with evidence, from 3 trials. No system was changed.

The measure is how many reference anchors are found within a budget of words, so that chunks of different sizes are compared at the same amount of text. An anchor is found when a returned chunk is on its page and holds its quotation. Complete means every evidence group of a component is covered. Top-k columns compare only chunks of one size.

## The baseline the systems use

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 54/147 | 14/76 | 34/147 | 46/147 | 32/147 | 9/147 |


## The configurations named for this run

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-45-30 | BM25 | 61/147 | 16/76 | 43/147 | 41/147 | 22/147 | 10/147 |
| para-90-60 | hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s | 61/147 | 18/76 | 32/147 | 44/147 | 23/147 | 7/147 |
| para-90-60 | hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s | 54/147 | 14/76 | 38/147 | 47/147 | 33/147 | 9/147 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · bge-base-en-v1.5 | 61/147 | 15/76 | 45/147 | 41/147 | 23/147 | 9/147 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · all-MiniLM-L6-v2 | 58/147 | 14/76 | 41/147 | 39/147 | 23/147 | 9/147 |
| para-45-30 | rerank top 20 of [BM25] with jina-reranker-v1-tiny-en blended with the first stage | 61/147 | 16/76 | 42/147 | 40/147 | 27/147 | 9/147 |
| para-90-60 | rerank top 50 of [BM25] with jina-reranker-v1-tiny-en blended with the first stage | 51/147 | 13/76 | 34/147 | 48/147 | 31/147 | 11/147 |


By trial, anchors found in 900 words:

| Chunks | Ranking | NCT03905330 | ISRCTN11079129 | NCT03975894 |
| --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 26/76 | 21/60 | 7/11 |
| para-45-30 | BM25 | 26/76 | 28/60 | 7/11 |
| para-90-60 | hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s | 28/76 | 26/60 | 7/11 |
| para-90-60 | hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s | 24/76 | 23/60 | 7/11 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · bge-base-en-v1.5 | 26/76 | 28/60 | 7/11 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · all-MiniLM-L6-v2 | 27/76 | 24/60 | 7/11 |
| para-45-30 | rerank top 20 of [BM25] with jina-reranker-v1-tiny-en blended with the first stage | 26/76 | 28/60 | 7/11 |
| para-90-60 | rerank top 50 of [BM25] with jina-reranker-v1-tiny-en blended with the first stage | 24/76 | 20/60 | 7/11 |
