# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| haiku_two_1 | 82 | 58/82 (71%) | 60% to 79% | 81/121 (67%) | 39/66 (59%) | 97/211 (46%) | 24 | 13 | 0 |
| haiku_two_2 | 82 | 57/82 (70%) | 59% to 78% | 86/121 (71%) | 42/66 (64%) | 100/212 (47%) | 24 | 6 | 0 |
| haiku_two_3 | 82 | 62/82 (76%) | 65% to 84% | 82/121 (68%) | 37/66 (56%) | 92/213 (43%) | 35 | 13 | 0 |
| haiku_board_1 | 82 | 57/82 (70%) | 59% to 78% | 94/121 (78%) | 46/66 (70%) | 113/210 (54%) | 5 | 6 | 0 |
| haiku_board_2 | 82 | 53/82 (65%) | 54% to 74% | 90/121 (74%) | 42/66 (64%) | 110/209 (53%) | 7 | 6 | 0 |
| haiku_opus_board_1 | 82 | 52/82 (63%) | 53% to 73% | 88/121 (73%) | 45/66 (68%) | 109/224 (49%) | 5 | 17 | 0 |
| haiku_opus_board_2 | 82 | 57/82 (70%) | 59% to 78% | 97/121 (80%) | 48/66 (73%) | 116/211 (55%) | 8 | 5 | 0 |
| opus_two_1 | 82 | 78/82 (95%) | 88% to 98% | 107/121 (88%) | 54/66 (82%) | 117/188 (62%) | 0 | 3 | 0 |
| opus_board_1 | 82 | 76/82 (93%) | 85% to 97% | 107/121 (88%) | 54/66 (82%) | 116/190 (61%) | 0 | 4 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| haiku_two_1 | 81/121 (67%) | 62/121 (51%) | 187/211 (89%) | 124 |
| haiku_two_2 | 86/121 (71%) | 63/121 (52%) | 188/212 (89%) | 124 |
| haiku_two_3 | 82/121 (68%) | 58/121 (48%) | 178/213 (84%) | 120 |
| haiku_board_1 | 94/121 (78%) | 68/121 (56%) | 205/210 (98%) | 136 |
| haiku_board_2 | 90/121 (74%) | 69/121 (57%) | 202/209 (97%) | 132 |
| haiku_opus_board_1 | 88/121 (73%) | 71/121 (59%) | 219/224 (98%) | 148 |
| haiku_opus_board_2 | 97/121 (80%) | 70/121 (58%) | 203/211 (96%) | 133 |
| opus_two_1 | 107/121 (88%) | 87/121 (72%) | 188/188 (100%) | 101 |
| opus_board_1 | 107/121 (88%) | 86/121 (71%) | 190/190 (100%) | 103 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| haiku_two_1 | 33/35 (94%) | 11/22 (50%) | 12/16 (75%) | 2/9 (22%) |
| haiku_two_2 | 32/35 (91%) | 9/22 (41%) | 13/16 (81%) | 3/9 (33%) |
| haiku_two_3 | 34/35 (97%) | 12/22 (55%) | 12/16 (75%) | 4/9 (44%) |
| haiku_board_1 | 31/35 (89%) | 9/22 (41%) | 14/16 (88%) | 3/9 (33%) |
| haiku_board_2 | 26/35 (74%) | 10/22 (45%) | 13/16 (81%) | 4/9 (44%) |
| haiku_opus_board_1 | 28/35 (80%) | 10/22 (45%) | 10/16 (62%) | 4/9 (44%) |
| haiku_opus_board_2 | 30/35 (86%) | 10/22 (45%) | 14/16 (88%) | 3/9 (33%) |
| opus_two_1 | 35/35 (100%) | 21/22 (95%) | 15/16 (94%) | 7/9 (78%) |
| opus_board_1 | 35/35 (100%) | 19/22 (86%) | 15/16 (94%) | 7/9 (78%) |

## Against haiku_two_1

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| haiku_two_2 | 82 | 4 | 5 | -1 | 1.00 | +5 | +3 | +1 |
| haiku_two_3 | 82 | 5 | 1 | +4 | 0.22 | +1 | -2 | +2 |
| haiku_board_1 | 82 | 5 | 6 | -1 | 1.00 | +13 | +7 | -1 |
| haiku_board_2 | 82 | 6 | 11 | -5 | 0.33 | +9 | +3 | -2 |
| haiku_opus_board_1 | 82 | 4 | 10 | -6 | 0.18 | +7 | +6 | +13 |
| haiku_opus_board_2 | 82 | 6 | 7 | -1 | 1.00 | +16 | +9 | +0 |
| opus_two_1 | 82 | 21 | 1 | +20 | 0.00 | +26 | +15 | -23 |
| opus_board_1 | 82 | 21 | 3 | +18 | 0.00 | +26 | +15 | -21 |

