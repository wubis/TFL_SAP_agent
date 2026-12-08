# Run comparison: held-out partition

An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open when the systems compared here were built, so it is not a second evaluation.

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| two | 82 | 74/82 (90%) | 82% to 95% | 97/147 (66%) | 40/76 (53%) | 106/240 (44%) | 0 | 2 | 0 |
| two_audit | 82 | 72/82 (88%) | 79% to 93% | 97/147 (66%) | 40/76 (53%) | 106/240 (44%) | 0 | 2 | 0 |
| two_look | 82 | 73/82 (89%) | 80% to 94% | 97/147 (66%) | 40/76 (53%) | 106/241 (44%) | 0 | 2 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| two | 97/147 (66%) | 87/147 (59%) | 240/240 (100%) | 152 |
| two_audit | 97/147 (66%) | 87/147 (59%) | 240/240 (100%) | 152 |
| two_look | 97/147 (66%) | 87/147 (59%) | 241/241 (100%) | 153 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| two | 59/60 (98%) | 8/14 (57%) | 5/6 (83%) | 2/2 (100%) |
| two_audit | 55/60 (92%) | 10/14 (71%) | 5/6 (83%) | 2/2 (100%) |
| two_look | 56/60 (93%) | 10/14 (71%) | 5/6 (83%) | 2/2 (100%) |

## Against two

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| two_audit | 82 | 2 | 4 | -2 | 0.69 | +0 | +0 | +0 |
| two_look | 82 | 2 | 3 | -1 | 1.00 | +0 | +0 | +1 |

### two_audit

Fixed: ISRCTN11079129-TABLE-6:overall, NCT03905330-LISTING-16.7.1:itt

Broken: ISRCTN11079129-TABLE-6:fu1-range, ISRCTN11079129-TABLE-6:fu3-range, NCT03905330-LISTING-16.7.1:cfb-observed, NCT03905330-LISTING-16.7.1:value

### two_look

Fixed: ISRCTN11079129-TABLE-6:overall, NCT03905330-LISTING-16.7.1:itt

Broken: ISRCTN11079129-TABLE-6:fu3-range, NCT03905330-LISTING-16.7.1:cfb-observed, NCT03905330-LISTING-16.7.1:value
