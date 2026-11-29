# Known Limitations

[Project overview](project-overview.md) · [Evaluation report](evaluation-report.md)

Last updated November 29, 2026.

## Not yet measured

- The current development numbers (agent 75 to 77 of 82 statuses correct in three runs, general-purpose LLM 72 to 74) come from instructions, a rubric, and a conflict check that were all shaped by reading mistakes on those same 82 components. They are tuning numbers. The 95% intervals of the two systems overlap, and run by run the lead is one, five, and three components. Rewording the shared rule text alone moved the totals by up to three components.
- The reference answers are AI-written. No team member has signed off any family, so a "correct" status means agreement with an unsigned reference. The recheck of November 29 was done by AI annotators and an AI adjudicator. They saw no system output, but the same work that tuned the agent also wrote the guide text they followed.
- The two-finding rule, the rulings on recurring cases, and two new display conventions are proposed in the annotation guide, the terminology guide, and the convention list. They take effect when a teammate approves them. The seven reference changes made in the recheck await the same approval. Until then the development references follow a guide that is not yet the team's.
- The held-out references were written under the earlier guide and have not been opened. Before the freeze, someone who is not tuning the agent has to recheck them under the amended guide. Otherwise held-out scores will partly measure the difference between the two guides.
- The guide and the recheck decide six points the rulings left open, listed in the annotation guide and in section 7 of the evaluation report: the line between a conflict and silence, a count slot where the SAP does not say which count is meant, a row that names a visit and a statistic, a listing variable the SAP defines only for another output, a figure note that is part claim and part styling, and the two proposed display conventions. Each needs the team's confirmation. Where the rule text follows a ruling word for word and the rechecked reference took another reading, the systems lose credit.
- After the recheck, development has no record for the unsupported-footnote challenge case. The one such footnote became a needs-review record.
- Against the rechecked references the agent still misses six components in most runs, listed in section 7 of the evaluation report. On every one of them the annotators disagreed, the adjudicator recorded doubt, or the case turns on a point the rulings left open.
- The agent's lead over the general-purpose LLM is on ANB020-004 (62, 61, 62 against 59, 58, 59 of 64). On TARVA the two are level, and on APRIL the agent ranges from 8 to 11 of 11. The conflict check that produces the lead was written after reading ANB020-004's missed cases, so its value on other SAPs is unproven until the held-out run.
- The two ablations (retrieved passages only, no conflict check) ran once each. The assessor-only ablation has not run.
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
- Reference annotations were produced and audited by AI annotators. One family had a blind second AI annotation. No family has the teammate sign-off the team requires, so the links do not yet meet the proposal's wording of reviewed reference links.
- Three challenge cases need an annotator's tag and have none yet: paraphrased labels, similar analyses for different populations, and general conventions with endpoint-specific exceptions. Results for those cases cannot be reported until records are tagged. Held-out records carry no tags at all.
- Unsupported footnotes and convention-only components have one development record or none, and alternative valid passages have two. No constructed shell has been written for them yet.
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
- A proposed link is matched to a reference anchor at passage level: same page, and the cited 90-word window contains the anchor. A correct quotation from another sentence in that window counts as matched. A valid equivalent span on another page counts as unmatched until a person checks it.
- The held-out gates and the code fingerprint guard against mistakes such as a changed setting, a missing system, or a late edit. They cannot stop someone who edits the checking code itself. The tagged commit and the evaluation record are the audit trail.
- Checking quotations against the SAP PDF re-extracts the text. A different Ghostscript or Tesseract version from the one a run used can extract slightly different text and turn a true quotation into an unverified one. Use the same tool versions for the runs and the evaluation.
- Without a PDF, the scorer checks quotations against the passage text in the run file and in a reviewer's saved passages, and takes that text as given.
- Quotation checks are exact string matches after whitespace normalization. They confirm the words exist in the cited passage. They do not confirm the passage applies to the component.
- Page numbers are SAP-internal. The manifest records how they map to PDF pages for each family.

## Agent behavior

