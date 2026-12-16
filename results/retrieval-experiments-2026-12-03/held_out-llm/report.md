# Retrieval experiments: held_out partition

Written by `benchmark/retrieval_experiments.py`. 6 configurations, 147 reference anchors on 76 components with evidence, from 3 trials. No system was changed.

The measure is how many reference anchors are found within a budget of words, so that chunks of different sizes are compared at the same amount of text. An anchor is found when a returned chunk is on its page and holds its quotation. Complete means every evidence group of a component is covered. Top-k columns compare only chunks of one size.

## The baseline the systems use

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 54/147 | 14/76 | 34/147 | 46/147 | 32/147 | 9/147 |


## The configurations named for this run

| Chunks | Ranking | Anchors in 900 words | Complete in 900 words | Anchors in 450 words | Anchors, top 10 chunks | Anchors, top 5 | Anchors, top 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| para-90-60 | claude-opus-5-5 at low effort names 12 of the top 50 of [BM25] | 111/147 | 48/76 | 100/147 | 109/147 | 95/147 | 56/147 |
| para-45-30 | claude-haiku-5-5 at low effort names 24 of the top 100 of [BM25] | 96/147 | 35/76 | 75/147 | 71/147 | 51/147 | 23/147 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 30 of [BM25] | 77/147 | 23/76 | 60/147 | 71/147 | 55/147 | 29/147 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 50 of [BM25] | 99/147 | 38/76 | 80/147 | 97/147 | 70/147 | 27/147 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 100 of [BM25] | 92/147 | 39/76 | 74/147 | 88/147 | 70/147 | 27/147 |


By trial, anchors found in 900 words:

| Chunks | Ranking | NCT03905330 | ISRCTN11079129 | NCT03975894 |
| --- | --- | --- | --- | --- |
| para-90-60 | BM25 | 26/76 | 21/60 | 7/11 |
| para-90-60 | claude-opus-5-5 at low effort names 12 of the top 50 of [BM25] | 48/76 | 56/60 | 7/11 |
| para-45-30 | claude-haiku-5-5 at low effort names 24 of the top 100 of [BM25] | 41/76 | 49/60 | 6/11 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 30 of [BM25] | 37/76 | 33/60 | 7/11 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 50 of [BM25] | 44/76 | 48/60 | 7/11 |
| para-90-60 | claude-haiku-5-5 at low effort names 12 of the top 100 of [BM25] | 37/76 | 48/60 | 7/11 |


Language model calls, one for each component with reference evidence. A component with none is not scored, so no call is made for it here, and the cost of these calls is less than the cost of reranking every label. The last column scales it to all the labels of these trials. Costs are estimates from the token counts.

| Ranking | Calls | Not answered | Tokens in | Tokens out | Estimated cost of these calls, US dollars | Labels in the trials | Estimated cost for every label, US dollars |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude-opus-5-5 at low effort names 12 of the top 50 of [BM25] | 76 | 0 | 734065 | 2582 | 2.9879 | 82 | 3.2238 |
| claude-haiku-5-5 at low effort names 24 of the top 100 of [BM25] | 76 | 0 | 870967 | 4450 | 0.0893 | 82 | 0.0964 |
| claude-haiku-5-5 at low effort names 12 of the top 30 of [BM25] | 76 | 0 | 467317 | 2850 | 0.0482 | 82 | 0.052 |
| claude-haiku-5-5 at low effort names 12 of the top 50 of [BM25] | 76 | 0 | 734065 | 2807 | 0.0748 | 82 | 0.0807 |
| claude-haiku-5-5 at low effort names 12 of the top 100 of [BM25] | 76 | 0 | 1370280 | 2820 | 0.1384 | 82 | 0.1493 |
