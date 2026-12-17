# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| agent | 82 | 67/82 (82%) | 72% to 89% | 96/121 (79%) | 49/66 (74%) | 110/188 (59%) | 0 | 0 | 0 |
| first8 | 82 | 61/82 (74%) | 64% to 83% | 67/121 (55%) | 29/66 (44%) | 78/135 (58%) | 1 | 0 | 0 |
| count | 82 | 62/82 (76%) | 65% to 84% | 78/121 (64%) | 39/66 (59%) | 86/139 (62%) | 0 | 0 | 0 |
| replay | 82 | 70/82 (85%) | 76% to 91% | 89/121 (74%) | 46/66 (70%) | 98/154 (64%) | 1 | 0 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified in the cited passage | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| agent | 96/121 (79%) | 77/121 (64%) | 188/188 (100%) | 110 |
| first8 | 67/121 (55%) | 52/121 (43%) | 134/135 (99%) | 81 |
| count | 78/121 (64%) | 59/121 (49%) | 139/139 (100%) | 79 |
| replay | 89/121 (74%) | 72/121 (60%) | 153/154 (99%) | 80 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

Quotations verified is a passage-level check here: the quotation is whole words of the passage the link cites. `benchmark/evaluate.py` reports the page-level check, which also accepts a quotation found elsewhere on the cited page.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| agent | 31/35 (89%) | 17/22 (77%) | 16/16 (100%) | 3/9 (33%) |
| first8 | 26/35 (74%) | 17/22 (77%) | 16/16 (100%) | 2/9 (22%) |
| count | 27/35 (77%) | 17/22 (77%) | 16/16 (100%) | 2/9 (22%) |
| replay | 30/35 (86%) | 21/22 (95%) | 16/16 (100%) | 3/9 (33%) |

## Against agent

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| first8 | 82 | 4 | 10 | -6 | 0.18 | -29 | -20 | -53 |
| count | 82 | 3 | 8 | -5 | 0.23 | -18 | -10 | -49 |
| replay | 82 | 4 | 1 | +3 | 0.38 | -7 | -3 | -34 |

### first8

Fixed: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-FIGURE-14.4.2.1:count-axis, NCT03469934-FIGURE-14.4.2.1:time-axis

Broken: ISRCTN12368131-TABLE-APP3:mean-and-sd, ISRCTN12368131-TABLE-APP3:mean-difference, NCT03469934-LISTING-16.2.6.2:cfb-actual, NCT03469934-LISTING-16.2.6.2:population, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:group-n-footnote, NCT03469934-TABLE-14.2.1.1:predicted-baseline-n, NCT03469934-TABLE-14.2.1.1:predicted-post-median, NCT03469934-TABLE-14.2.1.1:predicted-screening-median, NCT03469934-TABLE-14.2.1.1:visit-screening

### count

Fixed: NCT03469934-FIGURE-14.4.2.1:count-axis, NCT03469934-FIGURE-14.4.2.1:time-axis, NCT03469934-LISTING-16.2.6.2:patient-treatment

Broken: ISRCTN12368131-TABLE-APP3:mean-and-sd, NCT03469934-LISTING-16.2.6.2:cfb-actual, NCT03469934-LISTING-16.2.6.2:population, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:group-n-footnote, NCT03469934-TABLE-14.2.1.1:predicted-baseline-median, NCT03469934-TABLE-14.2.1.1:predicted-screening-range, NCT03469934-TABLE-14.2.1.1:visit-screening

### replay

Fixed: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-FIGURE-14.4.2.1:count-axis, NCT03469934-FIGURE-14.4.2.1:time-axis

Broken: NCT03469934-LISTING-16.2.6.2:visit-column