- With `--context auto` the agent sends the whole SAP text with every call when it is at most 600,000 characters, and falls back to retrieved passages for a longer SAP. All three development SAPs fit. The fallback path scored 73 of 82 in its one run on the code as pushed.
- The conflict check runs only in whole-SAP context and only on answers that found support. It counts a conflict only when the differing value is in the component's own label and the SAP quotation is located on its page, so a conflict that depends on context outside the label is missed. When the check returns no usable answer the status stays as it was. The run summary counts those cases and the demo page shows them as not checked.
- A quotation counts only when it is whole words and whole numbers of the cited page, and at least two words or one word of five characters. `traceability/quotes.py` holds the rule, and the agent, the baseline, the reviewer's corrections, the scorers, and the demo page all use it. Re-scoring the saved development runs under it gave the same numbers. A footnote mark that extraction glued to a word counts as part of the word, so a true quotation that stops before the mark is refused. No instruction tells the model the rule in advance. The agent learns it from the rejection message and retries. The baseline has no retry.
- The conflict check counts a difference only when code can verify both sides. A difference the model reported and code could not verify leaves the status as it was. The run summary counts these and the demo page labels them.
- With `--workers`, a spending cap can be passed by the components in flight when it is reached, at most the number of workers, and each of those can still make up to 12 calls. Every call is counted as it returns, and every component that started is written. When a component fails with an error, no new component starts, the components before it are written, and those in flight after it are paid for and dropped.
- The agent's lookups are keyword search, read a section by heading text, and read a page. Sending images of scanned pages is available behind `--scanned-page-images`. It made no measurable difference on development data and is off by default.
- All three systems may answer not found in the supplied SAP after a documented search. The assessor sees only its retrieved candidates, so its not-found answers rest on a narrower search than the agent's or the baseline's. Each record lists the searches behind the answer.
- The spending cap uses recorded list prices and counts cache writes at twice the input rate. It is a guard that errs high, not a bill.
- When the agent reaches its lookup or submission limit it returns needs review with no evidence. That is safe for the reviewer and lowers measured accuracy.
- Prompts treat shell and SAP text as data. No test has probed adversarial text inside a SAP.

## Reviewer interface

- It is a single-user local page with no accounts. Two people reviewing the same file at once would interleave records.
- Reviewer time is the time between opening a component and saving, as measured by the browser. Time away from the page is included.
- The matrix exports as CSV and JSON. There is no PDF or Word export.
- The shell page image is shown only for shells that sit on a single page of the supplied PDF. TARVA's shell is a Word supplement and has no image.
- Without proposals, a reviewer can cite only passages found through the search box, which is keyword search over the same passages the agent uses.
- The page's export leaves out proposals a reviewer was not shown. The command-line export includes them, so run it only after the review session.

## Demo page

- `traceability.demo_app` serves development families only and refuses to start without their SAP PDFs. It shows saved runs and can run the agent live on one component at a time.
- Its spending cap is checked before each live run and one run happens at a time, so the session can pass the cap by one component's calls. Each call is counted as it returns, including when a run fails or the browser leaves. The first live run on a trial writes the SAP to the cache and cost $0.89 on ANB020-004. Later runs within the cache lifetime cost about a tenth of that.
- The server answers only requests whose Host and Origin are its own loopback address, and a live run needs a session token read from its own page. It has no accounts and no encryption, so do not expose the port beyond the machine.
- The Results view names the reference status of the components the agent gets wrong. Start with `--no-results` if anyone doing a timed review will use the page.
- A live result replaces the proposal shown for that component and starts as pending. A decision made on the replaced proposal stays in the review file under its own mapping ID and no longer shows.
- Quote highlights on a page image come from character positions in the PDF text layer, or from Tesseract word boxes on scanned pages. A quotation that spans a page break is highlighted only on its first page.
- It is a single-user local page, like the reviewer interface, and shares its review store format.
- `traceability.demo_export` writes a read-only copy for a static host. It has no live runs and no review. Its search ranks passages in the browser with a simpler keyword score than the server's BM25, so the order of results can differ from the local demo. It publishes the full SAP text, every page image, the shell labels, and each system's answers, so it exports a trial only when the manifest records open terms for the SAP and every shell. No development trial meets that today, so an export needs `--acknowledge-unverified` and restricted access. Whether Vercel Authentication covers a project's production address on the team's plan has not been checked: test the address in a private window before sharing it.
- Quotation highlights on page images now decode every character reference in the PDF text layer. Before this fix, 14 of 94 distinct cited quotations in the saved development runs, those containing characters such as ± or curly quotes, were shown without a highlight.

## Environment

- Citation offsets in the benchmark were produced with Ghostscript 10.05.1 and Tesseract 5.5.1. The development runs reported here used Ghostscript 10.02.1 and Tesseract 5.3.4 and reproduced the documented retrieval scores for ANB020-004.
