# Retrieval experiments: development partition

Written by `benchmark/retrieval_experiments.py`. 17 configurations, 121 reference anchors on 66 components with evidence, from 3 trials. No system was changed.

The measure is how many reference anchors are found within a budget of words, so that chunks of different sizes are compared at the same amount of text. An anchor is found when a returned chunk is on its page and holds its quotation. Complete means every evidence group of a component is covered. Top-k columns compare only chunks of one size.

## The baseline the systems use

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 68/121 | 31/121 |


## The configurations named for this run

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · bge-small-en-v1.5 | 88/121 | 42/66 | 75/121 | 74/121 | 53/121 | 23/121 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · bge-small-en-v1.5 | 86/121 | 40/66 | 76/121 | 76/121 | 53/121 | 24/121 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · bge-small-en-v1.5 | 85/121 | 39/66 | 76/121 | 76/121 | 56/121 | 22/121 |
| para-45-30 | hybrid score mix, dense share 0.1 · bge-small-en-v1.5 | 86/121 | 40/66 | 75/121 | 75/121 | 53/121 | 25/121 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · bge-base-en-v1.5 | 90/121 | 43/66 | 74/121 | 73/121 | 51/121 | 25/121 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · bge-base-en-v1.5 | 87/121 | 41/66 | 75/121 | 73/121 | 51/121 | 25/121 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · bge-base-en-v1.5 | 85/121 | 39/66 | 76/121 | 73/121 | 51/121 | 25/121 |
| para-45-30 | hybrid score mix, dense share 0.1 · bge-base-en-v1.5 | 87/121 | 41/66 | 75/121 | 75/121 | 51/121 | 25/121 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s | 89/121 | 43/66 | 75/121 | 75/121 | 56/121 | 23/121 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · snowflake-arctic-embed-s | 88/121 | 42/66 | 75/121 | 75/121 | 56/121 | 25/121 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · snowflake-arctic-embed-s | 88/121 | 42/66 | 76/121 | 76/121 | 57/121 | 24/121 |
| para-45-30 | hybrid score mix, dense share 0.1 · snowflake-arctic-embed-s | 88/121 | 42/66 | 75/121 | 75/121 | 56/121 | 24/121 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · all-MiniLM-L6-v2 | 90/121 | 43/66 | 74/121 | 74/121 | 50/121 | 24/121 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · all-MiniLM-L6-v2 | 88/121 | 41/66 | 74/121 | 74/121 | 52/121 | 24/121 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · all-MiniLM-L6-v2 | 86/121 | 39/66 | 74/121 | 74/121 | 53/121 | 26/121 |
| para-45-30 | hybrid score mix, dense share 0.1 · all-MiniLM-L6-v2 | 88/121 | 42/66 | 74/121 | 74/121 | 50/121 | 26/121 |


By trial, anchors found in 900 words:

| Chunks | Ranking | NCT03469934 | NCT02128555 | ISRCTN12368131 |
| --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 66/96 | 7/11 | 12/14 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · bge-small-en-v1.5 | 67/96 | 9/11 | 12/14 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · bge-small-en-v1.5 | 66/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · bge-small-en-v1.5 | 65/96 | 9/11 | 11/14 |
| para-45-30 | hybrid score mix, dense share 0.1 · bge-small-en-v1.5 | 66/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · bge-base-en-v1.5 | 69/96 | 9/11 | 12/14 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · bge-base-en-v1.5 | 66/96 | 9/11 | 12/14 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · bge-base-en-v1.5 | 65/96 | 9/11 | 11/14 |
| para-45-30 | hybrid score mix, dense share 0.1 · bge-base-en-v1.5 | 67/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · snowflake-arctic-embed-s | 69/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · snowflake-arctic-embed-s | 68/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · snowflake-arctic-embed-s | 68/96 | 9/11 | 11/14 |
| para-45-30 | hybrid score mix, dense share 0.1 · snowflake-arctic-embed-s | 68/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=5 dense weight 0.25 · all-MiniLM-L6-v2 | 69/96 | 9/11 | 12/14 |
| para-45-30 | hybrid RRF k=10 dense weight 0.25 · all-MiniLM-L6-v2 | 68/96 | 9/11 | 11/14 |
| para-45-30 | hybrid RRF k=20 dense weight 0.25 · all-MiniLM-L6-v2 | 67/96 | 9/11 | 10/14 |
| para-45-30 | hybrid score mix, dense share 0.1 · all-MiniLM-L6-v2 | 68/96 | 9/11 | 11/14 |
