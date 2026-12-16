# Known defects of the frozen files

[Known limitations](limitations.md) · [Evaluation report](evaluation-report.md)

Written December 16, 2026, from an outside review of December 16, 2026.

The 22 files the evaluated systems run on were frozen on December 1, 2026 (`benchmark/exposure.py`). The review found defects in them. They are left as they are, so the published numbers stay tied to the code that produced them. Each entry says what happens, where, whether it could have touched the full-context runs that were evaluated, and what a successor should do. `tests/test_known_limits.py` pins each one on fictional data, in the order used here. A successor that fixes a defect will see its test fail and should update this page with the fix.

Four small modules were added beside the frozen files. None is imported by an evaluated system and none changes a status, a link, or a score.

- `traceability/quote_checks.py`: stricter checks of one verified quotation (`link_flags`).
- `traceability/trace_checks.py`: cases to count in an agent entry's step trace (`turn_flags`, `candidates_shown`).
- `traceability/preflight.py`: the component checks a new system runs first (`check_components`). `traceability/rerank.py` calls it.
- `traceability/rerank.py` now records what the reranker did for each component (`--rerank-log`).

No saved run has been scanned with these checks yet. Where an entry says "not measured", a count over the saved runs, reported as its own measure, is the next step.

## Quotations

**A quotation can start inside a number (P1-14).** `quotes.find_whole` accepts "5 mg daily" from "-5 mg daily", ".5 mg daily", "<5 mg daily" and "≥5 mg daily", and "0.05" from "p<0.05". It treats a sign, a leading decimal point, and a comparison as outside the number. It does refuse "0.5", "10.5" and "1-5". Every system and scorer uses this rule, so it could have verified such a quotation in a full-context run. Not measured. `quote_checks.strict_find` refuses these cases. A successor should count `cut_from_a_number` over saved runs, then move the stricter rule into the quotation check.

**Punctuation alone can count as a quotation (P1-15).** `quotes.too_short` passes any five characters, so "-----" is long enough. It must still occur on the cited page, and a slot label such as "n (%)" rightly passes. It could have occurred in a full-context run and there is no sign that it did. `quote_checks.symbols_only` names it. A successor should require one letter or digit.

**A quotation found in two windows is placed in the first (P1-16).** `Sap.check` in `sap_text.py` returns the first passage window on the page that holds the quotation. "Full Analysis Set" under two headings of one page is reported under the first heading, whichever the model meant. A quotation in the 30-word overlap of two windows is treated the same way. Passage-level matching depends on the window, so this could have moved passage-level evidence figures of full-context runs in either direction. Statuses are not affected. Not measured. `quote_checks.windows_with` lists every window. A successor should count links with more than one window and report recall with any holding window allowed, as a separate measure.

**A span cut for a crossing quotation is slightly larger than a window (P1-17).** When a quotation crosses windows, `Sap.check` cuts a span from the page. The docstring says it is the size of a window. It is 91 or 92 words for a short quotation, against 90 for a window, and the quotation plus one or two words when the quotation is longer than 90 words. This applied to full-context runs and the difference is too small to matter. A successor need only correct the docstring.

## The status rule and the assessor command

**The assessor command is asked for fields its reply is refused for (P1-18).** `assessment.INSTRUCTIONS` tells the command to return the two findings. `assess_components` then requires a status and refuses a reply that follows the instruction. `claude_assessor` works because it derives the status with `rubric.split_checks` before it answers. The assessor-only ablation never ran, so no reported figure depends on this path. A successor should make the instruction and the check agree, and until then a command must call `split_checks` itself.

**The assessor command is not sent the output type (P1-19).** The shared rule text opens with "The record gives the output_type of the shell". The request built in `assessment.py` holds the component's kind, label and context and no output type. The agent and both baselines do send it. No evaluated run used this path. A successor that runs the ablation should add the field through a new entry point and report it as a separately named system.

**The rule text names conventions that no system is sent (P1-20).** `rubric.RUBRIC` says a listing column that only identifies a record, and figure styling, rest on a display convention. Both conventions are marked proposed and are withheld, so an authentic shell is sent an empty list. The closing paragraph of the rule text does add "when a supplied convention's scope includes them", and a proposed ID is refused if recorded. Still, the text does not say which status such a component takes when no convention is supplied. This text was in every evaluated request. Its effect on answers is not measured. A successor should reword it in an experiment on development data once the team decides on the two conventions.

