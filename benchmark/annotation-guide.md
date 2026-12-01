# TFL to SAP Annotation Guide

[Benchmark files](README.md) · [Record schema](../schemas/traceability.schema.json)

## Inventory the shell

1. Confirm the shell and SAP versions against the source manifest. Identify their page numbering before recording citations. Where the manifest selects a slice of a larger shell, inventory the specified outcome rows and associated headers and notes.
2. Capture the smallest selectable unit carrying a reporting specification, such as a title, population label, row or column label, axis, legend entry, uncertainty label, selection note, or footnote. Give it a stable ID and a locator pointing to the exact instance. Preserve the displayed wording and put inferred meaning in the analysis context or rationale.
3. Carry the enclosing endpoint, visit, population, treatment group, and nearby labels into the component. Use `null` for an unavailable scalar context field and an empty array for unavailable group or label lists. Keep data cells and decorative marks out of the inventory. Explicitly identify illustrative figure ticks and artwork so the team can decide which reporting specifications they actually express.

## Assess SAP support

Search the paired SAP for definitions, general rules, endpoint methods, and relevant exceptions. Use the evidence section and the page printed within the SAP. Record the smallest exact span that supports the claim and expand it when a qualifier is necessary. A record can store a short exact `quote` with a `text_span` that identifies the complete passage in a reproducible page extraction. Normalize line breaks and incidental whitespace. Preserve words, negation, punctuation, and units. For text spanning pages, cite each contributing page as its own passage.

Inspect scanned appendix pages and tables when the extracted text has gaps. Use `extraction: "ocr"` for anchors in image-only pages and check them visually. An anchor that survives OCR can identify the longer region even where the OCR misreads a treatment code or symbol.

| Status | When to use it | Calibration example |
| --- | --- | --- |
| `supported` | Applicable evidence covers the component in context. | The FEV1 baseline footnote matches the endpoint-specific instruction in §17.2.1.1. |
| `partially_supported` | Evidence supports a material part of the component and a specified detail remains unsupported. | The illustrative time axis has support for nominal sampling time on a linear scale. Hours and the drawn tick schedule still need confirmation. |
| `not_found_in_supplied_sap` | A documented search yielded no passage supporting the component's claim. Leave `evidence` empty. | The `Predicted FEV1 (L)` listing column requires a predicted measurement. Generic guidance about observed FEV1 does not establish that field. |
| `needs_review` | Ambiguity or contradiction prevents a reliable determination. Record the competing readings and a question for adjudication. | The spirometry listing says FAS. The SAP assigns efficacy analyses to FAS and generally directs listings to include patients outside analysis sets. |

Judge the component's own claim, meaning what its label says will be shown. Support for the surrounding context alone, such as the shell's population or endpoint, is not partial support for the component. Where the context is supported and the claim is not, the status is `not_found_in_supplied_sap`.

Use a narrowly scoped passage to establish how an analysis applies a population, then use its definition if eligibility matters. Use the same approach for general defaults and endpoint-specific exceptions. A candidate mention from the wrong population, visit, or analysis never counts as supporting evidence. Where a contradiction drives `needs_review`, cite both applicable passages and explain their roles. A missing link records the result of a search in the selected SAP version, and the record lists the searches that were run. It is not a finding against the shell.

### Decide the status from two findings

Proposed on November 29, 2026. It takes effect when a teammate approves it. The systems under evaluation are given the same rule in `traceability/rubric.py`, and the two texts must stay in step.

Record two findings for each component. The status follows from them.

1. The claim. State what the component's own label says will be shown, and judge only that. A neighbouring row, a header, and a footnote each have their own record. The claim is established when a passage prescribes it for this kind of output, specifically or through a general rule that covers it. It is partly established when a passage prescribes part of it and a detail the label itself states has no support. It is not established when no passage prescribes it. It is conflicting when a passage prescribes something incompatible, two applicable passages disagree, or the SAP can be read two ways that give different answers.
2. What the claim applies to. Name the item the label describes or belongs to, using the context and the surrounding labels. For a statistic row it is the parameter and visit being summarized. For a visit row it is the parameter. For a column or a legend entry it is the analysis shown. The item is established when the SAP provides for it in this population and analysis. A general rule does not establish the thing it is applied to. When the label itself names the item, as a population label, a parameter row, a title, or a footnote does, this finding does not apply.

| Findings | Status |
| --- | --- |
| Either finding is conflicting, or the search could not be completed | `needs_review` |
| The claim is not established | `not_found_in_supplied_sap` |
| The claim is established, and the item is established or does not apply | `supported` |
| Anything else | `partially_supported` |

