"""Live agent runs for a hosted copy of the demo.

A hosted copy is a folder of static files. `traceability.demo_export --live` adds one server function
to it, and this module is that function: it traces one shell component with the real agent, the same
`trace_component` every run file comes from, and streams each step to the page as it happens.

    GET /api/run?family=<trial>&component=<component ID>

The reply is a stream of server-sent events: a `step` for each step of the run, then `done` with the
finished proposal, or `failed` with the reason. Nothing is replayed and nothing is cached. Each
request calls the model.

What the function is given, and what it refuses:

- It reads the SAP as text the export extracted, so it needs no PDF tools on the host.
- It runs only the components the export put in its bundle. A public copy holds only trials whose
  documents may be published, so no other document can be sent to the model through it.
- The API key comes from the host's environment variable ANTHROPIC_API_KEY and is never sent to the
  page. Without it every request is answered with a plain message that live runs are off.
- Anyone who can open the page can start a run, and each run spends money. Three soft limits apply:
  the estimated cost of one run, the estimated spend of one running server instance, and the number of
  runs an instance starts in an hour. A serverless host may run several instances and replaces them
  often, so these limits bound a burst. They do not bound a day. Set a spending limit on the API key
  itself, and set LIVE_RUNS=off in the host's environment to turn live runs off without a new export.
- One run at a time for each instance.

The same function checks review decisions and writes the traceability matrix, and keeps neither:

    POST /api/run?do=review    one decision on one proposal, checked as the local demo checks it
    POST /api/run?do=export    the matrix, as CSV or JSON, for the proposals and decisions the page holds

The page sends the proposal with the decision, because the function holds no state. So the function
rebuilds every proposal from what it can verify. The component is its own copy. A passage is taken only
when it is this SAP's own text. Each quotation must be whole words of its passage, as in a run file.
A decision is then built by the same code that builds one in the local demo, so a correction that the
local demo refuses is refused here with the same message.

The page keeps live results and decisions only until it is reloaded. Nothing a visitor does is saved
on the host.
"""

import asyncio
import hashlib
import json
import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import parse_qs

from traceability import budget
from traceability.agent import SapIndex, trace_component
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.mapping import assessment_for
from traceability.pages import quote_boxes
from traceability.retrieval import extract_pages
from traceability.review import ReviewStore, load_conventions, matrix_csv, matrix_json

MAX_USD_PER_RUN = 0.75
MAX_USD_PER_INSTANCE = 6.0
RUNS_PER_HOUR = 40
BUNDLES = "data/live"
MAX_BODY = 1_500_000
MAX_ITEMS = 300
MAPPING_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:\-]{0,199}")
SHOWN = ("model", "effort", "code_commit", "source", "ran_at")


def system_view(entry, system):
    """What the page shows for one system's answer on one component."""
    trace = entry.get(system if system == "agent" else "baseline") or {}
    return {"mapping_id": entry["mapping"]["mapping_id"], "assessment": entry["mapping"]["assessment"],
            "candidates": entry["retrieval"]["candidates"], "checks": trace.get("checks"),
            "steps": trace.get("steps"), "lookups": trace.get("lookups"), "model_calls": trace.get("model_calls"),
            "conflict_check": trace.get("conflict_check"), "handed_off": trace.get("handed_off"),
            "usage": trace.get("usage"), "context": trace.get("context"),
            "settings": {key: (entry.get("run_settings") or {}).get(key) for key in SHOWN}}