**The applies-to finding has no value for an unsettled item (P1-21).** Only the claim finding can be undetermined. A model in doubt about the item records an undetermined claim or a conflict, and both give needs review. The status table itself matches the written rule in all 20 cells. This is a design limit, present in every evaluated run, with no observed harm. A richer finding is a future experiment and no change is proposed here.

## Extraction, segmentation and retrieval

**A numbered content line at a page edge can be removed as a running header (P1-22).** `retrieval.repeated_lines` masks digits before it counts repetition. "Dose 1 mg" and "Dose 2 mg" within eight lines of the top of four pages in ten are taken for one header and dropped from passages. A SAP of 6 to 11 pages needs only 3 to 5 such pages. The page text that full-context systems read keeps the line, so their answers were not affected. Passages, keyword retrieval, and the window a quotation is placed in can be. Not measured on the real SAPs. A successor should list every removed line of the development SAPs and review the ones that hold a digit.

**A number alone on its line is dropped from passages (P1-23).** `retrieval.PAGE_FURNITURE` matches a line of digits anywhere on a page. "Dose", "10", "mg daily" on three lines becomes the passage "Dose mg daily". Lines such as "12.5", "10%" and "10 20 30" are kept. The page text keeps the number, so full-context answers were not affected. Passages and retrieval lose it. Not measured. A successor should drop such a line only at a page edge.

**A sentence that starts with a number and a capital is read as a heading (P1-24).** "10 Patients discontinued before Week 12." matches `retrieval.NUMBERED_HEADING`. It becomes the section of the next passage and leaves the body text. It stays searchable through the section and readable with read_section. From retrieved passages it cannot be quoted. From the page text it can, so full-context runs were not affected. A successor should list detected headings that are long or end in a full stop.

**A passage quotation can run across a removed line (P1-25).** Because of the two entries above, the retrieved-passage check in `claude_assessor.problems` accepts "Dose mg daily", words the page never has in a row. The page check that full-context systems use refuses it, so the evaluated runs were not affected. The retrieved-context ablation could be. `quote_checks.link_flags` reports `not_continuous_on_page`. A successor should count it over any retrieved-context run before citing that run's quotation figures.

**A short text page is replaced by recognized text (P1-26).** With `--ocr`, `retrieval._extract` sends a page to OCR when its text layer has fewer than 20 words of its own. A genuine short page is replaced without comparing the two texts. Its passages get OCR IDs, blank lines stop splitting paragraphs, and the section resets. The page text is what full-context systems read, so this could have touched them wherever a run used `--ocr`. In one trial on a fictional page the recognized text was identical. Not measured on the real SAPs. A successor should keep the text layer when it has five or more words and report pages where the two differ.

**Only keyword retrieval compares the shell version (P1-27).** `retrieval.retrieve_components` refuses a component whose shell version differs from the manifest. `hybrid.retrieve_hybrid`, `agent.run_agent` and `llm_baseline.run_baseline` do not test it. The committed component files are generated with the manifest's version and the calibration check tests it, so no evaluated run was affected. Only a stale hand-kept file would pass. New systems should call `preflight.check_components`.

**Zero vectors are accepted by hybrid retrieval (P1-28).** `hybrid.HybridIndex` refuses missing and infinite values and accepts vectors that are all zero. Every passage then ties and the dense ranking is the passage ID order. This needs a broken embedder, and no evaluated run used hybrid retrieval with one. A successor should refuse a zero norm, in `hybrid.py` and in the embedding path of `benchmark/retrieval_experiments.py`.

**The 900-word view stops at the first chunk that does not fit (P1-29).** This one is in `benchmark/retrieval_experiments.py`, which is not frozen. The crossing chunk is cut to fit only when at least 20 words of room remain. Otherwise it is left out and no later chunk is tried, so a view holds 881 to 900 words. `docs/retrieval-experiments.md` says only that the last chunk is cut to fit. The scoring is left as it is so the experiment's numbers stand. The wording of that document and of the module docstring should be corrected.

## The agent's loop

All of these are in `agent.py`. The evaluated agent runs used full context. Four of the five entries below need retrieved context.

**Not found is accepted on the second try with no lookup (P1-32, P1-33).** From retrieved passages, a not-found answer with no lookup is sent back once with a request to search. The same answer sent again is accepted, and the trace shows zero lookups. With `--max-lookups 0` it is accepted the first time, which is deliberate and already tested in `tests/test_agent.py`. Full-context runs accept an absence without a lookup by design, so they were not affected. `trace_checks.turn_flags` reports `absence_without_a_lookup`. A successor running retrieved context should count it and send those entries to review.

