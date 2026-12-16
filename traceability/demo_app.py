"""Demo workbench: browse the development trials, watch the agent trace a component, review, and export.

    python3 -m traceability.demo_app --sources path/to/sap-pdfs --runs path/to/run-files --state runs/demo
    python3 -m traceability.demo_app

With no `--sources` the page shows only the fictional demonstration trial in data/demonstration/, which
needs nothing outside this repository. With `--sources` it shows the development trials as well.
`--sources` is a folder holding the SAP PDFs named in data/source-manifest.json. Files are matched by
checksum, so their names do not matter. `--runs` is a folder of saved run files named
`agent-<family>-run.jsonl`, `llm_baseline-<family>-run.jsonl`, and `llm_two_pass-<family>-run.jsonl`. Without an API key the page replays
the saved steps of each run. With ANTHROPIC_API_KEY set, the agent can also be run live on one
component at a time, under a soft spending limit for the session. One live run happens at a time. The
limit is checked before every model call and each call is counted as it returns, so the session can
pass the limit by the cost of one call at most.

Only development trials are served. No code here opens a reference annotation file. The Results
view shows the scored report a script wrote to results/, and that report names the reference status
of the components the agent gets wrong. A reviewer in a study must not see it. Start the demo for a
reviewer with --reviewer NAME: the Results view is then off and cannot be turned on, decisions and
live results go to that reviewer's own folder under the state folder, and every saved decision is
tagged with the reviewer. Without --reviewer, each decision is tagged with whether the Results view
was on, so decisions made beside the reference answers can be told apart later.

The server listens on the loopback address. It refuses a request whose Host or Origin is not its
own, and a live run needs the session token that only its own page can read, so another web page
open in the same browser cannot start a run or read the data.
"""

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from traceability import budget, demo_family
from traceability.agent import SapIndex
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.demo_live import live_entry, system_view
from traceability.pages import page_characters, page_png, png_size, quote_boxes
from traceability.retrieval import ROOT, component_query, extract_pages, read_components, tokens, trial_name
from traceability.review import ReviewStore, load_conventions, load_run, load_schema, matrix_csv, matrix_json, summary

STATIC = Path(__file__).with_name("demo")
CONTENT_TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
SYSTEMS = ("agent", "llm_baseline", "llm_two_pass")
REVIEWER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")
MAX_BODY = 1_000_000
RESULTS = ROOT / "results" / "development-latest.json"


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


