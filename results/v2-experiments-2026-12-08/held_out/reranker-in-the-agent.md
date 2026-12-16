# Run comparison: held-out partition

An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open when the systems compared here were built, so it is not a second evaluation.

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| retrieved_bm25 | 82 | 71/82 (87%) | 78% to 92% | 90/147 (61%) | 36/76 (47%) | 97/252 (38%) | 0 | 6 | 0 |
| retrieved_rerank | 82 | 73/82 (89%) | 80% to 94% | 93/147 (63%) | 37/76 (49%) | 103/255 (40%) | 0 | 3 | 0 |
| whole_sap | 82 | 73/82 (89%) | 80% to 94% | 102/147 (69%) | 45/76 (59%) | 111/265 (42%) | 0 | 8 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| retrieved_bm25 | 90/147 (61%) | 78/147 (53%) | 252/252 (100%) | 174 |
| retrieved_rerank | 93/147 (63%) | 81/147 (55%) | 255/255 (100%) | 173 |
| whole_sap | 102/147 (69%) | 93/147 (63%) | 265/265 (100%) | 171 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| retrieved_bm25 | 58/60 (97%) | 8/14 (57%) | 4/6 (67%) | 1/2 (50%) |
| retrieved_rerank | 59/60 (98%) | 8/14 (57%) | 5/6 (83%) | 1/2 (50%) |
| whole_sap | 59/60 (98%) | 8/14 (57%) | 4/6 (67%) | 2/2 (100%) |

## Against retrieved_bm25

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| retrieved_rerank | 82 | 2 | 0 | +2 | 0.50 | +3 | +1 | +3 |
| whole_sap | 82 | 2 | 0 | +2 | 0.50 | +12 | +9 | +13 |

### retrieved_rerank

Fixed: NCT03905330-LISTING-16.7.1:age-sex, NCT03905330-LISTING-16.7.1:pfic-type

Broken: none

### whole_sap

Fixed: ISRCTN11079129-FIGURE-3:time, NCT03905330-LISTING-16.7.1:pfic-type

Broken: none