### haiku_two_2

Fixed: ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:visit-column

Broken: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-CHALLENGE-FEV1:standard-deviation, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:actual-fev1

### haiku_two_3

Fixed: ISRCTN12368131-TABLE-APP3:effect-ci, ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:visit-column

Broken: NCT03469934-TABLE-14.2.1.1:predicted-baseline-ci

### haiku_board_1

Fixed: ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column

Broken: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:promis-row, NCT02128555-TABLE-S4:week-26-moxfq, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:cfb-actual, NCT03469934-LISTING-16.2.6.2:patient-treatment

### haiku_board_2

Fixed: ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:anb020-column

Broken: ISRCTN12368131-TABLE-APP3:baseline-adjustment, ISRCTN12368131-TABLE-APP3:promis-row, ISRCTN12368131-TABLE-APP3:table-title, ISRCTN12368131-TABLE-APP3:three-month-visit, NCT02128555-TABLE-S4:tar-arm, NCT02128555-TABLE-S4:week-26-moxfq, NCT03469934-CHALLENGE-FEV1:standard-deviation, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:patient-treatment, NCT03469934-TABLE-14.2.1.1:group-n-footnote, NCT03469934-TABLE-14.2.1.1:predicted-screening-ci

### haiku_opus_board_1

Fixed: ISRCTN12368131-TABLE-APP3:effect-ci, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-TABLE-14.2.1.1:anb020-column

Broken: ISRCTN12368131-TABLE-APP3:intervention-arm, ISRCTN12368131-TABLE-APP3:promis-row, NCT02128555-TABLE-S4:week-26-moxfq, NCT03469934-CHALLENGE-FEV1:mean-change, NCT03469934-CHALLENGE-FEV1:placebo, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-LISTING-16.2.6.2:age-gender, NCT03469934-LISTING-16.2.6.2:patient-treatment, NCT03469934-TABLE-14.2.1.1:predicted-baseline-ci

### haiku_opus_board_2

Fixed: ISRCTN12368131-TABLE-APP3:effect-ci, ISRCTN12368131-TABLE-APP3:p-value, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:anb020-column

Broken: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, NCT02128555-TABLE-S4:arthrodesis-arm, NCT02128555-TABLE-S4:week-26-moxfq, NCT02128555-TABLE-S4:week-52-moxfq, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:actual-fev1

### opus_two_1

Fixed: ISRCTN12368131-TABLE-APP3:effect-ci, ISRCTN12368131-TABLE-APP3:mean-difference, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-FIGURE-14.4.2.1:illustrative-plot-note, NCT03469934-FIGURE-14.4.2.1:placebo-legend, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:anb020-column, NCT03469934-TABLE-14.2.1.1:contributed-observation-count, NCT03469934-TABLE-14.2.1.1:placebo-column, NCT03469934-TABLE-14.2.1.1:predicted-baseline-mean-sd, NCT03469934-TABLE-14.2.1.1:predicted-baseline-median, NCT03469934-TABLE-14.2.1.1:predicted-baseline-n, NCT03469934-TABLE-14.2.1.1:predicted-baseline-range, NCT03469934-TABLE-14.2.1.1:predicted-post-ci, NCT03469934-TABLE-14.2.1.1:predicted-screening-mean, NCT03469934-TABLE-14.2.1.1:predicted-screening-median, NCT03469934-TABLE-14.2.1.1:predicted-screening-range, NCT03469934-TABLE-14.2.1.1:visit-baseline, NCT03469934-TABLE-14.2.1.1:visit-screening

Broken: NCT03469934-LISTING-16.2.6.2:patient-treatment

### opus_board_1

Fixed: ISRCTN12368131-TABLE-APP3:effect-ci, ISRCTN12368131-TABLE-APP3:mean-difference, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-FIGURE-14.4.2.1:illustrative-plot-note, NCT03469934-FIGURE-14.4.2.1:placebo-legend, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:anb020-column, NCT03469934-TABLE-14.2.1.1:contributed-observation-count, NCT03469934-TABLE-14.2.1.1:placebo-column, NCT03469934-TABLE-14.2.1.1:predicted-baseline-mean-sd, NCT03469934-TABLE-14.2.1.1:predicted-baseline-median, NCT03469934-TABLE-14.2.1.1:predicted-baseline-n, NCT03469934-TABLE-14.2.1.1:predicted-baseline-range, NCT03469934-TABLE-14.2.1.1:predicted-post-ci, NCT03469934-TABLE-14.2.1.1:predicted-screening-mean, NCT03469934-TABLE-14.2.1.1:predicted-screening-median, NCT03469934-TABLE-14.2.1.1:predicted-screening-range, NCT03469934-TABLE-14.2.1.1:visit-baseline, NCT03469934-TABLE-14.2.1.1:visit-screening

Broken: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-LISTING-16.2.6.2:patient-treatment
