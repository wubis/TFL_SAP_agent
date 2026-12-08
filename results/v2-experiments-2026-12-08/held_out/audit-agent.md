# Run comparison: held-out partition

An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open when the systems compared here were built, so it is not a second evaluation.

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| agent | 82 | 73/82 (89%) | 80% to 94% | 102/147 (69%) | 45/76 (59%) | 111/265 (42%) | 0 | 8 | 0 |
| agent_audit | 82 | 71/82 (87%) | 78% to 92% | 102/147 (69%) | 45/76 (59%) | 111/265 (42%) | 0 | 8 | 0 |
| agent_look | 82 | 73/82 (89%) | 80% to 94% | 102/147 (69%) | 45/76 (59%) | 111/267 (42%) | 0 | 8 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| agent | 102/147 (69%) | 93/147 (63%) | 265/265 (100%) | 171 |
| agent_audit | 102/147 (69%) | 93/147 (63%) | 265/265 (100%) | 171 |
| agent_look | 102/147 (69%) | 93/147 (63%) | 267/267 (100%) | 173 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| agent | 59/60 (98%) | 8/14 (57%) | 4/6 (67%) | 2/2 (100%) |
| agent_audit | 55/60 (92%) | 10/14 (71%) | 4/6 (67%) | 2/2 (100%) |
| agent_look | 57/60 (95%) | 10/14 (71%) | 4/6 (67%) | 2/2 (100%) |

## Against agent

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| agent_audit | 82 | 2 | 4 | -2 | 0.69 | +0 | +0 | +0 |
| agent_look | 82 | 2 | 2 | +0 | 1.00 | +0 | +0 | +2 |

### agent_audit

Fixed: ISRCTN11079129-TABLE-6:fu1-n, NCT03905330-LISTING-16.7.1:itt

Broken: ISRCTN11079129-TABLE-6:fu2-median, NCT03905330-LISTING-16.7.1:baseline-lab, NCT03905330-LISTING-16.7.1:collection-date, NCT03905330-TABLE-14.2.2.2.1:diff-mean

### agent_look

Fixed: ISRCTN11079129-TABLE-6:fu1-n, NCT03905330-LISTING-16.7.1:itt

Broken: NCT03905330-LISTING-16.7.1:baseline-lab, NCT03905330-LISTING-16.7.1:collection-date