### Rulings on recurring cases

These rulings were given to the project on November 29, 2026 in answer to the open questions in the evaluation report. They take effect when a teammate approves this change. References written before them are rechecked under them. For the held-out families a person who is not tuning the agent does that recheck, before the freeze.

#### Unfilled slots

A shell has no values, so an unfilled slot such as `(N=XX)`, `(N=)`, or `(units)` is the layout and not a missing detail. Trace what the slot promises. For a count in a column header, ask whether the SAP says which population count heads that column. For `(units)`, ask whether the SAP names the measure and its units. Then give the normal status. Treat a label as an incomplete specification only when the shell leaves out something needed to know what will be shown, such as a statistic row that never names the statistic.

#### Listing columns

A column does not need its own SAP sentence. It needs a passage that covers it, and one passage can be linked to several columns.

- The listing passage names the variable, or the SAP defines it for that endpoint: supported.
- The column only identifies or locates a record, such as subject ID, site, or visit date: a display convention with no SAP link.
- The column shows a derived value, a flag, or population membership that the SAP never mentions: not found in the supplied SAP.
- The SAP specifies the listing but not how that column is derived: partially supported.

The last line is for a column whose variable the SAP does provide for. A column whose variable the SAP never mentions falls under the line before it. A definition the SAP gives for another output or analysis is a relevant mention: it does not put the variable in this listing.

#### Notes about how a figure is drawn

Apply one test: would changing the note change the numbers shown or which data appear? If it would, the note is a claim the SAP should support. That covers what is plotted, what the error bars mean, which population is shown, and which visits appear. If it would not, the note is a display convention. That covers colours, line styles, symbols, and offsets for readability.

#### A general rule that leaves no room for the label

This is a conflict, so the status is `needs_review`, with both passages quoted. An absence means the SAP is silent. Here a passage exists, applies, and disagrees. Before settling on a conflict, search for an endpoint-specific exception. If one backs the label, the label is supported. Never record the conflict as a violation: the record flags it and a person decides. The working line between the two cases is this. A rule that prescribes all, every, or only something leaves no room for a label that departs from it. A list that omits an item is silent about that item.

#### A statistic the SAP says nothing about

The status is `not_found_in_supplied_sap`, with the searches recorded. `needs_review` is for competing readings and contradictions, and silence is neither. Three exceptions apply. A general SAP sentence that lists the summary statistics for continuous variables supports a statistic it lists. A display convention that covers the statistic goes in the convention field. If the search could not be completed, for example because a scanned page cannot be read, use `needs_review`, because an absence cannot be claimed.

#### Points these texts decide that the rulings leave open

The texts above settle six points the rulings did not state. An AI recheck of the development references proposed a reading of each on November 29. Richa Singh reviewed the reference answers on December 1, 2026, and her decisions are in [`development/review-2026-12-01.json`](development/review-2026-12-01.json). Where her review decided a point, the development records follow it.

1. The line between a conflict and silence: all, every, or only against a list that omits an item. Decided as the texts state. The reviewer recorded the FEV1 footnote that omits visits with fewer than five participants as needs review, because Section 17.2.1.1 summarizes FEV1 "at all time points where assessment is done" and no endpoint-specific exception sets a minimum count.
2. A count slot where the SAP names the arm and the analysis set and does not say whether the count is the randomised or the analysed number. The review changed no record on this point, so the APRIL arm columns keep their status on main, partially supported. The AI recheck had proposed supported.
3. A row that names a visit and a statistic, where the SAP prescribes the visit and is silent on the statistic. The review changed no record on this point, so the TARVA mean (sd) rows keep their status on main, needs review. The shared rule text treats a statistic row's visit as the item and not the claim, and with the ruling on silence it gives not found, which every system answers. The team confirmed on December 1, 2026 that the reviewed records are the ground truth, so needs review stands. The shared rule text was not changed to match, because the systems were frozen after some held-out records were exposed to development ([`exposure-record.json`](exposure-record.json)). Every system therefore misses these two rows.
4. A listing column whose variable the SAP defines only for another output. The texts treat that as a relevant mention, so the column is not found. They also say which of the last two listing lines governs a variable the SAP never mentions. No development record turns on this point.
5. A figure note that is part claim and part styling. The reviewer recorded the ANB020-004 plot note as not found: its claim, that the drawn axes and time points will be modified to fit the actual study data, appears nowhere in the SAP, and Section 20 supports the x-axis itself, not this note. The AI recheck had proposed supported.
6. An identifier or layout column, and figure styling, rest on a display convention. A convention must be on the approved list to be recorded, so two are proposed there. No development record uses either, and they stay proposed. A proposed convention is not in force: no system is sent it, no reviewer can record it, and no reference annotation may use it, until the team approves it and its `status` is changed to `approved`.