class Trial:
    """One development trial: its SAP, its shell components, and the saved runs for it."""

    def __init__(self, family, pdf, runs, state, ocr=True, tags=None, components=None, index_factory=SapIndex):
        self.index_factory = index_factory
        self.family, self.pdf, self.tags = family, pdf, dict(tags or {})
        self.family_id, self.sap = family["family_id"], family["sap"]
        self.shells = {shell["document_id"]: shell for shell in family["shells"]}
        if components is None:
            components = read_components(ROOT / "benchmark" / "development" / self.family_id / "components.jsonl")
        self.components = list(components)
        self.runs, inventory_ids = {}, {component["component_id"] for component in self.components}
        for system in SYSTEMS:
            path = runs / f"{system}-{self.family_id}-run.jsonl" if runs else None
            if path is not None and path.is_file():
                # Only this trial's own components. An entry for anything else in the file is never shown or counted.
                self.runs[system] = {entry["component"]["component_id"]: entry for entry in load_run(path)
                                     if entry["component"]["component_id"] in inventory_ids}
        self.state, self.ocr = state, ocr
        # Every proposal a decision may refer to: the saved ones and each live result of earlier sessions.
        self.proposals = list(self.runs.get("agent", {}).values())
        live = state / f"live-{self.family_id}-run.jsonl"
        if live.is_file():
            known = {component["component_id"] for component in self.components}
            for line in live.read_text(encoding="utf-8").splitlines():
                # One line per live result, several per component when it was run more than once. A line cut
                # short by a stop during the write is skipped, so the page still starts.
                try:
                    entry = json.loads(line)
                    component_id, mapping_id = entry["component"]["component_id"], entry["mapping"]["mapping_id"]
                    entry["mapping"]["assessment"]["status"], entry["retrieval"]["candidates"], entry["mapping"]["sap_id"]
                except (ValueError, KeyError, TypeError):
                    continue
                if component_id in known and isinstance(mapping_id, str):
                    self.proposals.append(entry)
                    self.runs.setdefault("agent", {})[component_id] = entry  # the latest result is the one shown
        self.write_lock = threading.Lock()
        self._index, self._store, self._lock = None, None, threading.Lock()
        self._images, self._characters = {}, {}

    @property
    def index(self):
        with self._lock:
            if self._index is None:
                self._index = self.index_factory(self.sap, extract_pages(self.sap, self.pdf, ocr=self.ocr), pdf=self.pdf)
            return self._index

    @property
    def store(self):
        """Review decisions for the agent's proposals in this trial."""
        with self._lock:
            if self._store is None:
                self._store = ReviewStore(self.state / f"{self.family_id}-reviews.jsonl", self.proposals,
                                          saps=[(self.sap["document_id"], self.sap["version"])])
            return self._store

    def agent_entries(self):
        runs = self.runs.get("agent", {})
        return [runs[component["component_id"]] for component in self.components if component["component_id"] in runs]

    def overview(self):
        statuses = {}
        for system, entries in self.runs.items():
            counts = {}
            for entry in entries.values():
                status = entry["mapping"]["assessment"]["status"]
                counts[status] = counts.get(status, 0) + 1
            statuses[system] = counts
        return {"family_id": self.family_id, "name": trial_name(self.family), "protocol_id": self.family.get("protocol_id"),
                "study_name": self.family.get("study_name"),
                "sap": {"document_id": self.sap["document_id"], "version": self.sap["version"], "date": self.sap.get("date"),
                        "pages": self.sap["pdf_pages"][1] - self.sap["pdf_pages"][0] + 1, "url": self.sap.get("url")},
                "shells": [{"shell_id": shell_id, "type": shell["type"], "label": shell["label"],
                            "authenticity": shell["authenticity"],
                            "components": sum(item["shell_id"] == shell_id for item in self.components)}
                           for shell_id, shell in self.shells.items()],
                "components": len(self.components), "statuses": statuses,
                "reviews": summary(self.agent_entries(), self.store.current) if "agent" in self.runs else None}

    def keyword_candidates(self, component, limit=10):
        # This read-only view must never start a paid reranking call.
        return self.index.bm25.search(component_query(component), limit)

    def detail(self):
        """Everything the workbench shows for this trial."""
        store = self.store
        rows = []
        for component in self.components:
            component_id = component["component_id"]
            row = {"component": component, "systems": {}}
            for system in SYSTEMS:
                entry = self.runs.get(system, {}).get(component_id)
                if entry is None:
                    continue
                row["systems"][system] = system_view(entry, system)
            agent = self.runs.get("agent", {}).get(component_id)
            if agent is not None:
                review = store.decision(agent["mapping"]["mapping_id"])
                row["review"] = review
                row["reviewer_passages"] = [store.extra_passages[pid] for pid in store.cited_extra(agent, review)]
            rows.append(row)
        return {"family_id": self.family_id, "rows": rows,
                "shells": {shell_id: {"type": shell["type"], "label": shell["label"], "authenticity": shell["authenticity"],
                                      "has_image": self.shell_page(shell_id) is not None} for shell_id, shell in self.shells.items()},
                "sap_pages": [{"page": page, "pdf_page": pdf_page, "method": method}
                              for page, pdf_page, _, method in self.index.sap.pages],
                "conventions": load_conventions(),
                "summary": summary(self.agent_entries(), store.current) if "agent" in self.runs else None}

    def shell_page(self, shell_id):
        """The PDF page of a shell that sits in the same file as the SAP, or None."""
        pages = self.shells.get(shell_id, {}).get("pdf_pages")
        same_file = self.shells.get(shell_id, {}).get("url") == self.sap.get("url")
        return pages[0] if pages and pages[0] == pages[1] and same_file else None

    def image(self, pdf_page):
        if pdf_page not in self._images:
            self._images[pdf_page] = page_png(self.pdf, pdf_page, dpi=110, colour=True)
        return self._images[pdf_page]

    def sap_image(self, page):
        if page not in self.index.sap.pdf_page:
            raise ValueError("No such SAP page")
        return self.image(self.index.sap.pdf_page[page])

    def page_size(self, pdf_page):
        """Width and height of a PDF page in points, the unit of its character boxes."""
        return tuple(value * 72 / 110 for value in png_size(self.image(pdf_page)))

    def locate(self, page, quote):
        """Where a quotation sits on a SAP page, as fractions of the page width and height."""
        sap = self.index.sap
        if page not in sap.pdf_page:
            raise ValueError("No such SAP page")
        pdf_page = sap.pdf_page[page]
        if pdf_page not in self._characters:
            self._characters[pdf_page] = page_characters(self.pdf, pdf_page, sap.method[page])
        width, height = self.page_size(pdf_page)
        boxes = quote_boxes(self._characters[pdf_page], quote)
        return {"page": page, "boxes": [[x0 / width, top / height, x1 / width, bottom / height] for x0, top, x1, bottom in boxes]}

    def search(self, query, limit=8):
        terms = dict.fromkeys(tokens(query), 1)
        passages = self.index.bm25.search(terms, limit) if terms else []
        self.store.add_passages(passages)
        return passages

    def replace_agent_entry(self, entry):
        """Put a live result in place of the proposal shown before and keep it in the state folder's run file.

        Returns the decision that stood on the replaced proposal, if any. That decision stays in the
        review file under its own mapping ID. The new proposal starts as pending.
        """
        store = self.store
        with self.write_lock:
            before = self.runs.get("agent", {}).get(entry["component"]["component_id"])
            replaced = store.current.get(before["mapping"]["mapping_id"]) if before else None
            self.state.mkdir(parents=True, exist_ok=True)
            with (self.state / f"live-{self.family_id}-run.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.proposals.append(entry)
            self.runs.setdefault("agent", {})[entry["component"]["component_id"]] = entry
            store.entries[entry["mapping"]["mapping_id"]] = entry
            store.saps.add((entry["mapping"]["sap_id"], entry["mapping"]["sap_version"]))
        return replaced["action"] if replaced else None

    def review(self, mapping_id, action, correction, note):
        with self.write_lock:
            return self.store.save(mapping_id, action, correction, note, **self.tags)


FINAL_GROUPS = {"answers exposed to development": "seen", "answers not directly exposed": "not_seen",
                "trial with no exposed answer": "trial_with_none_seen"}


def final_test_summary(root=None):
    """The pooled scores of the final test on the trials kept back from development, or None before it has run.

    It is read from the runner's record and the report beside it. Only counts are kept: no trial is named,
    and no component, label, or reference answer is in it, so a public copy can show it.
    """
    root = Path(root) if root else ROOT
    record_path = root / "benchmark" / "final-evaluation-record.json"
    reports = sorted((root / "results").glob("held-out-*/report.json"))
    if not record_path.is_file() or not reports:
        return None
    record = json.loads(record_path.read_text(encoding="utf-8"))
    if record.get("status") != "completed":
        return None
    report = json.loads(reports[-1].read_text(encoding="utf-8"))
    systems = []
    for key, body in report["systems"].items():
        pooled, quoted = body["pooled"], body.get("citation_accuracy") or {}
        whole = pooled["all"]
        systems.append({"key": key, "components": whole["components"], "status_correct": whole["status_correct"],
                        "anchors": whole["reference_anchors"], "anchors_found": whole["matched_anchors"],
                        "quotations": quoted.get("citations"), "quotations_verified": quoted.get("verified"),
                        "groups": {name: [pooled[group]["status_correct"], pooled[group]["components"]]
                                   for group, name in FINAL_GROUPS.items() if group in pooled}})
    return {"run_on": reports[-1].parent.name[-10:], "components": systems[0]["components"] if systems else 0,
            "trials": len(report.get("partition_families") or []), "systems": systems}


def reference_review(manifest):
    """How many trials of each partition have reference answers a person signed off, and when.

    It is read from the source manifest, so the page says what the project's records say. No name is given:
    the page is also written for a public copy.
    """
    review = {}
    for family in manifest.get("families") or []:
        development, record = family.get("partition") == "development", family.get("annotation_review")
        if not development and record is None:
            continue  # a trial with no reference answers to sign off, such as the fictional one
        record = record or {}
        # Two groups: the development trials, and the trials kept back for the final test.
        part = review.setdefault("development" if development else "test", {"trials": 0, "signed_off": 0, "signed_off_on": None, "names": set()})
        part["trials"] += 1
        if record.get("signed_off_by") and record.get("signed_off_on"):
            part["signed_off"] += 1
            part["signed_off_on"] = max(part["signed_off_on"] or "", record["signed_off_on"])
            part["names"].add(record["signed_off_by"])
    return {partition: {"trials": part["trials"], "signed_off": part["signed_off"], "signed_off_on": part["signed_off_on"],
                        "reviewers": len(part["names"])} for partition, part in review.items()}


class Workbench:
    def __init__(self, manifest, sources, runs=None, state=None, *, client=None, model=DEFAULT_MODEL, effort="medium",
                 max_usd=3.0, ocr=True, prices=None, results=True, reviewer=None, demonstration=False, hybrid=False):
        self.hybrid = hybrid
        index_factory = SapIndex
        if hybrid:
            from functools import partial
            from traceability.hybrid_agent import HybridBudget, HybridSapIndex
            if client is None:
                raise ValueError("Hybrid live runs need --ant or ANTHROPIC_API_KEY")
            self.budget = HybridBudget(model, max_usd, prices)
            index_factory = partial(HybridSapIndex, client=client, spend=self.budget)
        else:
            self.budget = budget.Budget(model, max_usd if client is not None else None, prices)
        files = {checksum(path): path for path in sorted(Path(sources).iterdir()) if path.suffix.lower() == ".pdf"} if sources else {}
        self.state = Path(state) if state else Path("runs/demo")
        if reviewer is not None:
            if not REVIEWER_NAME.fullmatch(reviewer):
                raise ValueError("A reviewer name is 1 to 40 letters, digits, hyphens, or underscores, starting with a letter or digit")
            # Each reviewer has a folder of their own, so no reviewer sees or overwrites another's decisions,
            # and a reviewer in a study never sees the Results view.
            self.state, results = self.state / "reviewers" / reviewer, False
        self.reviewer, self.references = reviewer, reference_review(manifest)
        tags = {"reviewer": reviewer, "results_visible": bool(results)} if reviewer else {"results_visible": bool(results)}
        self.trials = {}
        for family in manifest["families"]:
            # Held-out trials are never served, whatever is in the folders.
            if family.get("partition") != "development" or family.get("source_status") != "verified_pair":
                continue
            pdf = files.get(family["sap"].get("source_pdf_sha256"))
            if pdf is not None:
                self.trials[family["family_id"]] = Trial(family, pdf, Path(runs) if runs else None, self.state, ocr, tags,
                                                        index_factory=index_factory)
        if demonstration:
            # The fictional trial ships with the repository: its PDF, its components, and saved runs of each system.
            family, pdf, components = demo_family.load()
            own = Path(runs) if runs and (Path(runs) / f"agent-{family['family_id']}-run.jsonl").is_file() else demo_family.FOLDER / "saved-runs"
            self.trials[family["family_id"]] = Trial(family, pdf, own, self.state, ocr, tags, components, index_factory)
        if not self.trials:
            raise ValueError("No development SAP PDF from the source manifest was found in the sources folder")
        self.client, self.model, self.effort = client, model, effort
        self.max_usd, self.running, self.show_results = max_usd, threading.Lock(), results
        self.token = secrets.token_urlsafe(24)
        self.rules, self.schema = load_conventions(), load_schema()

    def trial(self, family_id):
        if family_id not in self.trials:
            raise ValueError("Unknown trial")
        return self.trials[family_id]

    def live(self):
        return {"enabled": self.client is not None, "model": self.model, "effort": self.effort, "hybrid": self.hybrid,
                "prices": self.budget.rates, **self.budget.report(), "max_usd": self.max_usd,
                "exhausted": self.budget.exhausted(), "token": self.token}

    def overview(self):
        results = json.loads(RESULTS.read_text(encoding="utf-8")) if self.show_results and RESULTS.is_file() else None
        return {"trials": [trial.overview() for trial in self.trials.values()], "live": self.live(), "results": results,
                "reviewer": self.reviewer, "references": self.references,
                "final_test": final_test_summary() if self.show_results else None}

    def run_live(self, family_id, component_id, on_event):
        """Trace one component now. Returns the run entry and the decision on the proposal it replaced, if any.

        Raises when live runs are off, the spending limit is reached, or another live run is in progress.
        The limit is soft: it is checked before every model call and each call is counted as it returns.
        With one run at a time, the session can pass the limit by the cost of one call at most. A run the
        limit stops part-way records nothing.
        """
        if self.client is None:
            raise ValueError("Live runs are off. Start the demo with ANTHROPIC_API_KEY set")
        trial = self.trial(family_id)
        component = next((item for item in trial.components if item["component_id"] == component_id), None)
        if component is None:
            raise ValueError("Unknown component")
        if not self.running.acquire(blocking=False):
            raise ValueError("Another live run is in progress. Wait for it to finish")
        try:
            if self.budget.exhausted():
                raise ValueError("The spending limit for this session has been reached")
            return self._run(trial, component, on_event)
        except budget.CapReached:
            raise ValueError("The spending limit for this session was reached during this run, so the run was "
                             "stopped before its next model call and nothing was recorded") from None
        finally:
            self.running.release()

    def _run(self, trial, component, on_event):
        def relay(step):
            if self.hybrid and step["type"] == "started":
                step["hybrid"] = True
            if on_event:
                on_event(step)

        entry = live_entry(component, trial.shells[component["shell_id"]], trial.index, self.rules, self.client, self.model,
                           self.effort, on_event=relay, on_usage=self.budget.add, before_call=self.budget.check)
        if self.hybrid:
            from traceability.hybrid_agent import SETTINGS
            entry["run_settings"].update(SETTINGS)
            entry["rerank"] = trial.index.last_rerank
        return entry, trial.replace_agent_entry(entry)


def handler_for(bench):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def guard_headers(self):
            """No other site may frame this page or embed its responses."""
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")

        def allowed(self):
            """Only this server's own page may talk to it: the Host and any Origin must be the loopback address it serves."""
            port = self.server.server_address[1]
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") in hosts and (origin is None or origin in {f"http://{host}" for host in hosts}):
                return True
            self.close_connection = True
            self.send_json({"error": "This demo answers only its own page on the loopback address"}, 403)
            return False

        def send(self, status, body, content_type="application/json", headers=()):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type + ("" if content_type.startswith("image/") else "; charset=utf-8"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.guard_headers()
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def send_json(self, payload, status=200):
            self.send(status, json.dumps(payload, ensure_ascii=False))

        def stream(self, family_id, component_id):
            """Server-sent events for one live run: each step as it happens, then the finished entry."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.guard_headers()
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

            gone = threading.Event()

            def write(kind, payload):
                # A reader that has left must not abort the run: its calls are paid for, so let it finish and be saved.
                if gone.is_set():
                    return
                try:
                    self.wfile.write(f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except OSError:
                    gone.set()

            try:
                entry, replaced = bench.run_live(family_id, component_id, lambda event: write("step", event))
                write("done", {"mapping_id": entry["mapping"]["mapping_id"], "replaced_decision": replaced, "live": bench.live()})
            except Exception as exc:  # the stream is already open, so the error travels in it
                write("failed", {"error": str(exc) or type(exc).__name__, "live": bench.live()})

        def do_GET(self):
            if not self.allowed():
                return
            url = urlparse(self.path)
            query = {key: values[0] for key, values in parse_qs(url.query).items()}
            try:
                if url.path == "/":
                    self.send(200, (STATIC / "index.html").read_bytes(), "text/html")
                elif url.path.startswith("/static/"):
                    path = (STATIC / url.path[len("/static/"):]).resolve()
                    if STATIC.resolve() not in path.parents or not path.is_file() or path.suffix not in CONTENT_TYPES:
                        raise FileNotFoundError(url.path)
                    self.send(200, path.read_bytes(), CONTENT_TYPES[path.suffix])
                elif url.path == "/api/overview":
                    self.send_json(bench.overview())
                elif url.path == "/api/trial":
                    self.send_json(bench.trial(query.get("family", "")).detail())
                elif url.path == "/api/keyword":
                    trial = bench.trial(query.get("family", ""))
                    component = next((item for item in trial.components if item["component_id"] == query.get("component")), None)
                    if component is None:
                        raise ValueError("Unknown component")
                    self.send_json({"passages": trial.keyword_candidates(component)})
                elif url.path == "/api/search":
                    self.send_json({"passages": bench.trial(query.get("family", "")).search(query.get("q", ""))})
                elif url.path == "/api/locate":
                    self.send_json(bench.trial(query.get("family", "")).locate(int(query.get("page", "0")), query.get("quote", "")))
                elif url.path == "/sap-page.png":
                    self.send(200, bench.trial(query.get("family", "")).sap_image(int(query.get("page", "0"))), "image/png",
                              [("Cache-Control", "private, max-age=3600")])
                elif url.path == "/shell-page.png":
                    trial = bench.trial(query.get("family", ""))
                    page = trial.shell_page(query.get("shell", ""))
                    if page is None:
                        raise ValueError("No page image is available for this shell")
                    self.send(200, trial.image(page), "image/png", [("Cache-Control", "private, max-age=3600")])
                elif url.path == "/api/run":
                    # Starting a run spends money, so it needs the token that only this server's own page can read.
                    if not hmac.compare_digest(query.get("token", "").encode("utf-8"), bench.token.encode("utf-8")):
                        self.send_json({"error": "A live run must be started from the demo page"}, 403)
                    else:
                        self.stream(query.get("family", ""), query.get("component", ""))
                elif url.path in ("/export.csv", "/export.json"):
                    trial = bench.trial(query.get("family", ""))
                    as_csv = url.path.endswith(".csv")
                    name = f"traceability-matrix-{trial.family_id}." + ("csv" if as_csv else "json")
                    body = (matrix_csv if as_csv else matrix_json)(trial.agent_entries(), trial.store.current)
                    self.send(200, body, "text/csv" if as_csv else "application/json",
                              [("Content-Disposition", f'attachment; filename="{name}"')])
                else:
                    self.send_json({"error": "Not found"}, 404)
            except FileNotFoundError:
                self.send_json({"error": "Not found"}, 404)
            except (ValueError, KeyError, subprocess.CalledProcessError, OSError) as exc:
                self.send_json({"error": str(exc) or "Invalid request"}, 400)

        def do_POST(self):
            if not self.allowed():
                return
            try:
                # Browsers cannot send JSON cross-origin without a preflight, which this server never grants.
                if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                    raise ValueError("Send JSON")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    raise ValueError("Request body is missing or too large")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or self.path != "/api/review":
                    raise ValueError("Unknown request")
                note = body.get("note")
                if not all(isinstance(body.get(key), str) for key in ("family", "mapping_id", "action")) \
                        or not (note is None or isinstance(note, str)):
                    raise ValueError("family, mapping_id, action, and note must be text")
                trial = bench.trial(body["family"])
                record = trial.review(body["mapping_id"], body["action"], body.get("correction"), note)
                self.send_json({"review": record, "summary": summary(trial.agent_entries(), trial.store.current)})
            except (ValueError, TypeError, KeyError, AttributeError, RecursionError, json.JSONDecodeError) as exc:
                # The body may be unread, so this connection cannot carry another request.
                self.close_connection = True
                self.send_json({"error": (str(exc) or "Invalid request")[:500]}, 400)

    return Handler


def make_server(sources, runs=None, state=None, *, host="127.0.0.1", port=8770, client=None, **settings):
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    bench = Workbench(manifest, sources, runs, state, client=client, **settings)
    server = ThreadingHTTPServer((host, port), handler_for(bench))
    server.bench = bench
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", type=Path, help="Folder holding the SAP PDFs from the source manifest. "
                                                      "Without it, only the fictional demonstration trial is shown")
    parser.add_argument("--runs", type=Path, help="Folder of saved run files to browse and replay")
    parser.add_argument("--state", type=Path, default=Path("runs/demo"), help="Folder for review decisions and live results")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--model", default=os.environ.get("TRACEABILITY_MODEL", DEFAULT_MODEL))
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--max-usd", type=float, default=3.0,
                        help="Soft spending limit for live runs in this session. It is checked before every model call, "
                             "so the session can pass it by the cost of one call")
    parser.add_argument("--usd-per-mtok", type=float, nargs=3, metavar=("INPUT", "OUTPUT", "CACHE_READ"),
                        help="Prices per million tokens, for a model with no recorded price")
    parser.add_argument("--no-results", action="store_true",
                        help="Leave out the Results view, which names the reference status of the agent's misses")
    parser.add_argument("--reviewer", help="Name of the reviewer using this session. Decisions and live results go to "
                                           "STATE/reviewers/NAME, each decision is tagged with the name, and the Results view is off")
    parser.add_argument("--no-ocr", action="store_true", help="Skip Tesseract for pages with no text layer")
    parser.add_argument("--hybrid", action="store_true", help="Use local BGE and Haiku for retrieved-context live runs")
    parser.add_argument("--ant", action="store_true", help="Use the authenticated ant CLI for hybrid live runs")
    args = parser.parse_args()
    client = None
    if args.ant:
        if not args.hybrid:
            parser.error("--ant requires --hybrid")
        from traceability.hybrid_agent import AntClient
        client = AntClient()
    elif os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic()
    try:
        server = make_server(args.sources, args.runs, args.state, port=args.port, client=client, model=args.model,
                             effort=args.effort, max_usd=args.max_usd, ocr=not args.no_ocr,
                             prices=args.usd_per_mtok, results=not args.no_results and args.sources is not None,
                             reviewer=args.reviewer, demonstration=True, hybrid=args.hybrid)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    mode = "live runs on" if client is not None else "replay only (no API key)"
    print(f"Demo at http://127.0.0.1:{server.server_address[1]}/ with {len(server.bench.trials)} trial(s), {mode}. Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
