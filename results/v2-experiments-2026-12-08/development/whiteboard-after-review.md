# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| haiku_two_1 | 82 | 58/82 (71%) | 60% to 79% | 81/121 (67%) | 39/66 (59%) | 97/211 (46%) | 24 | 13 | 0 |
| haiku_board_first_version_1 | 82 | 57/82 (70%) | 59% to 78% | 94/121 (78%) | 46/66 (70%) | 113/210 (54%) | 5 | 6 | 0 |
| haiku_board_first_version_2 | 82 | 53/82 (65%) | 54% to 74% | 90/121 (74%) | 42/66 (64%) | 110/209 (53%) | 7 | 6 | 0 |
| haiku_board_changed | 82 | 57/82 (70%) | 59% to 78% | 90/121 (74%) | 45/66 (68%) | 110/214 (51%) | 7 | 5 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| haiku_two_1 | 81/121 (67%) | 62/121 (51%) | 187/211 (89%) | 124 |
| haiku_board_first_version_1 | 94/121 (78%) | 68/121 (56%) | 205/210 (98%) | 136 |
| haiku_board_first_version_2 | 90/121 (74%) | 69/121 (57%) | 202/209 (97%) | 132 |
| haiku_board_changed | 90/121 (74%) | 70/121 (58%) | 207/214 (97%) | 136 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| haiku_two_1 | 33/35 (94%) | 11/22 (50%) | 12/16 (75%) | 2/9 (22%) |
| haiku_board_first_version_1 | 31/35 (89%) | 9/22 (41%) | 14/16 (88%) | 3/9 (33%) |
| haiku_board_first_version_2 | 26/35 (74%) | 10/22 (45%) | 13/16 (81%) | 4/9 (44%) |
| haiku_board_changed | 28/35 (80%) | 10/22 (45%) | 14/16 (88%) | 5/9 (56%) |

## Against haiku_two_1

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| haiku_board_first_version_1 | 82 | 5 | 6 | -1 | 1.00 | +13 | +7 | -1 |
| haiku_board_first_version_2 | 82 | 6 | 11 | -5 | 0.33 | +9 | +3 | -2 |
| haiku_board_changed | 82 | 7 | 8 | -1 | 1.00 | +9 | +6 | +3 |

### haiku_board_first_version_1

Fixed: ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column

Broken: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:promis-row, NCT02128555-TABLE-S4:week-26-moxfq, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:cfb-actual, NCT03469934-LISTING-16.2.6.2:patient-treatment

### haiku_board_first_version_2

Fixed: ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:anb020-column

Broken: ISRCTN12368131-TABLE-APP3:baseline-adjustment, ISRCTN12368131-TABLE-APP3:promis-row, ISRCTN12368131-TABLE-APP3:table-title, ISRCTN12368131-TABLE-APP3:three-month-visit, NCT02128555-TABLE-S4:tar-arm, NCT02128555-TABLE-S4:week-26-moxfq, NCT03469934-CHALLENGE-FEV1:standard-deviation, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-LISTING-16.2.6.2:patient-treatment, NCT03469934-TABLE-14.2.1.1:group-n-footnote, NCT03469934-TABLE-14.2.1.1:predicted-screening-ci

### haiku_board_changed

Fixed: ISRCTN12368131-TABLE-APP3:effect-ci, ISRCTN12368131-TABLE-APP3:p-value, NCT02128555-TABLE-S4:table-title, NCT03469934-CHALLENGE-FEV1:invented-minimum, NCT03469934-LISTING-16.2.6.2:cfb-predicted, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:anb020-column

Broken: ISRCTN12368131-TABLE-APP3:intervention-arm, ISRCTN12368131-TABLE-APP3:three-month-visit, NCT02128555-TABLE-S4:arthrodesis-arm, NCT02128555-TABLE-S4:tar-arm, NCT02128555-TABLE-S4:week-26-moxfq, NCT02128555-TABLE-S4:week-52-moxfq, NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-LISTING-16.2.6.2:patient-treatment
