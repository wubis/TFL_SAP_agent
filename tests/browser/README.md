# Browser check of the reviewer workflow

`node --test tests/browser/upload_results_unit.js` checks the uploaded-SAP Results renderer offline, without Playwright or a model. It covers corrected, accepted, pending, rejected, and unrun labels, including the original proposal totals and separate final evidence. A second check covers the note beside "Not found in the SAP" on an upload whose SAP has pages that could not be read. The hosted browser workflow also checks a correction and rejection through the interface.

`reviewer_workflow.js` drives the reviewer page in a real browser on the ANB020-004 development family. It needs Node, Playwright, the original ANB020-004 PDF, and a 64-component run file for that family. It is not part of `pytest`.

```sh
python3 -m traceability.retrieval --family NCT03469934 --pdf SAP_001.pdf \
  --components benchmark/development/NCT03469934/components.jsonl > runs/anb-retrieval.jsonl
python3 -m traceability.mapping --results runs/anb-retrieval.jsonl > runs/anb-mappings.jsonl
python3 -m traceability.review bundle --components benchmark/development/NCT03469934/components.jsonl \
  --results runs/anb-retrieval.jsonl --mappings runs/anb-mappings.jsonl > runs/anb-run.jsonl

# Phase 1: start the app, then make two corrections, one acceptance, and one rejection.
python3 -m traceability.reviewer_app --run runs/anb-run.jsonl --reviews runs/browser-reviews.jsonl \
  --family NCT03469934 --pdf SAP_001.pdf --port 8768 &
node tests/browser/reviewer_workflow.js correct http://127.0.0.1:8768 runs

# Phase 2: stop the app, start it again with the same files, then verify and export.
node tests/browser/reviewer_workflow.js verify http://127.0.0.1:8768 runs

python3 benchmark/score_development_mappings.py --family NCT03469934 \
  --run runs/anb-run.jsonl --reviews runs/browser-reviews.jsonl
```

Phase 1 corrects the table's population label with two candidate passages and the listing's population label with a passage found by search. Phase 2 checks, after a restart, that the decisions, the correction, and the searched passage are all shown again, and downloads the matrix.

Result on November 15, 2026: both phases passed with no page errors. The exported matrix had 65 rows. Scoring the reviewed assessments gave 3 links, 2 matched to reference anchors, 0 unverified, and 1 component with complete evidence, against 0 links before review.

## Demo page

`demo_workflow.js` drives the demo page: browse, replay a saved run, run the agent live when the server has an API key, accept one proposal, correct another with a passage found by search, export, and open the Results and How it works views. It saves a screenshot at each step. It needs Node, Playwright, the three development SAP PDFs, and saved run files as described in the [demo walkthrough](../../docs/demo.md).

```sh
python3 -m traceability.demo_app --sources sources --runs runs/demo-runs --state runs/demo-check --port 8771 &
node tests/browser/demo_workflow.js http://127.0.0.1:8771 runs/screenshots
```

Result on November 29, 2026: every check passed with no page errors, in replay mode and with one live run on the ANB020-004 population label (2 model calls, 11.8 seconds, $0.89 with a cold cache). After the changes that followed the review of the pull request, the check passed again in replay mode on new saved runs.

## Hosted copy with live runs

`hosted_live.js` checks a copy exported with `--live`, on this computer or at its public address. It checks that the page says live runs are on, that a saved run is labeled as saved and replays in the time it was recorded, that a live run calls the function, shows steps while it works, and replaces the proposal, and that a quotation of the live result is highlighted. It then accepts the live result, corrects another proposal with a passage found by search, exports the matrix, and checks that the file holds both decisions and the live result. It checks that a decision on a forged passage is refused, that the function's own files are not served, and that a run for a trial outside the copy is refused. Last, it uploads the fictional SAP as a file through "Use your own SAP", writes three labels, runs the agent on one, accepts the result, and checks the matrix of that upload. It starts two live runs, which cost a few cents. The upload needs `pypdf` from `requirements-hosted.txt` on the computer that serves the copy.

`hosted_copy_server.py` serves an exported folder the way its host does: the static files, the function at `/api/run` for GET and POST, and nothing under `/_function/`. Start it with `python3 -I` so the function imports the code the export put beside it.

```sh
python3 -m traceability.demo_export --out site --live
ANTHROPIC_API_KEY=... python3 -I tests/browser/hosted_copy_server.py site --port 8790 &
node tests/browser/hosted_live.js http://127.0.0.1:8790 runs/screenshots
```

Result on December 1, 2026: all 28 checks passed on this computer and against `https://tfl-sap-traceability-demo.vercel.app`, with no failed request and no page error.

Result on December 3, 2026, after the checks of the Results view, the method page, and the results of an uploaded SAP were added: all 44 checks passed on this computer and against the public address, with no failed request and no page error. Later that day, with the checks of a correction and a rejection on an uploaded SAP added, all 50 passed against the public address. With the upload of a shell file added, where the shell is read into labels that are checked and edited before the trial is made, all 57 checks passed on this computer and against the public address. On December 14, 2026, with the endpoint, visit, and treatment groups of an uploaded shell shown on the form and checked to reach the agent as the visitor corrected them, all 59 checks passed on this computer. The public address was redeployed with that change on December 15, 2026, and all 59 checks passed against it, with no failed request and no page error. On December 16, 2026, the public address was redeployed from `main` at 8d2dd87, which adds the two page ranges of a combined file and the reading of scanned, graphical, and Word shells. The script first reported 58 of 60: its new step sends overlapping page ranges, the server refuses them as it should, and the script counted that expected refusal in its two tallies. With that refusal left out of the tallies, all 60 checks passed against the public address. The script uploads a file with a text layer, so a scanned copy of the fictional shell page and a Word copy of its text were uploaded by hand as well. The scanned copy was refused with "Could not read the scanned pages". The same failure appears on this computer when only site-packages is on the path, because the `tessdata-eng` wheel installs the OCR language data outside it. With that data carried in the export, the public address read both copies into the same output with 11 labels, and all 60 checks passed again.

## Static export

`static_site.js` checks a folder written by `traceability.demo_export`, served by any static file server. For every exported trial it checks that the data loads, that the first and last SAP page images load, that a cited quotation is highlighted, and that both matrix links work. It also checks the read-only notice, the replay, search in the browser, the comparison, the method page, and the Results view: every table on a copy with the full results, the pooled scores on a public copy, and no Results tab on a copy with neither. It fails if the page asks for anything other than files.

```sh
python3 -m traceability.demo_export --out site
python3 -m http.server 8773 --bind 127.0.0.1 --directory site &
node tests/browser/static_site.js http://127.0.0.1:8773 runs/screenshots
```

That exports the public copy, which holds only the fictional trial DEMO-001 and needs nothing outside the repository. For the team's restricted copy of the development trials, add `--sources sources --runs runs/demo-runs --access restricted`. The local file server does not run the password middleware, so the check works on a restricted copy as well.

Result on November 29, 2026, on the public copy (19 components, 7 page images, 0.6 MB): every check passed with no failed request and no page error. On December 1, 2026 the same check passed against the hosted public copy at `https://tfl-sap-traceability-demo.vercel.app`, before that copy was replaced by the one with live runs. The same check passed earlier that day on an export of all three development trials (82 components, 70 page images, 6.0 MB).
