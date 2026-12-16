# Run comparison: held-out partition

An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open when the systems compared here were built, so it is not a second evaluation.

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| base | 82 | 73/82 (89%) | 80% to 94% | 96/147 (65%) | 39/76 (51%) | 101/235 (43%) | 0 | 3 | 0 |
| base_audit | 82 | 67/82 (82%) | 72% to 89% | 96/147 (65%) | 39/76 (51%) | 101/235 (43%) | 0 | 3 | 0 |
| base_look | 82 | 71/82 (87%) | 78% to 92% | 96/147 (65%) | 39/76 (51%) | 101/239 (42%) | 0 | 3 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| base | 96/147 (65%) | 85/147 (58%) | 235/235 (100%) | 150 |
| base_audit | 96/147 (65%) | 85/147 (58%) | 235/235 (100%) | 150 |
| base_look | 96/147 (65%) | 85/147 (58%) | 239/239 (100%) | 154 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| base | 59/60 (98%) | 8/14 (57%) | 5/6 (83%) | 1/2 (50%) |
| base_audit | 51/60 (85%) | 10/14 (71%) | 5/6 (83%) | 1/2 (50%) |
| base_look | 55/60 (92%) | 10/14 (71%) | 5/6 (83%) | 1/2 (50%) |

## Against base

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base_audit | 82 | 2 | 8 | -6 | 0.11 | +0 | +0 | +0 |
| base_look | 82 | 2 | 4 | -2 | 0.69 | +0 | +0 | +4 |

### base_audit

Fixed: ISRCTN11079129-TABLE-6:overall, NCT03905330-LISTING-16.7.1:itt

Broken: ISRCTN11079129-TABLE-6:fu1-median, ISRCTN11079129-TABLE-6:fu3-median, ISRCTN11079129-TABLE-6:fu3-range, NCT03905330-LISTING-16.7.1:cfb-observed, NCT03905330-LISTING-16.7.1:clinic-visit, NCT03905330-LISTING-16.7.1:pfic-type, NCT03905330-LISTING-16.7.1:subject, NCT03905330-TABLE-14.2.2.2.1:diff-p

### base_look

Fixed: ISRCTN11079129-TABLE-6:overall, NCT03905330-LISTING-16.7.1:itt

Broken: NCT03905330-LISTING-16.7.1:cfb-observed, NCT03905330-LISTING-16.7.1:clinic-visit, NCT03905330-LISTING-16.7.1:pfic-type, NCT03905330-LISTING-16.7.1:subject
