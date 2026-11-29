"""Demo workbench: browse the development trials, watch the agent trace a component, review, and export.

    python3 -m traceability.demo_app --sources path/to/sap-pdfs --runs path/to/run-files --state runs/demo

`--sources` is a folder holding the SAP PDFs named in data/source-manifest.json. Files are matched by
checksum, so their names do not matter. `--runs` is a folder of saved run files named
`agent-<family>-run.jsonl` and `llm_baseline-<family>-run.jsonl`. Without an API key the page replays
the saved steps of each run. With ANTHROPIC_API_KEY set, the agent can also be run live on one
component at a time, under a spending cap for the session.

Only development trials are served. The page never reads reference answers: the results view shows
the numbers a scoring script wrote to results/.
"""

import argparse
import hashlib
import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from traceability import budget
from traceability.agent import SapIndex, trace_component
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.mapping import assessment_for
from traceability.pages import page_characters, page_png, png_size, quote_boxes
from traceability.retrieval import ROOT, extract_pages, read_components, tokens, trial_name
from traceability.review import ReviewStore, load_conventions, load_run, load_schema, matrix_csv, matrix_json, summary

STATIC = Path(__file__).with_name("demo")
CONTENT_TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
SYSTEMS = ("agent", "llm_baseline")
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

    def __init__(self, family, pdf, runs, state, ocr=True):
        self.family, self.pdf = family, pdf
        self.family_id, self.sap = family["family_id"], family["sap"]
        self.shells = {shell["document_id"]: shell for shell in family["shells"]}
        inventory = ROOT / "benchmark" / "development" / self.family_id / "components.jsonl"
        self.components = list(read_components(inventory))
        self.runs = {}
        for system in SYSTEMS:
            path = runs / f"{system}-{self.family_id}-run.jsonl" if runs else None
            if path is not None and path.is_file():
                self.runs[system] = {entry["component"]["component_id"]: entry for entry in load_run(path)}
        self.state, self.ocr = state, ocr
        self._index, self._store, self._lock = None, None, threading.Lock()
        self._images, self._characters = {}, {}

    @property
    def index(self):
        with self._lock:
            if self._index is None:
                self._index = SapIndex(self.sap, extract_pages(self.sap, self.pdf, ocr=self.ocr), pdf=self.pdf)
            return self._index

    @property
    def store(self):
        """Review decisions for the agent's proposals in this trial."""
        with self._lock:
            if self._store is None:
                entries = list(self.runs.get("agent", {}).values())
                self._store = ReviewStore(self.state / f"{self.family_id}-reviews.jsonl", entries)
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
        return self.index.first_candidates(component, limit)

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
                trace = entry.get(system if system == "agent" else "baseline") or {}
                row["systems"][system] = {
                    "mapping_id": entry["mapping"]["mapping_id"], "assessment": entry["mapping"]["assessment"],
                    "candidates": entry["retrieval"]["candidates"], "checks": trace.get("checks"),
                    "steps": trace.get("steps"), "lookups": trace.get("lookups"), "model_calls": trace.get("model_calls"),
                    "conflict_check": trace.get("conflict_check"), "handed_off": trace.get("handed_off"),
                    "usage": trace.get("usage"), "context": trace.get("context"),
                    "settings": {key: (entry.get("run_settings") or {}).get(key) for key in ("model", "effort", "code_commit")},
                }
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

    def locate(self, page, quote):
        """Where a quotation sits on a SAP page, as fractions of the page width and height."""
        sap = self.index.sap
        if page not in sap.pdf_page:
            raise ValueError("No such SAP page")
        pdf_page = sap.pdf_page[page]
        if pdf_page not in self._characters:
            self._characters[pdf_page] = page_characters(self.pdf, pdf_page, sap.method[page])
        width, height = (value * 72 / 110 for value in png_size(self.image(pdf_page)))
        boxes = quote_boxes(self._characters[pdf_page], quote)
        return {"page": page, "boxes": [[x0 / width, top / height, x1 / width, bottom / height] for x0, top, x1, bottom in boxes]}

    def search(self, query, limit=8):
        terms = dict.fromkeys(tokens(query), 1)
        passages = self.index.bm25.search(terms, limit) if terms else []
        self.store.add_passages(passages)
        return passages

    def replace_agent_entry(self, entry):
        """Put a live result in place of the saved one and keep it in the session's own run file."""
        self.runs.setdefault("agent", {})[entry["component"]["component_id"]] = entry
        store = self.store
        store.entries[entry["mapping"]["mapping_id"]] = entry
        store.saps.add((entry["mapping"]["sap_id"], entry["mapping"]["sap_version"]))
        self.state.mkdir(parents=True, exist_ok=True)
        with (self.state / f"live-{self.family_id}-run.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


class Workbench:
    def __init__(self, manifest, sources, runs=None, state=None, *, client=None, model=DEFAULT_MODEL, effort="medium",
                 max_usd=3.0, ocr=True):
        files = {checksum(path): path for path in sorted(Path(sources).iterdir()) if path.suffix.lower() == ".pdf"}
        self.state = Path(state) if state else Path("runs/demo")
        self.trials = {}
        for family in manifest["families"]:
            # Held-out trials are never served, whatever is in the folders.
            if family.get("partition") != "development" or family.get("source_status") != "verified_pair":
                continue
            pdf = files.get(family["sap"].get("source_pdf_sha256"))
            if pdf is not None:
                self.trials[family["family_id"]] = Trial(family, pdf, Path(runs) if runs else None, self.state, ocr)
        if not self.trials:
            raise ValueError("No development SAP PDF from the source manifest was found in the sources folder")
        self.client, self.model, self.effort = client, model, effort
        self.budget, self.spend_lock = budget.Budget(model, max_usd), threading.Lock()
        self.rules, self.schema = load_conventions(), load_schema()

    def trial(self, family_id):
        if family_id not in self.trials:
            raise ValueError("Unknown trial")
        return self.trials[family_id]

    def live(self):
        return {"enabled": self.client is not None, "model": self.model, "effort": self.effort,
                "prices": self.budget.rates, **self.budget.report(), "exhausted": self.budget.exhausted()}

    def overview(self):
        results = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.is_file() else None
        return {"trials": [trial.overview() for trial in self.trials.values()], "live": self.live(), "results": results}

    def run_live(self, family_id, component_id, on_event):
        """Trace one component now. Returns the run entry. Raises when live runs are off or the cap is reached."""
        if self.client is None:
            raise ValueError("Live runs are off. Start the demo with ANTHROPIC_API_KEY set")
        if self.budget.exhausted():
            raise ValueError("The spending cap for this session has been reached")
        trial = self.trial(family_id)
        component = next((item for item in trial.components if item["component_id"] == component_id), None)
        if component is None:
            raise ValueError("Unknown component")
        shell = trial.shells[component["shell_id"]]
        index, constructed = trial.index, shell["authenticity"] == "constructed"
        context = index.context_for("auto")
        decision, shown, trace = trace_component(
            component, index, constructed, self.rules, self.client, self.model, self.effort, output_type=shell.get("type"),
            context=context, conflict_check=context == "full", on_event=on_event)
        with self.spend_lock:
            self.budget.add(trace["usage"])
        retrieval = {"component_id": component_id, "sap_id": index.sap_id, "sap_version": index.version,
                     "shell_id": component["shell_id"], "constructed_shell": constructed, "candidates": shown}
        run_id = "live-" + hashlib.sha256(os.urandom(16)).hexdigest()[:16]
        conventions = {rule["convention_id"] for rule in self.rules}
        entry = {"component": component, "retrieval": retrieval, "agent": trace,
                 "mapping": {"record_type": "mapping", "mapping_id": f"{run_id}:{component_id}", "component_id": component_id,
                             "sap_id": index.sap_id, "sap_version": index.version,
                             "assessment": assessment_for(retrieval, decision, conventions)},
                 "run_settings": {"system": "agent", "model": self.model, "effort": self.effort, "context": context,
                                  "source": "demo live run"}}
        trial.replace_agent_entry(entry)
        return entry


def handler_for(bench):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def send(self, status, body, content_type="application/json", headers=()):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type + ("" if content_type.startswith("image/") else "; charset=utf-8"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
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
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

            def write(kind, payload):
                self.wfile.write(f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.flush()

            try:
                entry = bench.run_live(family_id, component_id, lambda event: write("step", event))
                write("done", {"mapping_id": entry["mapping"]["mapping_id"], "live": bench.live()})
            except BrokenPipeError:
                pass
            except Exception as exc:  # the stream is already open, so the error travels in it
                try:
                    write("failed", {"error": str(exc) or type(exc).__name__})
                except OSError:
                    pass

        def do_GET(self):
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
                trial = bench.trial(body.get("family", ""))
                record = trial.store.save(body.get("mapping_id"), body.get("action"), body.get("correction"), body.get("note"))
                self.send_json({"review": record, "summary": summary(trial.agent_entries(), trial.store.current)})
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                self.send_json({"error": str(exc) or "Invalid request"}, 400)

    return Handler


def make_server(sources, runs=None, state=None, *, host="127.0.0.1", port=8770, client=None, **settings):
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    bench = Workbench(manifest, sources, runs, state, client=client, **settings)
    server = ThreadingHTTPServer((host, port), handler_for(bench))
    server.bench = bench
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", type=Path, required=True, help="Folder holding the SAP PDFs from the source manifest")
    parser.add_argument("--runs", type=Path, help="Folder of saved run files to browse and replay")
    parser.add_argument("--state", type=Path, default=Path("runs/demo"), help="Folder for review decisions and live results")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--model", default=os.environ.get("TRACEABILITY_MODEL", DEFAULT_MODEL))
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--max-usd", type=float, default=3.0, help="Spending cap for live runs in this session")
    parser.add_argument("--no-ocr", action="store_true", help="Skip Tesseract for pages with no text layer")
    args = parser.parse_args()
    client = None
    if os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic()
    try:
        server = make_server(args.sources, args.runs, args.state, port=args.port, client=client, model=args.model,
                             effort=args.effort, max_usd=args.max_usd, ocr=not args.no_ocr)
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
