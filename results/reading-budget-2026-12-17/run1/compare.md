# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| agent | 82 | 69/82 (84%) | 75% to 90% | 100/121 (83%) | 52/66 (79%) | 109/194 (56%) | 0 | 4 | 0 |
| first8 | 82 | 62/82 (76%) | 65% to 84% | 69/121 (57%) | 29/66 (44%) | 79/145 (54%) | 1 | 2 | 0 |
| count | 82 | 60/82 (73%) | 63% to 82% | 82/121 (68%) | 42/66 (64%) | 91/150 (61%) | 0 | 0 | 0 |
| replay | 82 | 71/82 (87%) | 78% to 92% | 94/121 (78%) | 50/66 (76%) | 106/162 (65%) | 0 | 0 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified in the cited passage | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| agent | 100/121 (83%) | 82/121 (68%) | 194/194 (100%) | 111 |
| first8 | 69/121 (57%) | 51/121 (42%) | 144/145 (99%) | 92 |
| count | 82/121 (68%) | 65/121 (54%) | 150/150 (100%) | 83 |
| replay | 94/121 (78%) | 77/121 (64%) | 162/162 (100%) | 84 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

Quotations verified is a passage-level check here: the quotation is whole words of the passage the link cites. `benchmark/evaluate.py` reports the page-level check, which also accepts a quotation found elsewhere on the cited page.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| agent | 32/35 (91%) | 19/22 (86%) | 15/16 (94%) | 3/9 (33%) |
| first8 | 25/35 (71%) | 20/22 (91%) | 15/16 (94%) | 2/9 (22%) |
| count | 26/35 (74%) | 16/22 (73%) | 16/16 (100%) | 2/9 (22%) |
| replay | 32/35 (91%) | 20/22 (91%) | 16/16 (100%) | 3/9 (33%) |

## Against agent

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| first8 | 82 | 4 | 11 | -7 | 0.12 | -31 | -23 | -49 |
| count | 82 | 2 | 11 | -9 | 0.02 | -18 | -10 | -44 |
| replay | 82 | 4 | 2 | +2 | 0.69 | -6 | -2 | -32 |

### first8

Fixed: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, ISRCTN12368131-TABLE-APP3:p-value, NCT03469934-LISTING-16.2.6.2:patient-treatment

Broken: ISRCTN12368131-TABLE-APP3:mean-difference, NCT03469934-CHALLENGE-FEV1:mean-change, NCT03469934-CHALLENGE-FEV1:standard-deviation, NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-LISTING-16.2.6.2:population, NCT03469934-LISTING-16.2.6.2:title, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:group-n-footnote, NCT03469934-TABLE-14.2.1.1:predicted-post-ci, NCT03469934-TABLE-14.2.1.1:predicted-screening-range, NCT03469934-TABLE-14.2.1.1:visit-screening

### count

Fixed: ISRCTN12368131-TABLE-APP3:intervention-arm, ISRCTN12368131-TABLE-APP3:p-value

Broken: ISRCTN12368131-TABLE-APP3:mean-difference, NCT03469934-CHALLENGE-FEV1:standard-deviation, NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-LISTING-16.2.6.2:population, NCT03469934-LISTING-16.2.6.2:title, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:group-n-footnote, NCT03469934-TABLE-14.2.1.1:predicted-baseline-median, NCT03469934-TABLE-14.2.1.1:predicted-baseline-range, NCT03469934-TABLE-14.2.1.1:predicted-screening-range, NCT03469934-TABLE-14.2.1.1:visit-screening

### replay

Fixed: ISRCTN12368131-TABLE-APP3:control-arm, ISRCTN12368131-TABLE-APP3:intervention-arm, ISRCTN12368131-TABLE-APP3:mean-and-sd, ISRCTN12368131-TABLE-APP3:p-value

Broken: NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-TABLE-14.2.1.1:visit-screening
