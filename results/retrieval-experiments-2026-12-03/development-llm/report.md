# Retrieval experiments: development partition

Written by `benchmark/retrieval_experiments.py`. 8 configurations, 121 reference anchors on 66 components with evidence, from 3 trials. No system was changed.

The measure is how many reference anchors are found within a budget of words, so that chunks of different sizes are compared at the same amount of text. An anchor is found when a returned chunk is on its page and holds its quotation. Complete means every evidence group of a component is covered. Top-k columns compare only chunks of one size.

## The baseline the systems use

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 85/121 | 40/66 | 73/121 | 82/121 | 68/121 | 31/121 |


## The configurations named for this run

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 50 of [BM25] | 91/121 | 46/66 | 79/121 | 88/121 | 76/121 | 36/121 |
| para-90-60 | claude-haiku-5-5 at medium effort names 12 of the top 50 of [BM25] | 91/121 | 45/66 | 82/121 | 87/121 | 80/121 | 36/121 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 30 of [BM25] | 93/121 | 48/66 | 87/121 | 90/121 | 82/121 | 38/121 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 100 of [BM25] | 93/121 | 48/66 | 79/121 | 86/121 | 74/121 | 37/121 |
| para-45-30 | claude-haiku-5-5 at low effort names 24 of the top 100 of [BM25] | 98/121 | 50/66 | 82/121 | 78/121 | 71/121 | 28/121 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 50 of [hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s] | 84/121 | 39/66 | 81/121 | 83/121 | 78/121 | 41/121 |
| para-90-60 | claude-opus-5-5 at low effort names 12 of the top 50 of [BM25] | 101/121 | 52/66 | 97/121 | 101/121 | 96/121 | 53/121 |


By trial, anchors found in 900 words:

| Chunks | Ranking | NCT03469934 | NCT02128555 | ISRCTN12368131 |
| --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 66/96 | 7/11 | 12/14 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 50 of [BM25] | 73/96 | 6/11 | 12/14 |
| para-90-60 | claude-haiku-5-5 at medium effort names 12 of the top 50 of [BM25] | 74/96 | 6/11 | 11/14 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 30 of [BM25] | 74/96 | 7/11 | 12/14 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 100 of [BM25] | 74/96 | 7/11 | 12/14 |
| para-45-30 | claude-haiku-5-5 at low effort names 24 of the top 100 of [BM25] | 80/96 | 7/11 | 11/14 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 50 of [hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s] | 65/96 | 7/11 | 12/14 |
| para-90-60 | claude-opus-5-5 at low effort names 12 of the top 50 of [BM25] | 79/96 | 9/11 | 13/14 |


Language model calls, one for each component with reference evidence. A component with none is not scored, so no call is made for it here, and the cost of these calls is less than the cost of reranking every label. The last column scales it to all the labels of these trials. Costs are estimates from the token counts.

| Ranking | Calls | Not answered | Tokens in | Tokens out | Estimated cost of these calls, US dollars | Labels in the trials | Estimated cost for every label, US dollars |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude-haiku-5-5 at low effort names 12 of the top 50 of [BM25] | 66 | 0 | 613111 | 2326 | 0.0625 | 82 | 0.0777 |
| claude-haiku-5-5 at medium effort names 12 of the top 50 of [BM25] | 66 | 0 | 613111 | 7251 | 0.0649 | 82 | 0.0806 |
| claude-haiku-5-5 at low effort names 12 of the top 30 of [BM25] | 66 | 0 | 393902 | 2436 | 0.0406 | 82 | 0.0504 |
| claude-haiku-5-5 at low effort names 12 of the top 100 of [BM25] | 66 | 0 | 1076354 | 2376 | 0.1088 | 82 | 0.1352 |
| claude-haiku-5-5 at low effort names 24 of the top 100 of [BM25] | 66 | 0 | 780350 | 3968 | 0.08 | 82 | 0.0994 |
| claude-haiku-5-5 at low effort names 12 of the top 50 of [hybrid RRF k=60 dense weight 1 · snowflake-arctic-embed-s] | 66 | 0 | 579681 | 2414 | 0.0592 | 82 | 0.0736 |
| claude-opus-5-5 at low effort names 12 of the top 50 of [BM25] | 66 | 0 | 613111 | 2248 | 2.4974 | 82 | 3.1028 |
