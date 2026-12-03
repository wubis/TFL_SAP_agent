# Retrieval experiments: development partition

Written by `benchmark/retrieval_experiments.py`. 213 configurations, 121 reference anchors on 66 components with evidence, from 3 trials. No system was changed.

The measure is how many reference anchors are found within a budget of words, so that chunks of different sizes are compared at the same amount of text. An anchor is found when a returned chunk is on its page and holds its quotation. Complete means every evidence group of a component is covered. Top-k columns compare only chunks of one size.

## The baseline the systems use

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 68/121 | 31/121 |


## Stage 1. Chunking, with BM25, each embedder, and plain hybrid

90 configurations. The fifteen best, then every BM25 row of the stage.

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-45-30 | BM25 | 87/121 | 42/66 | 74/121 | 72/121 | 49/121 | 22/121 |
| para-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 68/121 | 31/121 |
| section-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 70/121 | 31/121 |
| para-90-60 | hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s | 85/121 | 38/66 | 65/121 | 73/121 | 64/121 | 37/121 |
| section-90-60 | hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s | 84/121 | 38/66 | 66/121 | 75/121 | 65/121 | 38/121 |
| para-90-60 | hybrid RRF k=60 dense weight 1 · bge-small-en-v1.5 | 84/121 | 37/66 | 73/121 | 81/121 | 65/121 | 32/121 |
| para-150-100 | hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s | 83/121 | 39/66 | 71/121 | 81/121 | 69/121 | 31/121 |
| para-150-100 | BM25 | 83/121 | 38/66 | 72/121 | 83/121 | 78/121 | 41/121 |
| section-90-60 | hybrid RRF k=60 dense weight 1 · bge-small-en-v1.5 | 83/121 | 37/66 | 71/121 | 81/121 | 64/121 | 33/121 |
| para-250-150 | hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s | 82/121 | 38/66 | 71/121 | 80/121 | 69/121 | 28/121 |
| para-45-30 | hybrid RRF k=60 dense weight 1 · bge-base-en-v1.5 | 82/121 | 37/66 | 76/121 | 73/121 | 48/121 | 19/121 |
| para-150-100 | hybrid RRF k=60 dense weight 1 · bge-small-en-v1.5 | 82/121 | 37/66 | 68/121 | 82/121 | 72/121 | 38/121 |
| para-45-30 | hybrid RRF k=60 dense weight 1 · all-MiniLM-L6-v2 | 82/121 | 36/66 | 72/121 | 72/121 | 53/121 | 22/121 |
| section-90-60 | hybrid RRF k=60 dense weight 1 · all-MiniLM-L6-v2 | 82/121 | 36/66 | 69/121 | 77/121 | 65/121 | 27/121 |
| para-90-60 | hybrid RRF k=60 dense weight 1 · bge-base-en-v1.5 | 82/121 | 36/66 | 62/121 | 76/121 | 60/121 | 33/121 |


BM25 alone on each chunking:

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-45-30 | BM25 | 87/121 | 42/66 | 74/121 | 72/121 | 49/121 | 22/121 |
| para-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 68/121 | 31/121 |
| section-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 70/121 | 31/121 |
| para-150-100 | BM25 | 83/121 | 38/66 | 72/121 | 83/121 | 78/121 | 41/121 |
| para-250-150 | BM25 | 79/121 | 36/66 | 71/121 | 84/121 | 79/121 | 34/121 |
| section-150-100 | BM25 | 78/121 | 33/66 | 68/121 | 81/121 | 73/121 | 40/121 |
| page-90-60 | BM25 | 77/121 | 32/66 | 68/121 | 76/121 | 67/121 | 37/121 |
| page-150-100 | BM25 | 75/121 | 30/66 | 62/121 | 83/121 | 68/121 | 39/121 |
| page-250-150 | BM25 | 69/121 | 29/66 | 61/121 | 87/121 | 73/121 | 46/121 |
| page-whole | BM25 | 66/121 | 26/66 | 58/121 | 95/121 | 79/121 | 45/121 |


## Stage 2. Fusion tuned on the three best plain hybrids

