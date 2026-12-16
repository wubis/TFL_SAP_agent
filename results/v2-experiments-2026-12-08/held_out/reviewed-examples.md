# Run comparison: held-out partition

An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open when the systems compared here were built, so it is not a second evaluation.

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| two_pass | 82 | 74/82 (90%) | 82% to 95% | 97/147 (66%) | 40/76 (53%) | 106/240 (44%) | 0 | 2 | 0 |
| with_examples | 82 | 74/82 (90%) | 82% to 95% | 98/147 (67%) | 41/76 (54%) | 105/247 (43%) | 1 | 7 | 0 |
| one_pass | 82 | 73/82 (89%) | 80% to 94% | 96/147 (65%) | 39/76 (51%) | 101/235 (43%) | 0 | 3 | 0 |
| agent | 82 | 73/82 (89%) | 80% to 94% | 102/147 (69%) | 45/76 (59%) | 111/265 (42%) | 0 | 8 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| two_pass | 97/147 (66%) | 87/147 (59%) | 240/240 (100%) | 152 |
| with_examples | 98/147 (67%) | 88/147 (60%) | 246/247 (100%) | 157 |
| one_pass | 96/147 (65%) | 85/147 (58%) | 235/235 (100%) | 150 |
| agent | 102/147 (69%) | 93/147 (63%) | 265/265 (100%) | 171 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| two_pass | 59/60 (98%) | 8/14 (57%) | 5/6 (83%) | 2/2 (100%) |
| with_examples | 59/60 (98%) | 9/14 (64%) | 4/6 (67%) | 2/2 (100%) |
| one_pass | 59/60 (98%) | 8/14 (57%) | 5/6 (83%) | 1/2 (50%) |
| agent | 59/60 (98%) | 8/14 (57%) | 4/6 (67%) | 2/2 (100%) |

## Against two_pass

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| with_examples | 82 | 1 | 1 | +0 | 1.00 | +1 | +1 | +7 |
| one_pass | 82 | 1 | 2 | -1 | 1.00 | -1 | -1 | -5 |
| agent | 82 | 1 | 2 | -1 | 1.00 | +5 | +5 | +25 |

### with_examples

Fixed: NCT03905330-LISTING-16.7.1:analysis-visit

Broken: NCT03905330-LISTING-16.7.1:flag-rule

### one_pass

Fixed: NCT03905330-TABLE-14.2.2.2.1:source-listings

Broken: ISRCTN11079129-FIGURE-3:time, NCT03905330-LISTING-16.7.1:flag-rule

### agent

Fixed: NCT03905330-TABLE-14.2.2.2.1:source-listings

Broken: NCT03905330-LISTING-16.7.1:age-sex, NCT03905330-LISTING-16.7.1:flag-rule