**An answer sent with a lookup is accepted before the model sees the result (P1-34).** When one model turn holds a lookup and a submission, the lookup runs, its passages join the pool, and the answer is accepted in that turn. The trace then shows a search the model never read. The answer can even cite a passage only that lookup returned. In full context an absence needs no lookup and quotations are checked against pages, so no status could change there. `turn_flags` reports `answer_in_the_turn_of_a_lookup`. A successor should refuse a submission sent with a lookup.

**Two submissions in one turn pass the submission limit (P1-35).** The limit counts rejected submissions and is tested between turns. With a limit of one, a turn that holds a rejected answer and then a valid one ends with the valid one accepted. So "at most 2 submissions" means at most 2 rejected submissions, counted between turns. This could happen in full context too. It needs a model to send two submissions at once, against its instruction. Step traces are not committed, so the evaluated runs cannot be checked. `turn_flags` reports `several_answers_in_one_turn`. A successor should count every submission as it arrives.

**The rationale gives the candidate limit as the number shown (P1-36).** For a not-found answer from retrieved passages the rationale says "first keyword retrieval for the component (8 passages)". The number is the limit asked for. A SAP that returned no candidate still gets "(8 passages)". Full-context rationales name the page range instead, so they were not affected. The real count is `trace_checks.candidates_shown`. A successor should print the number returned.

**read_section returns twelve passages and does not say more exist (P1-38).** `SapIndex.section` cuts a long section at its first 12 passages. The tool result holds no total and no flag, and the tool description does not mention the limit. `search` stops at 6 in the same way. read_section is not offered in full context, so the evaluated runs were not affected. A successor should return the total with the passages, or add paging.

## The baselines and run summaries

**A conflict check with no usable answer leaves no sign in the assessment (P1-37).** When the second call returns something unreadable, the first status stands. The record says so only in `conflict_check.usable_answer`, in the run summary's `without_a_usable_answer`, and on the demo page. The assessment has no open question about it. The same holds for the agent. Every committed summary of December 1 and December 2 shows zero such checks, so no evaluated result was affected. The comparison report should print the count for each system.

**A baseline run summary's "citations" is not the number of links (P1-39, P1-40).** `llm_baseline.summarize` counts every quotation of the first call, repeats included. The run file keeps one link for each distinct page and quotation, and adds the quotations of the conflict check. Two-pass development summaries give 184, 183 and 183 where the scored report gives 188, 186 and 186. The two-pass summaries of the December 2 evaluation sum to 239 where its report gives 240. One-pass counts agree everywhere. Published citation counts and accuracy come from the scored report, so they are right. A reader should take citation counts from the scored report only.

**A refused baseline answer is not counted as handed to a reviewer (P1-41).** When the record rules refuse a baseline answer, the status becomes needs review and `baseline.rule_failures` says why. There is no `handed_off` field, and `benchmark/compare_runs.py` reads that field from the agent's record only. Its "Handed to reviewer" column is therefore always 0 for both baselines. The summaries of the December 1 development runs and of the December 2 evaluation show zero refused baseline answers, so no row of the current reports is wrong. Ten summaries of earlier development runs (one of November 15, four of November 29 and five of November 30) show one refused baseline answer each, and a comparison table made from those runs gives 0 for them. `compare_runs.py` is not frozen and should report refused answers in a column of their own.

**A baseline keeps its status when a quotation fails verification (P1-42).** A one-pass or two-pass answer of supported stays supported when its quotation is not on the cited page. This is by design and tested in `tests/test_llm_baseline.py`. The failure is visible: the citation is recorded as not found, and the reports print unverified links and citation accuracy beside status accuracy. In the committed runs one development one-pass run has 181 of 182 quotations verified and every other baseline run has all of them. Status accuracy alone should not be read as evidence quality. A separately named measure, status correct and evidence complete, would show both at once.

## Fixed in files that are not frozen

**The reranker was asked for more passages than it had, and the count was not recorded (P1-30).** `rerank.py` asked for "the 12 most useful passages" from a pool of 3, and for `--top-k` passages when that exceeded `--rerank-names` while recording the smaller number. It now asks for the larger of the two and never more than the pool holds. Each record holds `asked`, the summary holds `asked_most`, and the run settings name the number asked for. With the default settings and a pool of 12 or more nothing changes. This system was not among those evaluated.

**The reranker's effect on one component could not be read from the output (P1-31).** Each record now holds the pool in BM25 order, the passages named, the order given to the agent, and the outcome: named, not_answered, failed, or no_call. `--rerank-log PATH` writes one JSON line for each component. Run entries are unchanged, so every scorer reads them as before.