75 configurations. The fifteen best, then every BM25 row of the stage.

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s | 87/121 | 42/66 | 75/121 | 82/121 | 70/121 | 31/121 |
| para-90-60 | hybrid RRF k=10 dense weight 0.25 · snowflake-arctic-embed-s | 87/121 | 42/66 | 75/121 | 82/121 | 70/121 | 32/121 |
| para-90-60 | hybrid RRF k=20 dense weight 0.25 · snowflake-arctic-embed-s | 87/121 | 42/66 | 75/121 | 80/121 | 70/121 | 36/121 |
| para-90-60 | hybrid score mix, dense share 0.1 · snowflake-arctic-embed-s | 87/121 | 42/66 | 74/121 | 81/121 | 70/121 | 33/121 |
| section-90-60 | hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s | 86/121 | 41/66 | 75/121 | 83/121 | 70/121 | 31/121 |
| section-90-60 | hybrid RRF k=10 dense weight 0.25 · snowflake-arctic-embed-s | 86/121 | 41/66 | 74/121 | 82/121 | 69/121 | 34/121 |
| section-90-60 | hybrid score mix, dense share 0.1 · snowflake-arctic-embed-s | 86/121 | 41/66 | 74/121 | 81/121 | 71/121 | 33/121 |
| section-90-60 | hybrid RRF k=20 dense weight 0.25 · snowflake-arctic-embed-s | 86/121 | 41/66 | 73/121 | 82/121 | 69/121 | 37/121 |
| para-90-60 | hybrid score mix, dense share 0.35 · bge-small-en-v1.5 | 86/121 | 39/66 | 74/121 | 84/121 | 68/121 | 43/121 |
| para-90-60 | hybrid score mix, dense share 0.5 · bge-small-en-v1.5 | 86/121 | 39/66 | 74/121 | 83/121 | 68/121 | 44/121 |
| para-90-60 | hybrid score mix, dense share 0.35 · snowflake-arctic-embed-s | 85/121 | 39/66 | 77/121 | 82/121 | 71/121 | 37/121 |
| section-90-60 | hybrid score mix, dense share 0.35 · snowflake-arctic-embed-s | 85/121 | 39/66 | 74/121 | 82/121 | 70/121 | 37/121 |
| para-90-60 | hybrid RRF k=60 dense weight 0.5 · bge-small-en-v1.5 | 85/121 | 39/66 | 73/121 | 84/121 | 69/121 | 32/121 |
| para-90-60 | hybrid RRF k=100 dense weight 0.5 · bge-small-en-v1.5 | 85/121 | 39/66 | 73/121 | 84/121 | 69/121 | 32/121 |
| section-90-60 | hybrid RRF k=20 dense weight 1 · snowflake-arctic-embed-s | 85/121 | 39/66 | 69/121 | 79/121 | 65/121 | 35/121 |


## Stage 3. A small cross-encoder reranker

48 configurations. The fifteen best, then every BM25 row of the stage.

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-45-30 | rerank top 20 of [BM25] with jina-reranker-v1-tiny-en blended with the first stage | 87/121 | 42/66 | 76/121 | 76/121 | 55/121 | 27/121 |
| para-45-30 | rerank top 20 of [BM25] with jina-reranker-v1-turbo-en blended with the first stage | 87/121 | 42/66 | 76/121 | 74/121 | 55/121 | 26/121 |
| para-45-30 | rerank top 20 of [BM25] with jina-reranker-v1-tiny-en | 87/121 | 42/66 | 75/121 | 73/121 | 53/121 | 24/121 |
| para-45-30 | rerank top 20 of [BM25] with ms-marco-MiniLM-L-6-v2 | 87/121 | 42/66 | 74/121 | 73/121 | 57/121 | 23/121 |
| para-45-30 | rerank top 20 of [BM25] with ms-marco-MiniLM-L-6-v2 blended with the first stage | 87/121 | 42/66 | 74/121 | 72/121 | 54/121 | 25/121 |
| para-45-30 | rerank top 20 of [BM25] with ms-marco-MiniLM-L-12-v2 blended with the first stage | 87/121 | 42/66 | 73/121 | 72/121 | 59/121 | 22/121 |
| para-45-30 | rerank top 20 of [BM25] with jina-reranker-v1-turbo-en | 87/121 | 42/66 | 72/121 | 69/121 | 57/121 | 23/121 |
| para-45-30 | rerank top 20 of [BM25] with ms-marco-MiniLM-L-12-v2 | 87/121 | 42/66 | 70/121 | 67/121 | 50/121 | 21/121 |
| para-90-60 | rerank top 20 of [hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s] with ms-marco-MiniLM-L-12-v2 | 86/121 | 40/66 | 75/121 | 80/121 | 69/121 | 36/121 |
| para-90-60 | rerank top 20 of [hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s] with ms-marco-MiniLM-L-12-v2 blended with the first stage | 85/121 | 40/66 | 77/121 | 82/121 | 72/121 | 35/121 |
| para-45-30 | rerank top 50 of [BM25] with ms-marco-MiniLM-L-12-v2 blended with the first stage | 85/121 | 40/66 | 71/121 | 69/121 | 58/121 | 22/121 |
| para-90-60 | rerank top 20 of [hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s] with jina-reranker-v1-turbo-en blended with the first stage | 85/121 | 39/66 | 78/121 | 83/121 | 71/121 | 38/121 |
| para-90-60 | rerank top 50 of [hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s] with jina-reranker-v1-turbo-en blended with the first stage | 85/121 | 39/66 | 75/121 | 81/121 | 70/121 | 37/121 |
| para-90-60 | rerank top 20 of [hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s] with jina-reranker-v1-tiny-en blended with the first stage | 84/121 | 39/66 | 80/121 | 84/121 | 73/121 | 36/121 |
| para-90-60 | rerank top 50 of [hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s] with jina-reranker-v1-tiny-en blended with the first stage | 84/121 | 39/66 | 80/121 | 84/121 | 74/121 | 36/121 |


## How many configurations beat the baseline

20 of 213 find more anchors in 900 words than the baseline, or as many with more complete components. With this many configurations tried on one set of anchors, the best of them is flattered by the choosing. A configuration chosen here has to be scored once on trials that played no part in the choice.
