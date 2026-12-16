# Demo Walkthrough

[Project overview](project-overview.md) · [Evaluation report](evaluation-report.md) · [Reviewer interface](build/04-reviewer-interface.md)

The demo page shows the three development trials and one fictional trial: every shell component, the agent's proposal and the findings behind it, the SAP page with the cited words marked, the agent's steps, the systems side by side, and the development results. With an API key it also runs the agent live on one component. The walkthrough below takes about five minutes.

To see the page with nothing but this repository, run `python3 -m traceability.demo_app` and open the printed address. That shows the fictional trial DEMO-001, whose SAP, shells, and saved runs are in `data/demonstration/`. Every name and rule in it is invented.

The demo page is for showing the project. The [reviewer interface](build/04-reviewer-interface.md) is the tool for the timed reviewer study and keeps its own guide.

## Before the demo

Install the tools in the [README](../README.md). Put the three development SAP PDFs from the [source manifest](../data/source-manifest.json) in one folder, with any file names. The page matches them by checksum and refuses to start if one is missing.

For the development trials the page needs a run file for each trial and system it shows, named `agent-<family>-run.jsonl`, `llm_baseline-<family>-run.jsonl`, and `llm_two_pass-<family>-run.jsonl`, in one folder. Those run files are not stored in this repository because they contain SAP text. Use a saved set, or make one (about $5 for the agent, $2 for the general-purpose LLM, and $3 for the two-pass LLM on all three trials):

```sh
mkdir -p runs/demo-runs
python3 -m traceability.agent --family NCT03469934 --pdf sources/anb020.pdf --ocr --workers 6 \
  --components benchmark/development/NCT03469934/components.jsonl > runs/demo-runs/agent-NCT03469934-run.jsonl
python3 -m traceability.llm_baseline --family NCT03469934 --pdf sources/anb020.pdf --ocr --workers 6 \
  --components benchmark/development/NCT03469934/components.jsonl > runs/demo-runs/llm_baseline-NCT03469934-run.jsonl
python3 -m traceability.llm_baseline --conflict-check --family NCT03469934 --pdf sources/anb020.pdf --ocr --workers 6 \
  --components benchmark/development/NCT03469934/components.jsonl > runs/demo-runs/llm_two_pass-NCT03469934-run.jsonl
```

Repeat for `NCT02128555` and `ISRCTN12368131`. Then start the page and open the printed address:

```sh
python3 -m traceability.demo_app --sources sources --runs runs/demo-runs --state runs/demo --max-usd 3
```

Without `ANTHROPIC_API_KEY` in the environment the page says "Replay only" and everything except live runs works. With the key it says "Live runs on" and shows the session's spending against a soft limit. One live run happens at a time. The limit is checked before every model call, and a call already in flight is not interrupted, so the session can pass the limit by the cost of one call. A run the limit stops part-way records nothing. The first live run on a trial writes the SAP to the cache and cost $0.89 on ANB020-004. Later runs within a few minutes cost about a tenth of that. Set `TRACEABILITY_SAP_CACHE` to a folder so the page starts in seconds after the first time.

For a reviewer in a study, start the page with `--reviewer NAME`. Decisions and live results then go to `STATE/reviewers/NAME`, every saved decision is tagged with the name, and the Results view is off and cannot be turned on, because it names the reference status of the components the agent gets wrong. Without `--reviewer`, each decision records whether the Results view was on.

Take the backup screenshots before presenting: `node tests/browser/demo_workflow.js http://127.0.0.1:8770 runs/screenshots` walks the steps below and saves one image per step.

## Host a copy

`traceability.demo_export` writes the demo as a folder of static files that a static host can serve, Vercel included. The hosted copy shows saved runs: components, findings, the replay of the agent's steps, SAP page images with the cited words marked, search over the SAP passages, and the systems side by side. A plain copy is read-only: it cannot run the agent and has no review. A public copy exported with `--live` can run the agent and take review decisions, through one server function, and the section on it below says what that costs and who can use it. Nothing a visitor does is saved on the host. An API key is never part of an export.