### Record evidence requirements

Use a reference `evidence_groups` entry for each substantiated claim or conflict the evidence needs to capture. Every group must be covered. Within a group's `alternatives`, any one inner list suffices and all passage IDs inside that list are required together. For example, `[["fas-definition", "fas-application"], ["equivalent-combined-span"]]` allows two passages used together or a single span that substantiates both claims. For partial support, group the supported portions and document the missing details in `open_questions`. During scoring, accept equivalent verified spans even if the annotators did not list them in advance.

### Terminology and display conventions

| Term | Reading for annotation |
| --- | --- |
| FAS, PD, SAF | Full, pharmacodynamic, and safety analysis sets. Confirm each trial's definition in its own SAP. |
| FEV1 | Forced expiratory volume in one second. Preserve distinctions among actual, predicted, and percent predicted. |
| `n`, `N` | Often an observation or available-case count and a population total, respectively. Resolve each using its local row, column, and footnotes. |
| SD, SE, CI, LS mean | Standard deviation, standard error, confidence interval, and least-squares mean. Check the statistic and whether it describes observations or a fitted estimate. |
| CFB, EOS, ET | Change from baseline, end of study, and early termination. Check the endpoint-specific baseline and visit definitions. |

The [display convention list](display-conventions.json) establishes an em dash for inapplicable cells in the constructed challenge fixture. Two further conventions are proposed for every shell and are not in force until approved, following the rulings above: columns that only identify or locate a listing record, and figure styling that changes neither the numbers nor which data appear. Each convention records the shells it applies to in `applies_to`. A convention applies only within its recorded scope. Record applicable IDs in `convention_ids`. A convention-only component uses `not_found_in_supplied_sap` and has no SAP evidence. Where the SAP specifies a display detail, assess it using the SAP passage.

## Tag challenge cases

Tag each reference record at annotation time with the challenge cases it exercises, in the optional `challenge_cases` list. Use only these values, taken from the proposal. A record can carry several or none.

| Tag | Use it when | Who sets it |
| --- | --- | --- |
| `paraphrased_label` | The shell label and the supporting SAP text use different wording for the same thing, such as an abbreviation against the full term. | Annotator |
| `similar_analysis_different_population` | The SAP describes the same or a similar analysis for another population, endpoint, or visit, so a passage could be mistaken for support. | Annotator |
| `general_convention_with_exception` | A general rule would apply to the component and an endpoint-specific rule overrides or qualifies it. | Annotator |
| `unsupported_footnote` | A footnote has no supporting passage in the supplied SAP and rests on no display convention. | Derived from the record |
| `incomplete_specification` | The status is `partially_supported`. | Derived from the record |
| `evidence_across_multiple_sections` | The evidence comes from more than one SAP section. | Derived from the record |
| `alternative_valid_passages` | An evidence group lists more than one acceptable alternative. | Derived from the record |
| `convention_only_component` | The component rests only on an approved display convention. | Derived from the record |

`python3 benchmark/challenge_tags.py --partition development --write` fills the five derived tags and keeps the three an annotator set. Without the annotator's tags, results for those three cases cannot be reported. The scorer reports every measure by tag.

Constructed shells may be added for a challenge case with no records or very few. Count coverage first with `benchmark/coverage_report.py`. Write each one to a real SAP in a development family, label it `constructed`, and write it before looking at any agent output, so it is not shaped by where the agent fails. Add one to a held-out family only when a case has no records at all there. It must be written by someone who is not tuning the agent, before any held-out run.

## Review protocol

For calibration, use a second annotator who independently labels the same components before seeing the drafts. Compare component boundaries, citation spans, status, and which evidence is required. Resolve disagreements against the selected SAP and document the resolution in `review_note`. For other records, document the source audit or independent review performed. A second teammate who did not write the annotations signs off each family. A third person, or the group, settles disagreements. Record the names and dates in the source manifest with `python3 benchmark/sign_off.py`. The proposal asks for reviewed reference links, so a single unreviewed pass does not meet it. The held-out evaluation refuses to run until every held-out family is signed off. Track benchmark coverage of paraphrases, similar populations, endpoint-specific exceptions, multi-section support, convention-only components, unsupported footnotes, and incomplete specifications.
