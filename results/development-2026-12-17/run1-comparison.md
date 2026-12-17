# Run comparison: development partition

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| one-pass | 82 | 73/82 (89%) | 80% to 94% | 107/121 (88%) | 55/66 (83%) | 118/186 (63%) | 1 | 3 | 0 |
| two-pass | 82 | 77/82 (94%) | 87% to 97% | 109/121 (90%) | 56/66 (85%) | 123/193 (64%) | 0 | 2 | 0 |
| agent | 82 | 77/82 (94%) | 87% to 97% | 109/121 (90%) | 56/66 (85%) | 126/209 (60%) | 0 | 0 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified in the cited passage | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| one-pass | 107/121 (88%) | 87/121 (72%) | 185/186 (99%) | 97 |
| two-pass | 109/121 (90%) | 89/121 (74%) | 193/193 (100%) | 103 |
| agent | 109/121 (90%) | 90/121 (74%) | 209/209 (100%) | 119 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

Quotations verified is a passage-level check here: the quotation is whole words of the passage the link cites. `benchmark/evaluate.py` reports the page-level check, which also accepts a quotation found elsewhere on the cited page.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| one-pass | 35/35 (100%) | 20/22 (91%) | 15/16 (94%) | 3/9 (33%) |
| two-pass | 35/35 (100%) | 20/22 (91%) | 15/16 (94%) | 7/9 (78%) |
| agent | 35/35 (100%) | 19/22 (86%) | 16/16 (100%) | 7/9 (78%) |

## Against one-pass

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| two-pass | 82 | 5 | 1 | +4 | 0.22 | +2 | +1 | +7 |
| agent | 82 | 5 | 1 | +4 | 0.22 | +2 | +1 | +23 |

### two-pass

Fixed: ISRCTN12368131-TABLE-APP3:intervention-arm, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-FIGURE-14.4.2.1:placebo-legend, NCT03469934-TABLE-14.2.1.1:anb020-column, NCT03469934-TABLE-14.2.1.1:placebo-column

Broken: ISRCTN12368131-TABLE-APP3:control-arm

### agent

Fixed: ISRCTN12368131-TABLE-APP3:p-value, NCT03469934-FIGURE-14.4.2.1:anb020-legend, NCT03469934-FIGURE-14.4.2.1:placebo-legend, NCT03469934-TABLE-14.2.1.1:anb020-column, NCT03469934-TABLE-14.2.1.1:placebo-column

Broken: ISRCTN12368131-TABLE-APP3:control-arm
