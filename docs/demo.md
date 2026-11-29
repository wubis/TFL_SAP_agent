# Demo Walkthrough

[Project overview](project-overview.md) · [Evaluation report](evaluation-report.md) · [Reviewer interface](build/04-reviewer-interface.md)

The demo page shows the three development trials: every shell component, the agent's proposal and the findings behind it, the SAP page with the cited words marked, the agent's steps, the three systems side by side, and the development results. With an API key it also runs the agent live on one component. The walkthrough below takes about five minutes.

The demo page is for showing the project. The [reviewer interface](build/04-reviewer-interface.md) is the tool for the timed reviewer study and keeps its own guide.

## Before the demo

Install the tools in the [README](../README.md). Put the three development SAP PDFs from the [source manifest](../data/source-manifest.json) in one folder, with any file names. The page matches them by checksum and refuses to start if one is missing.

The page needs a run file for each trial and system it shows, named `agent-<family>-run.jsonl` and `llm_baseline-<family>-run.jsonl`, in one folder. Run files are not stored in this repository because they contain SAP text. Use a saved set, or make one (about $4 for the agent and $2.50 for the baseline on all three trials):

```sh
mkdir -p runs/demo-runs
python3 -m traceability.agent --family NCT03469934 --pdf sources/anb020.pdf --ocr --workers 6 \
  --components benchmark/development/NCT03469934/components.jsonl > runs/demo-runs/agent-NCT03469934-run.jsonl
python3 -m traceability.llm_baseline --family NCT03469934 --pdf sources/anb020.pdf --ocr --workers 6 \
  --components benchmark/development/NCT03469934/components.jsonl > runs/demo-runs/llm_baseline-NCT03469934-run.jsonl
```

Repeat for `NCT02128555` and `ISRCTN12368131`. Then start the page and open the printed address:

```sh
python3 -m traceability.demo_app --sources sources --runs runs/demo-runs --state runs/demo --max-usd 3
```

Without `ANTHROPIC_API_KEY` in the environment the page says "Replay only" and everything except live runs works. With the key it says "Live runs on" and shows the session's spending against the cap. One live run happens at a time, and the cap is checked before each one, so the session can pass it by one component's calls. The first live run on a trial writes the SAP to the cache and cost $0.89 on ANB020-004. Later runs within a few minutes cost about a tenth of that. Set `TRACEABILITY_SAP_CACHE` to a folder so the page starts in seconds after the first time.

Take the backup screenshots before presenting: `node tests/browser/demo_workflow.js http://127.0.0.1:8770 runs/screenshots` walks the steps below and saves one image per step.

## Host a read-only copy

`traceability.demo_export` writes the demo as a folder of static files that any static host can serve, Vercel included:

```sh
python3 -m traceability.demo_export --sources sources --runs runs/demo-runs --out site
```

The hosted copy shows the saved runs: components, findings, the replay of the agent's steps, SAP page images with the cited words marked, search over the SAP passages, the three systems side by side, and the Results view. It cannot run the agent and it saves no review decisions. A static host has no server behind it, and an API key must never sit on a public page. Live runs and review stay in the local demo.

Everything in the folder is published once it is hosted. Read this list before you put it anywhere:

- The full text of each exported SAP and an image of every one of its pages. The APRIL SAP's cover page carries handwritten signatures, the ANB020-004 pages are headed CONFIDENTIAL and print an internal file path, and the TARVA article prints an author's email address.
- The shell labels and where each sits in its shell.
- Each system's status, rationale, and quotations for every component.
- The Results view, which names the reference status of the components the agent gets wrong.

The export therefore follows the `redistribution` fields of the source manifest. A trial is exported only when its SAP and every one of its shells carry terms the script recognises as open: a Creative Commons licence, the public domain, or a project-authored fixture. Today no development trial passes. The TARVA SAP is CC BY 4.0, but its shell, the ANB020-004 documents, and the APRIL documents are all recorded as unverified. So the command above refuses until one of two things is true:

1. The team has checked the terms and updated the manifest.
2. Access to the hosted copy is restricted to the team, and you pass `--acknowledge-unverified`. On Vercel that means turning on Vercel Authentication for the project under Deployment Protection, and checking in a private browser window that the address asks for a login before you share it.

`--no-page-images` leaves out the page images, which removes the signatures and the page headers but keeps the SAP text. `--no-results` leaves out the Results view. When any trial is left out, the Results view is left out with it, because the results cover every trial. The export writes `robots.txt` and a `vercel.json` that ask search engines not to index the pages. That is a request to crawlers. It does not restrict access.

The `site` and `sources` folders are ignored by git, because they hold SAP text. Deploy the folder directly, for example with `vercel deploy site`, and do not commit it. A second export into the same folder replaces the export's own files and keeps anything else there, such as `.vercel`.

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
6. The three systems. Open "Compare systems" to see keyword search's top passages, the general-purpose LLM's answer, and the agent's answer for the same component.
7. A review action. Press Accept on one proposal. On another press Correct, search the SAP in the Passages tab, select the exact words in a passage, press "Cite selection", set the status, and save. A correction to partially supported or needs review is refused until an open question is written.
8. Export. Use "Export matrix: CSV" at the bottom of the list. The file has one row per quotation with its section and page, the proposed status, the decision, and the status that stands after review.
9. Results. Open the Results view for the measured numbers and their cautions, and "How it works" for the flow diagram.

Keys: `j` and `k` move through the list, `a` accepts, `x` rejects.

## Points to state while presenting

- Code parses, retrieves, locates every quotation, and derives the status from the model's two findings. The model reads and judges. A person makes the final decision.
- The agent stops after a fixed number of lookups and attempts and hands the component to the reviewer.
- Reference annotations are never shown to the agent, and the page opens no reference file. They are used only for scoring. The Results view shows the scored report, which names the reference status of the components the agent gets wrong.
- The development numbers are tuning numbers against reference answers no person has signed off, and the agent's lead over the general-purpose LLM comes from one trial, ANB020-004. The held-out trials have not been run.
