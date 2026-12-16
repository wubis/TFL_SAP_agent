# Run comparison: held-out partition

An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open when the systems compared here were built, so it is not a second evaluation.

| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched | Unverified | Citations where the reference has none | Handed to reviewer |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| small_two_1 | 82 | 67/82 (82%) | 72% to 89% | 85/147 (58%) | 33/76 (43%) | 96/229 (42%) | 6 | 8 | 0 |
| small_two_2 | 82 | 66/82 (80%) | 71% to 88% | 79/147 (54%) | 30/76 (39%) | 84/224 (38%) | 13 | 6 | 0 |
| small_board_1 | 82 | 61/82 (74%) | 64% to 83% | 77/147 (52%) | 28/76 (37%) | 89/224 (40%) | 9 | 10 | 0 |
| small_board_2 | 82 | 63/82 (77%) | 67% to 85% | 78/147 (53%) | 29/76 (38%) | 91/223 (41%) | 14 | 7 | 0 |
| large_two | 82 | 74/82 (90%) | 82% to 95% | 97/147 (66%) | 40/76 (53%) | 106/240 (44%) | 0 | 2 | 0 |

The interval treats the components as independent. Components of one trial share a SAP, so the true uncertainty is wider.

## Evidence, three measures kept apart

| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | Quotations verified on the cited page | Verified quotations that overlap no reference passage |
| --- | --- | --- | --- | ---: |
| small_two_1 | 85/147 (58%) | 68/147 (46%) | 223/229 (97%) | 153 |
| small_two_2 | 79/147 (54%) | 66/147 (45%) | 211/224 (94%) | 145 |
| small_board_1 | 77/147 (52%) | 65/147 (44%) | 215/224 (96%) | 149 |
| small_board_2 | 78/147 (53%) | 62/147 (42%) | 209/223 (94%) | 146 |
| large_two | 97/147 (66%) | 87/147 (59%) | 240/240 (100%) | 152 |

The passage level credits a quotation that sits in the reference passage without touching the reference anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to decide which. `benchmark/adjudication.py` lists those links.

## Status correct by reference status

| System | supported | partially_supported | not_found_in_supplied_sap | needs_review |
| --- | --- | --- | --- | --- |
| small_two_1 | 57/60 (95%) | 5/14 (36%) | 3/6 (50%) | 2/2 (100%) |
| small_two_2 | 54/60 (90%) | 6/14 (43%) | 4/6 (67%) | 2/2 (100%) |
| small_board_1 | 50/60 (83%) | 6/14 (43%) | 3/6 (50%) | 2/2 (100%) |
| small_board_2 | 54/60 (90%) | 5/14 (36%) | 2/6 (33%) | 2/2 (100%) |
| large_two | 59/60 (98%) | 8/14 (57%) | 5/6 (83%) | 2/2 (100%) |

## Against small_two_1

| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| small_two_2 | 82 | 5 | 6 | -1 | 1.00 | -6 | -3 | -5 |
| small_board_1 | 82 | 4 | 10 | -6 | 0.18 | -8 | -5 | -5 |
| small_board_2 | 82 | 4 | 8 | -4 | 0.39 | -7 | -4 | -6 |
| large_two | 82 | 8 | 1 | +7 | 0.04 | +12 | +7 | +11 |

### small_two_2

Fixed: ISRCTN11079129-TABLE-6:overall, NCT03905330-LISTING-16.7.1:subject, NCT03975894-TABLE-S4:control, NCT03975894-TABLE-S4:control-mean, NCT03975894-TABLE-S4:outcome

Broken: ISRCTN11079129-TABLE-6:fu3-n, ISRCTN11079129-TABLE-6:intervention, NCT03905330-TABLE-14.2.2.2.1:primary-maralixibat, NCT03905330-TABLE-14.2.2.2.1:statistic, NCT03975894-TABLE-S4:comparison, NCT03975894-TABLE-S4:intervention

### small_board_1

Fixed: ISRCTN11079129-TABLE-6:fu1-n, NCT03975894-TABLE-S4:control, NCT03975894-TABLE-S4:control-mean, NCT03975894-TABLE-S4:outcome

Broken: ISRCTN11079129-TABLE-6:fu0, ISRCTN11079129-TABLE-6:fu2-n, ISRCTN11079129-TABLE-6:intervention, NCT03905330-LISTING-16.7.1:age-sex, NCT03905330-LISTING-16.7.1:treatment, NCT03905330-TABLE-14.2.2.2.1:pfic-maralixibat, NCT03905330-TABLE-14.2.2.2.1:pfic-placebo, NCT03905330-TABLE-14.2.2.2.1:primary-cohort, NCT03975894-TABLE-S4:comparison, NCT03975894-TABLE-S4:intervention

### small_board_2

Fixed: NCT03905330-LISTING-16.7.1:clinic-visit, NCT03905330-TABLE-14.2.2.2.1:source-listings, NCT03975894-TABLE-S4:control, NCT03975894-TABLE-S4:control-mean

Broken: ISRCTN11079129-TABLE-6:fu0, ISRCTN11079129-TABLE-6:fu2-n, NCT03905330-LISTING-16.7.1:age-sex, NCT03905330-LISTING-16.7.1:analysis-dataset, NCT03905330-LISTING-16.7.1:treatment, NCT03975894-TABLE-S4:comparison, NCT03975894-TABLE-S4:intervention, NCT03975894-TABLE-S4:title

### large_two

Fixed: ISRCTN11079129-TABLE-6:fu0-n, ISRCTN11079129-TABLE-6:phq-repetition, NCT03905330-LISTING-16.7.1:clinic-visit, NCT03905330-LISTING-16.7.1:flag-rule, NCT03905330-LISTING-16.7.1:subject, NCT03975894-TABLE-S4:control, NCT03975894-TABLE-S4:control-mean, NCT03975894-TABLE-S4:outcome

Broken: NCT03975894-TABLE-S4:comparison
