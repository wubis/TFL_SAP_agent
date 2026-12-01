# Known Limitations

[Project overview](project-overview.md) · [Evaluation report](evaluation-report.md)

Last updated December 1, 2026.

## Not yet measured

- The current development numbers come from instructions, a rubric, and a conflict check that were all shaped by reading mistakes on those same 82 components. They are tuning numbers. Against the references as reviewed on December 1, 2026: agent 77, 76, 76 of 82 statuses correct, two-pass LLM 76, 77, 76, general-purpose LLM 73, 73, 72. In earlier rounds, rewording the shared rule text alone moved the totals by up to three components.
- The agent is not shown to beat a two-pass LLM. A general-purpose LLM that makes the agent's second call, with no tools, no lookups, and no second attempt, scores within one component of the agent in every pairing of runs, at about 70% of the cost. Without the second call the agent scored 73 in its one run, the one-pass LLM's level. On these three trials, whose SAPs fit in the model's context, the agent's loop adds no measurable status accuracy. Whether it finds more reference passages depends on the rule text: with the rule text as on main it found 108 or 109 of 121 against 101 to 106 for the two-pass LLM, and with the rulings in the rule text 106 or 107 against 104 to 111.
- No confidence interval is reported. Repeated runs of one component are not independent and components of one trial share a SAP. The reports give ranges over three runs, paired differences, and a sign test that treats components as independent, which they are not. With three development trials a bootstrap over trials has too few units.
- The reference answers are AI-written. Richa Singh reviewed them on December 1, 2026, changed two development records and eighteen held-out records, and signed off the three development families. The held-out changes are not applied yet and no held-out family is signed off. One person's review is the check the team requires. It is not a second independent annotation.
- The development records disagree with the shared rule text on the two TARVA mean (sd) rows. The records say needs review, and the team confirmed on December 1 that the reviewed records are the ground truth. The rule text gives not found, which every system answers, so each system loses two components there in every run. The rule text was not changed to match, because the systems were frozen after held-out records were exposed.
- The AI recheck of November 29 is superseded for the development references. Of its seven proposed changes the review adopted one, decided one differently, and left five as they were on main.
- The two-finding rule, the rulings on recurring cases, and two display conventions are in the amended annotation guide, the terminology guide, and the convention list. The review of December 1 decided reference statuses. It records no decision on the wording of those texts or on the two conventions. The conventions stay marked as proposed and are not in force: no system is sent them, no reviewer can record them, and no reference may use them.
- The held-out references have not been opened by anyone tuning the agent. The review of December 1 changed eighteen held-out records. A person who is not tuning the agent has to apply those changes with `benchmark/apply_review.py`, validate each family, and record the sign-off before the freeze.
- The reviewer's changes file names the new status and the reason for eighteen held-out records, and it was read on December 1 in the session that develops the agent. `benchmark/exposure-record.json` names those eighteen components and freezes the files every system runs. A test fails when one of them changes until the change and its reason are entered in the record. One change was made after the exposure, at a reviewer's request: proposed conventions were taken out of force. The held-out report scores the eighteen components apart from the 64 that were not exposed. The freeze is a tripwire for honest mistakes. It cannot stop someone who edits the record along with the code.
- The annotation guide lists six points the rulings left open and how the review settled each. Its decisions settled the line between a conflict and silence and the figure note that is part claim and part styling. It left the count slot and the row that names a visit and a statistic as they were on main. No development record turns on the listing variable defined for another output or on the two proposed conventions.
- Development has one unsupported-footnote record, the ANB020-004 plot note, and one footnote that conflicts with a SAP rule.
- Against the reviewed references the agent is wrong in at least two of three runs on six components, listed in section 5.10 of the evaluation report: the two TARVA rows, the APRIL control arm, the (units) axis, Patient No./Treatment, and the plot note.
- The gain from the second call is on ANB020-004. On TARVA every system has 5 of 7 in almost every run, and on APRIL the systems are within one component of each other. The conflict check that produces the gain was written after reading ANB020-004's missed cases, and four of the components it moves are that trial's treatment labels, so its value on other SAPs is unproven until the held-out run.
- A probe of the conflict check on a fictional SAP (seven true conflicts, eleven traps) was answered correctly on all 54 calls by the check as pushed and by the check as it stood before the review. So the probe does not show that the stricter checks improve accuracy. The cases were written by the authors of the check.
- One sentence of the conflict instruction (read the SAP's value as written) was added after the first runs of the stricter check showed it dismissing one development trial's appendix labels as placeholders.
- The two agent ablations (retrieved passages only, no conflict check) ran once each, before the review of the pull request, and were not rerun. The assessor-only ablation has not run.
- Running headers and footers are found per document by repetition: a line that recurs within eight lines of the top or bottom of at least four pages in ten, with numbers masked, is removed from passages. A document of fewer than four pages gets no such removal, a header that changes from page to page, such as a chapter title, stays in the text, and a header or footer taller than eight lines is only partly removed. A page is sent to OCR when its text layer has fewer than twenty words of its own, so a text page that short is recognized too. A test fails if a trial identifier from the manifest appears in the code every system runs.
- A run records the version of extraction and segmentation that cut its passages, and the development scorers refuse to rebuild passages with another version. Runs made before November 29 record no version and must be scored with the code that made them.
- Two-column pages are now extracted in column order by detecting the gutter in the page layout. The detector was checked on the TARVA SAP and against false positives on ANB020-004 and APRIL. It has not seen TAPS-2 in the held-out set, which has the same layout. Two cases are known to go wrong on synthetic pages: a two-column table whose cells are sentence-length in both columns is read column by column, so a row is no longer one stretch of text, and a full-width line with a gap exactly at the gutter is split in two.
- `TRACEABILITY_SAP_CACHE` reuses extracted page text. A cache file is trusted as written. Each run records whether the cache was on, the key covers the installed Ghostscript and Tesseract versions, and the held-out evaluation refuses a run made with it or an evaluation started with it set.
- No person has reviewed a full shell in the reviewer interface, so there is no reviewer time or correction data. The correct, restart, export, and score workflow has been run in a real browser by script on ANB020-004.
- No unmatched link has been adjudicated.
- Nothing has been run on the held-out families.

## Data

- The benchmark has six families, at the low end of the 6 to 8 the proposal asks for.
- In the development partition, figures and listings appear only in ANB020-004. TARVA and APRIL each contribute a slice of one table. Results by shell type on development data rest on one family for two of the three types.
- One shell is constructed. The others are authentic. The constructed shell holds the only display-convention case.
- Reference annotations were produced and audited by AI annotators. One family had a blind second AI annotation. Richa Singh reviewed the reference answers and signed off the three development families on December 1, 2026. The held-out families have no sign-off yet.
- Three challenge cases need an annotator's tag. The review of December 1 gave one of them, a similar analysis for a different population, to one development record. No development record is tagged as a paraphrased label or as a general convention with an endpoint-specific exception, so results for those two cases cannot be reported. The held-out tags in the reviewer's file are not applied yet.
- Unsupported footnotes, convention-only components, and alternative valid passages have one development record or none. No constructed shell has been written for them yet.
- The acceptable mix of authentic and constructed shells has not been confirmed with the TA.
- The MARCH-PFIC SAP and shell pairing is inferred from shared identifiers, as the source notes say.
- Redistribution status is unverified for most sources. The repository stores links and checksums, not the documents.

## Parsing

- Each shell reader is written for one registered layout and the slice the manifest selects. A new layout needs a new reader. There is no general shell parser.
- The figure reader depends on OCR of a scanned page and corrects two known recognition errors by rule.
- On ANB020-004 the reader reproduces every component ID, kind, and label. Its nearby-label context is the same shell-wide list for every component, where the annotated inventory uses labels local to each component. Retrieval from parsed components found 64 of 95 anchors at ten candidates with OCR, against 66 from the annotated components.
- SAP sections are detected from heading lines by pattern. Passages on scanned pages carry no section.

## Retrieval and scoring

- The three figures that follow were measured on November 15, under the references and retrieval rules of that date. Under the current ones BM25 at ten candidates finds 86 of 127 anchors and covers every evidence group for 37 of 67 components.
- BM25 at ten candidates covered every evidence group for 39 of 66 development components that have citations. Evidence the first retrieval misses can reach the agent only through its own lookups.
- Hybrid retrieval did not help on development data. With a small general embedding model it covered 35 of 66 components at ten candidates, and with MedCPT 29. Two models were tried, with untuned fusion settings, on three families.
- Adding OCR passages raised anchors found from 83 to 84 of 120 and lowered complete components from 39 to 36, because scanned passages displaced text-layer passages at the cutoff.
- A proposed link is matched to a reference anchor at passage level: same page, and the cited 90-word window contains the anchor. A quotation from another sentence in that window counts as matched. The reports now also give the quotation level, where the quotation itself has to overlap the anchor. About 20 reference passages per run are found at the passage level and not at the quotation level. A valid equivalent span elsewhere counts as unmatched at both levels until a person checks it.
- More than half of each system's verified quotations overlap no reference anchor (about 90 to 115 per run). They may be valid alternatives or irrelevant. Nobody has adjudicated them, so no measure here says whether cited evidence carries the claim.
- The held-out gates and the code fingerprint guard against mistakes such as a changed setting, a missing system, or a late edit. They cannot stop someone who edits the checking code itself. The tagged commit and the evaluation record are the audit trail.
- Checking quotations against the SAP PDF re-extracts the text. A different Ghostscript or Tesseract version from the one a run used can extract slightly different text and turn a true quotation into an unverified one. Use the same tool versions for the runs and the evaluation.
- Without a PDF, the scorer checks quotations against the passage text in the run file and in a reviewer's saved passages, and takes that text as given.
- Quotation checks are exact string matches after whitespace normalization. They confirm the words exist in the cited passage. They do not confirm the passage applies to the component.
- Page numbers are SAP-internal. The manifest records how they map to PDF pages for each family.

## Agent behavior

- With `--context auto` the agent sends the whole SAP text with every call when it is at most 600,000 characters, and falls back to retrieved passages for a longer SAP. All three development SAPs fit. The fallback path scored 73 of 82 in its one run on the code as pushed.
- The conflict check runs only in whole-SAP context and only on answers that found support. A difference counts only when the differing value is in the component's own label, the SAP quotation is located on its page and carries the prescribed value, the model records that the rule is stated for this component, and the words that say what the rule applies to are located in the SAP. A conflict that depends on context outside the label is missed. Code checks that those parts exist and are quoted. It cannot check that the rule truly governs the component, which stays a judgment of the model that the reviewer can see and overrule. When the check returns no usable answer the status stays as it was. The run summary counts those cases and the demo page shows them as not checked.
- A quotation counts only when it is whole words and whole numbers of the cited page, and at least two words or one word of five characters. `traceability/quotes.py` holds the rule, and the agent, the baseline, the reviewer's corrections, the scorers, and the demo page all use it. Re-scoring the saved development runs under it gave the same numbers. A footnote mark that extraction glued to a word counts as part of the word, so a true quotation that stops before the mark is refused. No instruction tells the model the rule in advance. The agent learns it from the rejection message and retries. The baseline has no retry.
- A difference the model reported that fails a check leaves the status as it was. The run summary counts these and the demo page shows the reason. In the nine final development runs and the 54 probe calls no reported difference failed a check, so the checks have not yet been seen to catch a real error.
- The spending limit is soft. It is checked before every model call, and a call in flight is not interrupted, so spend can pass the limit by the cost of one call per worker. A component whose next call the limit refuses is not recorded, though its earlier calls were paid for. When a component fails with an error, no new component starts, the components before it are written, and those in flight after it are paid for and dropped.
- The agent's lookups are keyword search, read a section by heading text, and read a page. Sending images of scanned pages is available behind `--scanned-page-images`. It made no measurable difference on development data and is off by default.
- All three systems may answer not found in the supplied SAP after a documented search. The assessor sees only its retrieved candidates, so its not-found answers rest on a narrower search than the agent's or the baseline's. Each record lists the searches behind the answer.
- The spending limit uses recorded list prices and counts cache writes at twice the input rate. It is an estimate that errs high. The provider's invoice is the bill.
- When the agent reaches its lookup or submission limit it returns needs review with no evidence. That is safe for the reviewer and lowers measured accuracy.
- Prompts treat shell and SAP text as data. No test has probed adversarial text inside a SAP.

## Reviewer interface

- It is a single-user local page with no accounts. Each reviewer needs a review file of their own: with `--reviewer`, the interface refuses a file that holds another reviewer's decisions. Two people who open the same file under one name would still interleave records.
- Reviewer time is the time between opening a component and saving, as measured by the browser. Time away from the page is included.
- The matrix exports as CSV and JSON. There is no PDF or Word export.
- The shell page image is shown only for shells that sit on a single page of the supplied PDF. TARVA's shell is a Word supplement and has no image.
- Without proposals, a reviewer can cite only passages found through the search box, which is keyword search over the same passages the agent uses.
- The page's export leaves out proposals a reviewer was not shown. The command-line export includes them, so run it only after the review session.

## Demo page

- `traceability.demo_app` serves the development families whose SAP PDFs it is given, and a fictional trial that ships with the repository. It never serves a held-out family. It shows saved runs and can run the agent live on one component at a time.
- Its soft spending limit is checked before every model call and one run happens at a time, so the session can pass the limit by one call. Each call is counted as it returns, including when a run fails or the browser leaves. The first live run on a trial writes the SAP to the cache and cost $0.89 on ANB020-004. Later runs within the cache lifetime cost about a tenth of that.
- The server answers only requests whose Host and Origin are its own loopback address, and a live run needs a session token read from its own page. It has no accounts and no encryption, so do not expose the port beyond the machine.
- The Results view names the reference status of the components the agent gets wrong. With `--reviewer NAME` it is off and cannot be turned on, and decisions go to that reviewer's own folder. Without `--reviewer` each saved decision records whether the Results view was on. Nothing stops a reviewer from opening the results files in the repository itself.
- The fictional trial DEMO-001 was written by the project to show the page. Its SAP is four short pages with unusually clear rules, so the systems' answers on it say nothing about performance on real SAPs.
- A live result replaces the proposal shown for that component and starts as pending. A decision made on the replaced proposal stays in the review file under its own mapping ID and no longer shows.
- Quote highlights on a page image come from character positions in the PDF text layer, or from Tesseract word boxes on scanned pages. A quotation that spans a page break is highlighted only on its first page.
- It is a single-user local page, like the reviewer interface, and shares its review store format.
- `traceability.demo_export` writes a read-only copy for a static host. It has no live runs and no review. Its search ranks passages in the browser with a simpler keyword score than the server's BM25, so the order of results can differ from the local demo. A public copy holds the fictional trial, and a development trial only when the manifest records open terms for its SAP and every shell and each document is on the approval list, which is empty today. A restricted copy holds every development trial behind a password that a middleware file enforces on Vercel. That middleware is tested as a function and has not been tested on Vercel, and other hosts ignore it.
- Quotation highlights on page images now decode every character reference in the PDF text layer. Before this fix, 14 of 94 distinct cited quotations in the saved development runs, those containing characters such as ± or curly quotes, were shown without a highlight.

## Environment

- Citation offsets in the benchmark were produced with Ghostscript 10.05.1 and Tesseract 5.5.1. The development runs reported here used Ghostscript 10.02.1 and Tesseract 5.3.4 and reproduced the documented retrieval scores for ANB020-004.
