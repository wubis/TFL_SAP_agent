# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| two_1 | 82 | 78/82 (95%) | 88% to 98% | 107/121 (88%) | 54/66 (82%) | 117/188 (62%) | 0 | 3 | 0 |
| exemplars_1 | 82 | 75/82 (91%) | 83% to 96% | 107/121 (88%) | 54/66 (82%) | 120/203 (59%) | 0 | 4 | 0 |
| two_2 | 82 | 77/82 (94%) | 87% to 97% | 108/121 (89%) | 55/66 (83%) | 120/186 (65%) | 0 | 3 | 0 |
| two_3 | 82 | 75/82 (91%) | 83% to 96% | 107/121 (88%) | 54/66 (82%) | 119/186 (64%) | 0 | 3 | 0 |
| one_1 | 82 | 74/82 (90%) | 82% to 95% | 106/121 (88%) | 55/66 (83%) | 117/181 (65%) | 0 | 3 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| two_1 | 107/121 (88%) | 87/121 (72%) | 188/188 (100%) | 101 |
| exemplars_1 | 107/121 (88%) | 86/121 (71%) | 203/203 (100%) | 116 |
| two_2 | 108/121 (89%) | 87/121 (72%) | 186/186 (100%) | 99 |
| two_3 | 107/121 (88%) | 87/121 (72%) | 186/186 (100%) | 99 |
| one_1 | 106/121 (88%) | 83/121 (69%) | 181/181 (100%) | 98 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| two_1 | 35/35 (100%) | 21/22 (95%) | 15/16 (94%) | 7/9 (78%) |
| exemplars_1 | 33/35 (94%) | 20/22 (91%) | 15/16 (94%) | 7/9 (78%) |
| two_2 | 35/35 (100%) | 20/22 (91%) | 15/16 (94%) | 7/9 (78%) |
| two_3 | 35/35 (100%) | 18/22 (82%) | 15/16 (94%) | 7/9 (78%) |
| one_1 | 35/35 (100%) | 21/22 (95%) | 15/16 (94%) | 3/9 (33%) |

## Against two_1

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| exemplars_1 | 82 | 1 | 4 | -3 | 0.38 | +0 | +0 | +15 |
| two_2 | 82 | 0 | 1 | -1 | 1.00 | +1 | +1 | -2 |
| two_3 | 82 | 0 | 3 | -3 | 0.25 | +0 | +0 | -2 |
| one_1 | 82 | 0 | 4 | -4 | 0.12 | -1 | +1 | -7 |

### exemplars_1

Fixed: ISRCTN12368131-TABLE-APP3:p-value

Broken: ISRCTN12368131-TABLE-APP3:effect-ci, ISRCTN12368131-TABLE-APP3:mean-and-sd, ISRCTN12368131-TABLE-APP3:mean-difference, NCT03469934-LISTING-16.2.6.2:age-gender

### two_2

Fixed: none

Broken: ISRCTN12368131-TABLE-APP3:control-arm

### two_3

Fixed: none

Broken: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-TABLE-14.2.1.1:visit-screening

### one_1

Fixed: none

Broken: NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-FIGURE-14.4.2.1:placebo-legend, NCT03469934-TABLE-14.2.1.1:anb020-column, NCT03469934-TABLE-14.2.1.1:placebo-column
