# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| two | 82 | 77/82 (94%) | 87% to 97% | 109/121 (90%) | 56/66 (85%) | 123/193 (64%) | 0 | 2 | 0 |
| checked | 82 | 71/82 (87%) | 78% to 92% | 109/121 (90%) | 56/66 (85%) | 123/193 (64%) | 0 | 2 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified in the cited passage | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| two | 109/121 (90%) | 89/121 (74%) | 193/193 (100%) | 103 |
| checked | 109/121 (90%) | 89/121 (74%) | 193/193 (100%) | 103 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

Quotations verified is a passage-level check here: the quotation is whole words of the passage the link cites. `benchmark/evaluate.py` reports the page-level check, which also accepts a quotation found elsewhere on the cited page.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| two | 35/35 (100%) | 20/22 (91%) | 15/16 (94%) | 7/9 (78%) |
| checked | 27/35 (77%) | 22/22 (100%) | 15/16 (94%) | 7/9 (78%) |

## Against two

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| checked | 82 | 2 | 8 | -6 | 0.11 | +0 | +0 | +0 |

### checked

Fixed: ISRCTN12368131-TABLE-APP3:control-arm, NCT03469934-LISTING-16.2.6.2:patient-treatment

Broken: ISRCTN12368131-TABLE-APP3:mean-difference, NCT02128555-TABLE-S4:week-26-moxfq, NCT02128555-TABLE-S4:week-52-moxfq, NCT03469934-FIGURE-14.4.2.1:mean-ci, NCT03469934-LISTING-16.2.6.2:actual-fev1, NCT03469934-LISTING-16.2.6.2:cfb-actual, NCT03469934-LISTING-16.2.6.2:visit-column, NCT03469934-TABLE-14.2.1.1:group-n-footnote