A saved run is always labeled as a saved run. Its replay shows the steps at the speed they were recorded and calls no model. Until December 1, 2026 the replay ran about four times faster than the recorded times, which made it look like a live run.

Everything in the folder is published once it is hosted: the full text of each exported SAP, an image of every page, the shell labels, and each system's answers. So there are two kinds of copy, and no option turns one into the other.

### A public copy

```sh
python3 -m traceability.demo_export --out site
```

This needs nothing outside the repository. It holds the fictional trial DEMO-001 and nothing else: 19 components, 7 page images, 0.6 MB. It can be put on a public address today.

It was first hosted at [tfl-sap-traceability-demo.vercel.app](https://tfl-sap-traceability-demo.vercel.app) on December 1, 2026, in the Vercel project `tfl-sap-traceability-demo`. Later that day the copy there was replaced by the one that runs the agent, described next.

One Vercel setting matters for a public copy. A project created through Vercel's API starts with Vercel Authentication on for its `vercel.app` addresses, so visitors get a Vercel sign-in page. For this project it was turned off (Project Settings, Deployment Protection, Vercel Authentication). Leave it on for any project that holds a restricted copy.

### A public copy that runs the agent

```sh
python3 -m traceability.demo_export --out site --live
```

This writes the public copy and adds what a host needs to run the agent on request:

- `api/run.py`, one server function. On Vercel it answers at `/api/run`.
- `_function/`, which holds the agent's code copied unchanged from this repository, the text of each exported SAP as it was extracted, the display conventions, and the schema. The host is told to serve nothing from this folder.
- `requirements.txt`, with the packages the function needs at the versions this repository pins: the two the systems use, and `pypdf` from `requirements-hosted.txt` for reading an uploaded SAP.

Set `ANTHROPIC_API_KEY` in the host's environment before deploying. On Vercel, add it to the project as a sensitive environment variable for Production. The page then reads "Hosted copy · live runs on", and the Trace tab has a "Run the agent now" button. Each press calls the model through the same `trace_component` that every run file comes from. The steps appear as the function reports them, and the result replaces the saved proposal on that page until it is reloaded.

Accept, Correct, and Reject work on a live copy as well. The function checks each decision with the same code as the local demo and keeps nothing, so a correction the local demo refuses is refused here with the same message. The function takes a passage only when it is the SAP's own text. A hosted copy cannot prove that a proposal it exports is the one the model wrote. The page holds the proposal, and the function keeps no record of its runs to compare it with. The page holds the decisions until it is reloaded, and "Export matrix" writes the CSV or JSON from what the page holds, live results and decisions included. For decisions that have to last, such as a reviewer study, use the local demo, which appends every decision to a file.

Anyone who can open the page can start a run, and each run spends from that key. On the fictional trial a run cost 2 to 7 cents in the checks of December 1, 2026. The function keeps three soft limits: $0.75 for one run, $6 for one running instance, and 40 runs an hour for one instance. They live in the memory of one instance. A serverless host runs several instances and replaces them often, so they bound a burst and are not a spending protection. Three things do protect the key, and the host has to set them:

- A spending limit on the key at the provider. It is the only firm bound on spend. Check that it is set before a live copy is public. In the Claude Console it is the "Monthly spend limit" of the organization on the Spend limits page (`platform.claude.com/settings/spend-limits`), and it covers every key of the organization. When it is reached, a live run ends with "Live runs are paused: the spending limit on this copy's API key has been reached", and the saved runs, review, and export keep working.
- `LIVE_PASSCODE` in the host's environment. Every request that calls the model or reads an upload then needs that passcode, and the page asks for it once for each browser tab. The function reads it from the `X-Live-Passcode` header only. A passcode written in the address is ignored, so it does not end up in a host's request log.
- `LIVE_RUNS=off` in the host's environment, or removing the key. Either turns live runs off without a new export. Redeploy after changing an environment variable.

A request also has to say that it comes from the copy's own page (`Sec-Fetch-Site: same-origin`), which keeps another site's page from using a visitor's browser. A program that writes its own headers passes that check.

Two protections are still open. The soft limits are not shared: each running instance counts its own spend and its own runs, and there is no ledger across instances, so the provider's spending limit stays the only firm bound. And an upload is read inside the function's own process, with limits on size, pages, characters, OCR pages, and extraction time (20 seconds for the text of a PDF, checked between pages), but with no separate low-privilege process and no memory limit. The host's 60-second stop is the only hard one.

A run has 50 seconds, inside the 60 the host gives the function, and each model call is given what is left. The client does not retry on its own. So a slow or busy model ends the run with a message, and the host never cuts a stream in the middle. Both numbers come from `FUNCTION_SECONDS` in `traceability/demo_live.py`.

Of the trials in this repository, the function runs only the ones in the public copy, which today means DEMO-001. A restricted copy cannot be exported with `--live`. `traceability/demo_live.py` lists what the function refuses.

A visitor can also bring a SAP of their own with "Use your own SAP". Choose a PDF or plain text SAP and a PDF, plain text or DOCX shell, up to 4.4 MB each. For a combined file, give both ranges explicitly. The server rejects overlapping ranges. The browser also compares page text digests to catch copies saved as separate files. Manually check the SAP range for other shells or reformatted copies. The server reads the SAP and cuts it into passages. It then reads the shell: one model call lists each table, figure, and listing on those pages with its title, its population, its labels, and the endpoint, visit, and treatment groups it shows, and the server checks those fields against the cited page. The visitor checks that list, removes or corrects what is wrong, and can add labels or type all of them by hand. The population, visit, endpoint, and treatment groups are fields on the same form, because the agent is told them with every label of the output. The page then shows the SAP and its outputs as one more trial. "Run the agent now" then traces a label against that SAP with the same agent, and review and export work as on DEMO-001. What to know about it:

- This site keeps no file and no text. The page holds the SAP text and sends it with every request, and it is gone when the page is reloaded. The model provider caches the SAP text for a short time and may keep requests under its own retention terms. The passcode, where one is set, stays in the browser tab's session storage until the tab closes. The host's request logs were not checked.
- The shell text and selected shell images go to the model during upload. SAP text goes to the model when tracing a label. Both use the host's key. One run on a long SAP costs far more than one on the fictional trial, so one run on an upload has its own soft limit of $1.50. The limit is checked before each model call, so a first call that writes a long SAP to the cache can pass it: the 150-page fictional SAP below was estimated at $1.75 for its first run. `LIVE_UPLOADS=off` in the host's environment turns uploads off and leaves the other live runs on.
- The shell readers of this project cover the layouts they were written for, and none of them is run on an upload. The labels of an uploaded shell are listed by the model in one call at low effort (`traceability/shell_upload.py`), up to 40 pages and 60,000 characters at a time. A title, a population, a label, an endpoint, a visit, or a treatment group is kept only when matched on the reported page and, where recognizable, within its numbered output. To match, its words stand together there, spaces aside, or every word is there as a whole word, in the label's order, within 40 words of the first, which is how a table cell that was extracted out of line still counts. A number has to be whole: "5 mg" is not found in "10.5 mg". A title, a population, or a label matched only the second way is kept and named on the page for the visitor to confirm. When the page prints one heading of the output's type and the model gave another number, the printed number is used and the model's is named. What is left out is named on the page. That check catches an invented label, a label put together from words of different pages or of distant parts of one page, and a label whose words are on the page in another order, such as "B minus A" for "A minus B". It does not catch a label that is missed, a label given the wrong kind, a label built in order from words that stand close together on the page, or a unit cut short, such as "5 mg" where the page says "5 mg/kg". So the visitor's check of the list is part of the method. One reading takes 20 outputs and 200 labels, titles and populations counted, which is the number the page takes. On the fictional shell and on the FEV1 table of ANB020-004 the reading took 9 to 13 seconds and about 2 cents and listed the title, the population, the columns, the rows, and the footnotes. That is two files looked at by eye. The reading has not been scored against any inventory.
- Each label is listed once for an output. A statistic row repeated under several parameters, such as Mean (SD) under FEV1 and under FVC, becomes one label, so it is traced once and not once for each parameter. This project's own inventories repeat it. Add the repeated rows by hand when they need separate tracing.
- Endpoint, visit, and treatment groups are held once for an output and sent with every label of that output. For a table with several parameters or visits, leave those fields empty or split the output into one block for each parameter. Otherwise a row can be traced with another row's context. Context for each label would need a new form of the reading and is not built.
- A SAP page that gave no text is left out, and its number travels with the pages. When the agent answers "Not found in the SAP" on such an upload, the reply, the page, and the exported matrix say that those pages were not read and that absence is not established. The matrix then has two more columns, `unread_sap_pages` and `absence_not_established`. The agent itself is not told, and the status is not changed.
- Sparse SAP pages (under 20 words) and sparse or numbered figure shell pages receive local English OCR. The server uses at most 12 OCR pages per request and up to four shell page images. Split longer scans or upload searchable text. A live export carries the English data for OCR in `_function/tessdata/`, copied from the `tessdata-eng` package on the computer that makes the export. That wheel installs the file outside site-packages, and on Vercel the function could not read a scanned page until the copy carried the file. Check page numbers reported as unread or recognized by OCR, especially symbols, vertical axes and treatment names. On a figure page the PDF text and the OCR text are both searched, so a page listed as OCR can still hold labels from the PDF text. A label found in the OCR text only is named on the page. A figure suggestion without text support has a separate Add button. It stays out of the trace until you confirm it.
- A Word file is taken for the shell only. An uploaded SAP is a PDF or UTF-8 plain text.
- DOCX shell sections are numbered in document order, starting a new section at each numbered output heading. Introductory text can be section one. Use a PDF to preserve printed pagination or embedded charts. The SAP limit is 300 pages and 450,000 characters.
- An uploaded SAP has no page images. Its quotations are shown marked in the passage text.
- The page tells the visitor not to upload a confidential document. Nothing enforces that.
- The Results view of an uploaded SAP is its own runs, made in that session. Each row keeps the agent's original proposed status, evidence pages, and conflict check together. The visitor's decision and the final assessment are shown separately, with the correction's own evidence pages when corrected. Pending and rejected proposals have no final assessment. The Proposed totals always count the agent's original statuses. The row also shows the run's model calls, time, and cost. "Run the agent on the labels not yet run" runs them one at a time, because the function takes one run at a time, and stops at the first run that gives no result. An upload has no reference answers, so nothing there is scored.

#### Repeating the upload checks

Install both requirements files. Run `python -m pytest -q tests/test_upload_documents.py`. For the six real-document cases, set `TFL_UPLOAD_SOURCES` to a folder containing the six original PDFs and two original Word files named by their manifest document IDs with extensions `.pdf` and `.docx`. The tests verify checksums, exercise SAP indexing and replay the shell inventory through a stand-in model. No reference annotations, model key or network connection are needed. These tests measure which supplied labels survive validation. They do not measure automatic extraction accuracy.

The Results view and "How it works" say what is true of the copy they are on:

- A public copy shows pooled development and completed held-out scores, what those scores support, and their limits. The export keeps counts only, without trial names, component labels, or reference quotations. The results by trial and the components the agent gets wrong stay in the local demo and in a restricted copy. `--no-results` excludes both development and held-out result data and hides the Results tab. Reviewer mode likewise excludes both from the overview and exports. The default public fictional-only export still includes the permitted pooled summaries.
- Who signed off the reference answers is read from `data/source-manifest.json` and given as a count and a date, with no name.
- The method page says where decisions go on that copy: appended to a file in the local demo, kept on the page until a reload on a live copy, and not taken at all on a read-only copy.

To check a live copy on this computer before deploying it:

```sh
ANTHROPIC_API_KEY=... python3 -I tests/browser/hosted_copy_server.py site --port 8790 &
node tests/browser/hosted_live.js http://127.0.0.1:8790 runs/screenshots
```

Result on December 1, 2026: the live copy is deployed at [tfl-sap-traceability-demo.vercel.app](https://tfl-sap-traceability-demo.vercel.app). `tests/browser/hosted_live.js` passed all 28 checks against that address. Its live run made 2 model calls in about 9 seconds, and the replay of a saved run took 9.1 seconds for a run recorded at 8.9 seconds. The live result was accepted, another proposal was corrected with a passage found by search, and the exported matrix held both decisions and the live result. A decision on a forged passage and a run for a trial outside the copy were refused. The fictional SAP was then uploaded as a file with three written labels, the agent ran on one of them, and the matrix of that upload held the accepted result.

On December 3, 2026 the copy was deployed again after a review of the function: the parser of an uploaded text file, the time budget of a run, the check of where a request comes from, and the cells of the CSV matrix. The same 28 checks passed against the public address. A text file of 4.3 MB of line breaks, and one of 4.3 MB of form feeds, were each refused in under a second, and a request with no `Sec-Fetch-Site` header was refused. Later that day the copy was deployed once more with the message for a spending limit reached at the provider, and the 28 checks passed again. That message has only been tested with stand-in refusals, because the limit has not been reached on the real key.

A third deployment that day followed a review of the page itself. The Results tab of the public copy led to an empty page, "How it works" said that no person had signed off the references and that decisions are saved to a file, and the results were told in more than one way. The copy now shows the pooled development scores, takes the sign-off from the source manifest, says that its decisions last until a reload, and gives an uploaded SAP a Results view of its own runs. `tests/browser/hosted_live.js` passed all 44 checks against the public address, with four live runs: one on the fictional trial, one on a label of an uploaded copy of the fictional SAP, and two more started from that upload's Results view. None was on a real trial. A 150-page fictional SAP of 325,000 characters, made for the purpose, was then uploaded to the public address: it was read in about a second, and its four labels were run from the Results view in 48 seconds for an estimated $2.00, of which the first run, which writes the SAP to the cache, was $1.75. A teammate then corrected the Results view of an uploaded SAP, which had shown a reviewer's corrected status as the agent's proposal: the agent's original proposal, evidence, and conflict check now stay as they were, and the decision and the final assessment are shown beside them. With that change deployed, all 50 checks passed against the public address. After the held-out evaluation of December 2, the copy was deployed with the pooled held-out scores on its Results view, and all 51 checks passed against the public address. A first try, made within seconds of the deployment, failed two checks because the host was still serving the earlier page script.

A development trial enters a public copy only when two things are on record for its SAP and for every one of its shells. The source manifest gives redistribution terms the script recognises as open: a Creative Commons licence, the public domain, or a project-authored document. And [`data/public-hosting-approvals.json`](../data/public-hosting-approvals.json) names the document with the person who approved hosting it and the date. No option overrides either condition, and the list is empty today. Before approving a document, check its pages as well as its terms: the APRIL SAP's cover page carries handwritten signatures, the ANB020-004 pages are headed CONFIDENTIAL and print an internal file path, and the TARVA article prints an author's email address. `--no-page-images` leaves out the page images and keeps the SAP text.

### A restricted copy

```sh
python3 -m traceability.demo_export --sources sources --runs runs/demo-runs --out site-team --access restricted
```

This holds every development trial, whatever its terms, with the Results view. It is for the team only. The export enforces that on Vercel by writing a `middleware.js` that Vercel runs before every request. It asks for a user name and password and serves nothing without them. To use it:

1. In the Vercel project, set the environment variables `SITE_USER` and `SITE_PASSWORD`. With either unset, every request is refused.
2. Deploy the folder.
3. Open the address in a private browser window and confirm it asks for the password before you give the address to anyone. The middleware is tested as a function in this repository. It has not been tested on Vercel.

Turn on Vercel's own Deployment Protection for the project as well where the plan offers it. On any host other than Vercel the middleware file does nothing, so set up access control on that host before uploading a restricted copy. The page of a restricted copy says "Restricted copy" in its header.

The export also writes `robots.txt` and a `vercel.json` that ask search engines not to index the pages. That is a request to crawlers and restricts nothing.

The `site` and `sources` folders are ignored by git. Deploy the folder directly, for example with `vercel deploy site`, and do not commit a copy that holds SAP text. A second export into the same folder replaces the export's own files and keeps anything else there, such as `.vercel`.

To check an export before publishing it, serve the folder locally and run the browser check:

```sh
python3 -m http.server 8773 --bind 127.0.0.1 --directory site &
node tests/browser/static_site.js http://127.0.0.1:8773 runs/screenshots
```

## Steps to show

1. The shell and its components. Pick "Table: FEV1 summary by visit" in the Shell menu. The left pane lists every component the parser found, each with the agent's proposed status. Open the Shell tab on the right to show the original page.
2. One finding. Select the population label, Full Analysis Set. The middle pane shows the status, the rationale, and the two findings: the claim and what it applies to. The right pane opens the SAP page with the first quotation marked. Section 5.3 defines the set and Section 17.2.1.1 applies it to the secondary efficacy endpoints, which include FEV1. The label needs both.
3. A conflict. Select the column `ANB020 (N=XX)`. The agent proposes needs review, and the findings table shows why: the label reads ANB020, and Appendix 2 on scanned page 43 of the SAP gives Dummy1 as the display label for that arm. The open question asks a person which one stands.
4. The agent's steps. Open the Trace tab and press "Replay the saved run". The steps appear in order with their timings: the candidates from keyword search, each model call, the code check that located every quotation, and the conflict check. With a key, press "Run the agent now" on another component to show the same steps live.
5. A component with no SAP support. Filter by "Not found" and open one. No passage is cited, and the status records an absence. It makes no claim that the shell is wrong.
6. The systems. Open "Compare systems" to see keyword search's top passages, the general-purpose LLM's answer, the two-pass LLM's answer where a run of it is loaded, and the agent's answer for the same component.
7. A review action. Press Accept on one proposal. On another press Correct, search the SAP in the Passages tab, select the exact words in a passage, press "Cite selection", set the status, and save. A correction to partially supported or needs review is refused until an open question is written.
8. Export. Use "Export matrix: CSV" at the bottom of the list. The file has one row per quotation with its section and page, the proposed status, the decision, and the status that stands after review. A cell that begins with =, +, -, or @ is written with a leading apostrophe, so a spreadsheet shows it as text and never runs it as a formula. The JSON export carries the values unchanged.
9. Results. Open the Results view for the measured numbers and their cautions, and "How it works" for the flow diagram.

Keys: `j` and `k` move through the list, `a` accepts, `x` rejects.

## Points to state while presenting

- Code parses, retrieves, locates every quotation, and derives the status from the model's two findings. The model reads and judges. A person makes the final decision.
- The agent stops after a fixed number of lookups and attempts and hands the component to the reviewer.
- Reference annotations are never shown to the agent, and the page opens no reference file. They are used only for scoring. The Results view shows the scored report, which names the reference status of the components the agent gets wrong.
- The development numbers are tuning numbers. One teammate reviewed and signed off the development reference answers on December 1, 2026. The gain over a one-pass LLM comes from the second call that checks for conflicts, and from one trial, ANB020-004. A general-purpose LLM given that same second call scores within two components of the agent in every pairing of runs. The held-out evaluation ran once, on December 2, 2026: 73, 74, and 73 of 82 statuses correct for the agent, the two-pass LLM, and the one-pass LLM ([results](../results/held-out-2026-12-02/report.md)). One run does not rank the systems, and eighteen held-out answers had been exposed to development.