def live_entry(component, shell, index, rules, client, model, effort, *, on_event=None, on_usage=None, before_call=None):
    """Trace one component now and return the run entry, in the shape of a line of a run file."""
    component_id, constructed = component["component_id"], shell["authenticity"] == "constructed"
    context = index.context_for("auto")
    decision, shown, trace = trace_component(
        component, index, constructed, rules, client, model, effort, output_type=shell.get("type"), context=context,
        conflict_check=context == "full", on_event=on_event, on_usage=on_usage, before_call=before_call)
    retrieval = {"component_id": component_id, "sap_id": index.sap_id, "sap_version": index.version,
                 "shell_id": component["shell_id"], "constructed_shell": constructed, "candidates": shown}
    run_id = "live-" + hashlib.sha256(os.urandom(16)).hexdigest()[:16]
    return {"component": component, "retrieval": retrieval, "agent": trace,
            "mapping": {"record_type": "mapping", "mapping_id": f"{run_id}:{component_id}", "component_id": component_id,
                        "sap_id": index.sap_id, "sap_version": index.version,
                        "assessment": assessment_for(retrieval, decision, rules)},
            "run_settings": {"system": "agent", "model": model, "effort": effort, "context": context,
                             "source": "demo live run", "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}


def bundle_for(trial):
    """Everything the function needs to trace this trial's components: no PDF, only what was read from it.

    The pages are kept as they were extracted, line breaks included, because the passages are cut along
    those lines. So the function's passages are the ones the local demo and the saved runs have.
    """
    sap = trial.index.sap
    pages = [list(page) for page in extract_pages(trial.sap, trial.pdf, ocr=trial.ocr)]
    characters, sizes = {}, {}
    for page, pdf_page, _, method in sap.pages:
        try:
            trial.locate(page, "")  # fills the trial's cache of character boxes for this page
            width, height = trial.page_size(pdf_page)
            characters[str(page)], sizes[str(page)] = trial._characters[pdf_page], [width, height]
        except (ValueError, KeyError, OSError):
            continue  # the page is still read by the agent. Its quotations are shown without a mark.
    return {"family": trial.family, "components": trial.components, "pages": pages, "characters": characters, "sizes": sizes}


class Refused(Exception):
    """A live run that was not started, with the reason to show on the page."""


class Hosted:
    """The trials of one hosted copy, ready to be traced, and the limits on doing so."""

    def __init__(self, root, client=None, *, model=None, effort="medium", max_usd_per_run=MAX_USD_PER_RUN,
                 max_usd_per_instance=MAX_USD_PER_INSTANCE, runs_per_hour=RUNS_PER_HOUR, environ=None):
        self.root, self.environ = Path(root), os.environ if environ is None else environ
        self.model = model or self.environ.get("TRACEABILITY_MODEL") or DEFAULT_MODEL
        self.effort, self.max_usd_per_run, self.runs_per_hour = effort, max_usd_per_run, runs_per_hour
        self.spend = budget.Budget(self.model, max_usd_per_instance)
        self._client, self._trials, self._rules = client, {}, None
        self.running, self.lock, self.started = threading.Lock(), threading.Lock(), deque()

    def client(self):
        if self._client is None:
            if not self.environ.get("ANTHROPIC_API_KEY"):
                raise Refused("Live runs are not set up on this copy: the host has no API key")
            import anthropic
            self._client = anthropic.Anthropic(max_retries=2, timeout=45.0)
        return self._client

    def trial(self, family_id):
        """The bundle of one trial with its SAP index, built once for each instance."""
        with self.lock:
            if family_id not in self._trials:
                name = "".join(character if character.isalnum() or character in "._-" else "_" for character in family_id)
                path = self.root / BUNDLES / f"{name}.json"
                if not name or not path.is_file():
                    raise Refused("This trial has no live runs on this copy")
                bundle = json.loads(path.read_text(encoding="utf-8"))
                if bundle["family"]["family_id"] != family_id:
                    raise Refused("This trial has no live runs on this copy")
                bundle["index"] = SapIndex(bundle["family"]["sap"], [tuple(page) for page in bundle["pages"]])
                bundle["by_id"] = {component["component_id"]: component for component in bundle["components"]}
                bundle["shells"] = {shell["document_id"]: shell for shell in bundle["family"]["shells"]}
                bundle["passages"] = {passage["passage_id"]: passage for passage in bundle["index"].passages}
                self._trials[family_id] = bundle
            if self._rules is None:
                self._rules = load_conventions()
            return self._trials[family_id]

    def passage(self, bundle, given):
        """A passage the page sent, taken only when it is this SAP's own text.

        A passage of the index is taken by its ID, and the function's copy of it is used. A span that code cut
        from a page around a quotation must be a stretch of that page's text. Anything else is refused.
        """
        if not isinstance(given, dict) or not isinstance(given.get("passage_id"), str) or not isinstance(given.get("text"), str):
            raise Refused("A passage is not in the form a run file gives it")
        text, sap = " ".join(given["text"].split()), bundle["index"].sap
        own = bundle["passages"].get(given["passage_id"])
        if own is not None:
            if " ".join(own["text"].split()) != text:
                raise Refused("A passage does not match the SAP text of this copy")
            return own
        page = given.get("page")
        if not isinstance(page, int) or isinstance(page, bool) or page not in sap.text or not text or text not in sap.text[page] \
                or not MAPPING_ID.fullmatch(given["passage_id"]):
            raise Refused("A passage is not part of the SAP of this copy")
        return {"passage_id": given["passage_id"], "page": page, "pdf_page": sap.pdf_page[page], "section": None, "text": text,
                "extraction": sap.method[page], "score": 0.0}

    def proposal(self, bundle, given):
        """A run entry rebuilt from the proposal the page sent, keeping only what can be verified here."""
        if not isinstance(given, dict):
            raise Refused("A proposal is missing")
        component = bundle["by_id"].get(given.get("component_id"))
        mapping_id, assessment, candidates = given.get("mapping_id"), given.get("assessment"), given.get("candidates")
        if component is None or not isinstance(mapping_id, str) or not MAPPING_ID.fullmatch(mapping_id) \
                or not isinstance(assessment, dict) or not isinstance(candidates, list) or len(candidates) > 200:
            raise Refused("A proposal is not for a component of this copy")
        index, shell = bundle["index"], bundle["shells"][component["shell_id"]]
        retrieval = {"component_id": component["component_id"], "sap_id": index.sap_id, "sap_version": index.version,
                     "shell_id": component["shell_id"], "constructed_shell": shell["authenticity"] == "constructed",
                     "candidates": [self.passage(bundle, passage) for passage in candidates]}
        try:
            checked = assessment_for(retrieval, self.decision(assessment), self._rules)
        except (ValueError, KeyError, TypeError) as problem:
            raise Refused(f"A proposal does not hold: {problem}") from None
        return {"component": component, "retrieval": retrieval,
                "mapping": {"record_type": "mapping", "mapping_id": mapping_id, "component_id": component["component_id"],
                            "sap_id": index.sap_id, "sap_version": index.version, "assessment": checked}}

    @staticmethod
    def decision(assessment):
        """An assessment as a decision: the passage and the words of each quotation, and nothing derived from them."""
        if not isinstance(assessment, dict) or not isinstance(assessment.get("evidence", []), list):
            raise ValueError("Expected an assessment")
        evidence = [{"passage_id": item.get("passage_id"), "quote": item.get("quote")} if isinstance(item, dict) else item
                    for item in assessment.get("evidence", [])]
        return {"status": assessment.get("status"), "rationale": assessment.get("rationale"), "evidence": evidence,
                "open_questions": assessment.get("open_questions", []), "convention_ids": assessment.get("convention_ids", [])}

    def store(self, bundle, entries, passages=()):
        """The local demo's review rules over these proposals. It reads no file and nothing is written through it."""
        index = bundle["index"]
        store = ReviewStore(Path(os.devnull) / "reviews.jsonl", entries, conventions=self._rules,
                            saps=[(index.sap_id, index.version)])
        store.add_passages(self.passage(bundle, passage) for passage in passages)
        return store

    def review(self, family_id, body):
        """Check one decision on one proposal and return the review record. Nothing is kept."""
        bundle = self.trial(family_id)
        entry = self.proposal(bundle, body.get("proposal"))
        extra = body.get("passages") or []
        if not isinstance(extra, list) or len(extra) > 50:
            raise Refused("Too many passages")
        note = body.get("note")
        if not (note is None or isinstance(note, str)) or not isinstance(body.get("action"), str):
            raise Refused("action and note must be text")
        try:
            record = self.store(bundle, [entry], extra).build(entry["mapping"]["mapping_id"], body["action"],
                                                             body.get("correction"), note)
        except (ValueError, KeyError, TypeError) as problem:
            raise Refused(str(problem) or "Invalid review") from None
        return {"review": record}

    def export(self, family_id, body):
        """The traceability matrix for the proposals and decisions the page holds. Returns (text, kind)."""
        bundle = self.trial(family_id)
        items, kind = body.get("items"), body.get("kind", "csv")
        if not isinstance(items, list) or not 0 < len(items) <= MAX_ITEMS or kind not in ("csv", "json"):
            raise Refused("Send the proposals to export, and csv or json")
        entries, reviews = [], {}
        for item in items:
            if not isinstance(item, dict):
                raise Refused("A proposal is missing")
            entry = self.proposal(bundle, item.get("proposal"))
            mapping_id = entry["mapping"]["mapping_id"]
            if any(mapping_id == other["mapping"]["mapping_id"] for other in entries):
                raise Refused("A proposal appears twice")
            entries.append(entry)
            review = item.get("review")
            if review is None:
                continue
            if not isinstance(review, dict):
                raise Refused("A decision is not in the form the review gives it")
            correction = self.decision(review["corrected_assessment"]) if review.get("action") == "correct" else None
            try:
                reviews[mapping_id] = self.store(bundle, [entry], item.get("passages") or []).build(
                    mapping_id, review.get("action"), correction, review.get("note"))
            except (ValueError, KeyError, TypeError) as problem:
                raise Refused(f"A decision does not hold: {problem}") from None
        return (matrix_csv if kind == "csv" else matrix_json)(entries, reviews), kind

    def locate(self, bundle, assessment):
        """Where each quotation of the answer sits on its SAP page, keyed as the page keys them."""
        located = {}
        for item in assessment["evidence"]:
            page, key = str(item["page"]), f"{item['page']}|{item['quote']}"
            if key in located or page not in bundle["characters"]:
                continue
            width, height = bundle["sizes"][page]
            located[key] = [[x0 / width, top / height, x1 / width, bottom / height]
                            for x0, top, x1, bottom in quote_boxes(bundle["characters"][page], item["quote"])]
        return located

    def run(self, family_id, component_id, on_event=None):
        """Trace one component now. Returns what the page needs to show the result. Raises Refused when it may not start."""
        if str(self.environ.get("LIVE_RUNS", "")).strip().lower() == "off":
            raise Refused("Live runs are switched off on this copy")
        bundle = self.trial(family_id)
        component = bundle["by_id"].get(component_id)
        if component is None:
            raise Refused("Unknown component")
        client = self.client()
        if not self.running.acquire(blocking=False):
            raise Refused("Another live run is in progress on this copy. Try again in a few seconds")
        try:
            now = time.monotonic()
            while self.started and now - self.started[0] > 3600:
                self.started.popleft()
            if len(self.started) >= self.runs_per_hour:
                raise Refused("This copy has reached its limit of live runs for the hour")
            if self.spend.exhausted():
                raise Refused("This copy has reached its spending limit for live runs")
            self.started.append(now)
            one = budget.Budget(self.model, self.max_usd_per_run)

            def count(usage, served_model=None):
                one.add(usage, served_model)
                self.spend.add(usage, served_model)

            def check():
                one.check()
                self.spend.check()

            began = time.monotonic()
            try:
                entry = live_entry(component, bundle["shells"][component["shell_id"]], bundle["index"], self._rules, client,
                                   self.model, self.effort, on_event=on_event, on_usage=count, before_call=check)
            except budget.CapReached:
                raise Refused("The spending limit for one live run was reached, so the run was stopped before its "
                              "next model call") from None
            return {"agent": system_view(entry, "agent"), "located": self.locate(bundle, entry["mapping"]["assessment"]),
                    "run": {"seconds": round(time.monotonic() - began, 2), "estimated_usd": one.report()["estimated_usd"],
                            "ran_at": entry["run_settings"]["ran_at"], "model": self.model, "effort": self.effort}}
        finally:
            self.running.release()


def event(kind, payload):
    return f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")


def make_app(root, client=None, **settings):
    """The function as an ASGI application. `root` is the folder holding data/live, benchmark, and schemas."""
    hosted = Hosted(root, client, **settings)

    async def reply(send, status, payload):
        body = json.dumps(payload).encode("utf-8")
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json; charset=utf-8"), (b"cache-control", b"no-store"),
            (b"content-length", str(len(body)).encode("ascii"))]})
        await send({"type": "http.response.body", "body": body})

    async def decide(scope, receive, send, headers, action):
        """A review decision to check, or a matrix to write. Both are JSON in, and neither calls the model."""
        if headers.get("content-type", "").split(";")[0].strip() != "application/json":
            return await reply(send, 400, {"error": "Send JSON"})
        data = b""
        while True:
            message = await receive()
            data += message.get("body", b"")
            if len(data) > MAX_BODY:
                return await reply(send, 413, {"error": "The request is too large"})
            if not message.get("more_body"):
                break
        try:
            body = json.loads(data)
            if not isinstance(body, dict) or not isinstance(body.get("family"), str):
                raise ValueError("Unknown request")
            if action == "review":
                return await reply(send, 200, hosted.review(body["family"], body))
            text, kind = hosted.export(body["family"], body)
        except Refused as refusal:
            return await reply(send, 400, {"error": str(refusal)[:500]})
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as problem:
            return await reply(send, 400, {"error": (str(problem) or "Invalid request")[:500]})
        payload = text.encode("utf-8")
        await send({"type": "http.response.start", "status": 200, "headers": [
            (b"content-type", b"text/csv; charset=utf-8" if kind == "csv" else b"application/json; charset=utf-8"),
            (b"cache-control", b"no-store"), (b"content-length", str(len(payload)).encode("ascii"))]})
        await send({"type": "http.response.body", "body": payload})

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        if scope["type"] != "http":
            return
        headers = {name.decode("latin-1").lower(): value.decode("latin-1") for name, value in scope.get("headers", [])}
        query = {key: values[0] for key, values in parse_qs(scope.get("query_string", b"").decode("utf-8", "replace")).items()}
        # A browser says where a request comes from. Another site's page may not use this copy from a visitor's browser.
        if headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
            return await reply(send, 403, {"error": "A live run must be started from the demo page"})
        if scope.get("method") == "POST" and query.get("do") in ("review", "export"):
            return await decide(scope, receive, send, headers, query["do"])
        if scope.get("method") != "GET":
            return await reply(send, 405, {"error": "Use GET"})
        family_id, component_id = query.get("family", ""), query.get("component", "")
        await send({"type": "http.response.start", "status": 200, "headers": [
            (b"content-type", b"text/event-stream; charset=utf-8"), (b"cache-control", b"no-store, no-transform"),
            (b"x-accel-buffering", b"no"), (b"x-robots-tag", b"noindex, nofollow")]})
        loop, queue = asyncio.get_running_loop(), asyncio.Queue()

        def put(kind, payload=None):
            loop.call_soon_threadsafe(queue.put_nowait, (kind, payload))

        def work():
            try:
                put("done", hosted.run(family_id, component_id, lambda step: put("step", step)))
            except Refused as refusal:
                put("failed", {"error": str(refusal)})
            except Exception as exc:  # the stream is open, so the error travels in it. No detail of the host is sent.
                put("failed", {"error": f"The run failed: {type(exc).__name__}"})
            put(None)

        threading.Thread(target=work, daemon=True).start()
        while True:
            try:
                kind, payload = await asyncio.wait_for(queue.get(), timeout=4.0)
            except asyncio.TimeoutError:
                # A comment line while the model is working, so the connection is not taken for idle.
                await send({"type": "http.response.body", "body": b": working\n\n", "more_body": True})
                continue
            if kind is None:
                break
            await send({"type": "http.response.body", "body": event(kind, payload), "more_body": True})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    return app
