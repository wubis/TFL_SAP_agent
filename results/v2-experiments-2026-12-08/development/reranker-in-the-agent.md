# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| retrieved_bm25 | 82 | 71/82 (87%) | 78% to 92% | 97/121 (80%) | 50/66 (76%) | 109/188 (58%) | 0 | 0 | 0 |
| retrieved_rerank | 82 | 66/82 (80%) | 71% to 88% | 94/121 (78%) | 51/66 (77%) | 102/182 (56%) | 0 | 0 | 0 |
| full_1 | 82 | 77/82 (94%) | 87% to 97% | 108/121 (89%) | 55/66 (83%) | 120/203 (59%) | 0 | 3 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| retrieved_bm25 | 97/121 (80%) | 79/121 (65%) | 188/188 (100%) | 107 |
| retrieved_rerank | 94/121 (78%) | 77/121 (64%) | 182/182 (100%) | 104 |
| full_1 | 108/121 (89%) | 89/121 (74%) | 203/203 (100%) | 113 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| retrieved_bm25 | 33/35 (94%) | 19/22 (86%) | 16/16 (100%) | 3/9 (33%) |
| retrieved_rerank | 30/35 (86%) | 17/22 (77%) | 16/16 (100%) | 3/9 (33%) |
| full_1 | 35/35 (100%) | 20/22 (91%) | 15/16 (94%) | 7/9 (78%) |

## Against retrieved_bm25

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| retrieved_rerank | 82 | 1 | 6 | -5 | 0.12 | -3 | +1 | -6 |
| full_1 | 82 | 7 | 1 | +6 | 0.07 | +11 | +5 | +15 |

### retrieved_rerank

Fixed: NCT03469934-LISTING-16.2.6.2:actual-fev1

Broken: ISRCTN12368131-TABLE-APP3:mean-difference, NCT03469934-CHALLENGE-FEV1:anb020, NCT03469934-FIGURE-14.4.2.1:count-axis, NCT03469934-FIGURE-14.4.2.1:time-axis, NCT03469934-LISTING-16.2.6.2:title, NCT03469934-LISTING-16.2.6.2:visit-column

### full_1

Fixed: ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-FIGURE-14.4.2.1:placebo-legend, NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-LISTING-16.2.6.2:cfb-actual, NCT03469934-TABLE-14.2.1.1:anb020-column, NCT03469934-TABLE-14.2.1.1:placebo-column

Broken: ISRCTN12368131-TABLE-APP3:p-value
