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
- Anyone who can reach the function can start a run, and each run spends money. Three soft limits
  apply: the estimated cost of one run, the estimated spend of one running server instance, and the
  number of runs an instance starts in an hour. They are kept in the memory of one instance. A
  serverless host runs several instances and replaces them often, so these limits bound a burst and
  nothing more. They are not a spending protection.
- The protections that hold are outside this code or switched on by the host. A spending limit set
  on the API key at the provider is the only firm bound on spend. LIVE_PASSCODE in the host's
  environment makes every request that calls the model or reads an upload ask for that passcode.
  The passcode is taken from the X-Live-Passcode header only. One written in the address is ignored,
  so it cannot end up in a host's request log. LIVE_RUNS=off turns live runs off without a new export.
- A request must say it comes from this copy's own page (Sec-Fetch-Site: same-origin). That keeps
  another site's page from using a visitor's browser. A program that writes its own headers passes
  it, so it protects no spending.
- One run at a time for each instance. When the visitor's connection closes, the run stops before its
  next model call.
- A run has a time budget shorter than the time the host gives the function, and each model call is
  given what is left of it. So a slow answer ends the run with a message. The host never cuts the
  stream in the middle.

The same function checks review decisions and writes the traceability matrix, and keeps neither:

    POST /api/run?do=review    one decision on one proposal, checked as the local demo checks it
    POST /api/run?do=export    the matrix, as CSV or JSON, for the proposals and decisions the page holds

The page sends the proposal with the decision, because the function holds no state. So the function
rebuilds every proposal from what it can verify. The component is its own copy. A passage is taken only
when it is this SAP's own text. Each quotation must be whole words of its passage, as in a run file.
A decision is then built by the same code that builds one in the local demo, so a correction that the
local demo refuses is refused here with the same message. What the function cannot check is who wrote a
proposal's status and rationale: it keeps no record of its own runs, so the matrix shows the proposal the
page sent.

A visitor can also bring a SAP of their own:

    POST /api/run?do=read      the file itself, a PDF with a text layer or plain text. The reply is its
                               pages as text and the passages they are cut into
    POST /api/run?do=trace     those pages and one shell label the visitor wrote. The reply is the same
                               stream of steps as a run on an exported trial

The function keeps no file and no text. The page holds the pages and sends them with every request,
so a review or an export on an uploaded SAP carries them too. PDF text comes from pypdf, with local OCR on sparse
pages. Only selected graphical shell pages accompany the model request as images. SAP quotations
are shown in the passage text. The model provider receives the text with each request, caches a SAP for
a short time, and keeps requests under its own terms.

A page of an uploaded SAP that gave no text is left out, and its number travels with the pages. On such
a SAP an answer that says a label was not found does not show the label is absent, because the unread
page could hold it. The run's reply and the exported matrix say so.

An upload is text of the visitor's choosing sent to the model on the host's key, and one run on a long
SAP costs far more than one on the fictional trial. The limits above apply, with a higher limit for one
run. LIVE_UPLOADS=off in the host's environment turns uploads off and leaves the other live runs on.

The page keeps live results and decisions only until it is reloaded. Nothing a visitor does is saved
on the host.
"""

import asyncio
import csv
import hashlib
import hmac
import io
import json
import logging
import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs

from jsonschema import Draft202012Validator

from traceability import budget, shell_upload, upload_documents
from traceability.agent import SapIndex, trace_component
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.mapping import assessment_for
from traceability.pages import quote_boxes
from traceability.retrieval import extract_pages
from traceability.review import (MATRIX_COLUMNS, ReviewStore, csv_cell, load_conventions, load_schema, matrix_csv,
                                 matrix_json, matrix_rows, resolve)

MAX_USD_PER_RUN = 0.75
MAX_USD_PER_INSTANCE = 6.0
RUNS_PER_HOUR = 40
BUNDLES = "data/live"
MAX_USD_PER_UPLOAD_RUN = 1.50
MAX_USD_PER_SHELL = 0.75
# Reading a shell is one short listing task, so it is asked for at low effort to answer inside the time a run has.
SHELL_EFFORT = "low"
# The host stops the function after FUNCTION_SECONDS: the export writes that number into the host's settings.
# A run plans to end before then, so its stream always closes with a result or a reason.
FUNCTION_SECONDS = 60
RUN_SECONDS = FUNCTION_SECONDS - 10
MIN_CALL_SECONDS = 5
PAGE_CHARACTERS = 3000
BUSY = ("RateLimitError", "InternalServerError", "OverloadedError", "APIStatusError", "ServiceUnavailableError")
SLOW = ("APITimeoutError", "APIConnectionError")
# What the provider's refusal says when no more may be spent on the key: the spending limit its owner set on the
# organization or the workspace is reached, the monthly cap of its usage tier is, or its prepaid credit has run out.
SPENT = ("API usage limits", "enforced_spend_limit_reached", "credit balance is too low")
MAX_BODY = 1_500_000
MAX_ITEMS = 300
# An uploaded SAP: the file, its pages, and its text. A serverless host takes a request of 4.5 MB at most.
MAX_UPLOAD = 4_400_000
MAX_SAP_PAGES = 300
MAX_SAP_CHARACTERS = 450_000
OUTPUT_TYPES = ("table", "figure", "listing")
UPLOADED_SAP = {"document_id": "UPLOADED-SAP", "version": "as uploaded"}
# Extracting the text of a PDF has this long. The host stops the function at FUNCTION_SECONDS with no message.
PDF_SECONDS = 20
ABSENT = "not_found_in_supplied_sap"
# The two columns a matrix gets, after its own, when pages of the uploaded SAP were not read.
UNREAD_COLUMNS = ("unread_sap_pages", "absence_not_established")
MAPPING_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:\-]{0,199}")
SHOWN = ("model", "effort", "code_commit", "source", "ran_at", "retrieval", "reranker", "pool_size")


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


class OutOfTime(Exception):
    """The run's time budget does not leave room for another model call."""


def spent(problem):
    """Whether the provider refused a call because no more may be spent on the key."""
    said = f"{problem} {getattr(problem, 'body', '')}"
    return any(mark in said for mark in SPENT)


class Timed:
    """A model client for one run. Each call gets what is left of the run's time, and none starts with too little left.

    There is one more try after an answer that says the model is busy, when enough time is left for it,
    and none after one that says the key's spending limit is reached.
    The client itself never retries, so the time a run can take is the run's budget and no more.
    """

    def __init__(self, client, seconds, clock=time.monotonic):
        self.client, self.clock, self.ends = client, clock, clock() + seconds
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def left(self):
        return self.ends - self.clock()

    def create(self, **arguments):
        for attempt in (1, 2):
            if self.left() < MIN_CALL_SECONDS:
                raise OutOfTime()
            try:
                return self.client.beta.messages.create(**arguments, timeout=self.left())
            except Exception as problem:
                if attempt == 2 or spent(problem) or type(problem).__name__ not in BUSY or self.left() < 3 * MIN_CALL_SECONDS:
                    raise
        raise OutOfTime()


SHELL_LIMITS = ("shell", shell_upload.MAX_SHELL_PAGES, shell_upload.MAX_SHELL_CHARACTERS)


def text_pages(text, first=None, last=None, limits=None):
    """A plain text file as numbered pages: cut at form feeds, or else at the first line break after about 3,000 characters.

    The text is walked once. Only the pages in the range asked for are kept, and the walk stops when there
    are more of them than a SAP may have or more text than one may hold. So a file of a million short lines,
    or of a million form feeds, costs no more than its length.
    """
    what, most_pages, most_characters = limits or ("SAP", MAX_SAP_PAGES, MAX_SAP_CHARACTERS)
    kept, total, number, start, size = {}, 0, 0, 0, len(text)
    feeds = "\f" in text
    while True:
        end = text.find("\f", start) if feeds else text.find("\n", start + PAGE_CHARACTERS - 1)
        number += 1
        if last is not None and number > last:
            break
        if number >= (first or 1):
            if len(kept) >= most_pages:
                raise Refused(f"More than {most_pages} pages. Give the first and last page of the {what}")
            kept[number] = text[start:size if end == -1 else end]
            total += len(kept[number])
            if total > most_characters:
                raise Refused(f"The {what} text is longer than {most_characters:,} characters. Give the first and last page of the {what}")
        if end == -1:
            break
        start = end + 1
    return kept


def page_digests(pages):
    """Detect a separately extracted shell page also included in the uploaded SAP."""
    result = {}
    for number, _, text, _ in pages:
        for layer in text.split("\f"):
            normalized = "".join(layer.casefold().split())
            if normalized:
                result[hashlib.sha256(normalized.encode()).hexdigest()] = number
    return result


def unread_note(unread):
    """What to say about an answer of "not found" on a SAP with pages that were not read."""
    pages = ", ".join(map(str, unread))
    return (f"SAP page{'' if len(unread) == 1 else 's'} {pages} could not be read, so this answer does not show "
            "that the label is absent from the SAP. Check the unread pages before accepting it")


def read_upload(data, first=None, last=None, limits=None, *, images=None, clock=time.monotonic):
    """An uploaded SAP, or shell, as pages of text. Returns the pages and the numbers of the pages that had no text.

    A PDF keeps its page numbers, so `first` and `last` pick a range of the file and the citations name
    the pages the reader sees. Plain text is cut at form feeds, or else into pages of about 3,000 characters.
    """
    what, most_pages, most_characters = limits or ("SAP", MAX_SAP_PAGES, MAX_SAP_CHARACTERS)
    if not data:
        raise Refused("The file is empty")
    if first and last and first > last:
        raise Refused("The first page must come before or equal the last page")
    ocr = set()
    if data[:5] == b"%PDF-":
        try:
            import pypdf
        except ImportError:
            raise Refused(f"This copy cannot read a PDF. Upload the {what} as a plain text file") from None
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        try:
            reader = pypdf.PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise Refused("The PDF is protected by a password")
            count = len(reader.pages)
        except Refused:
            raise
        except Exception:
            raise Refused("The file could not be read as a PDF") from None
        if (first or 1) > count or (last or 1) > count:
            raise Refused(f"Choose pages within this {count}-page PDF")
        texts, total, began = {}, 0, clock()
        for number in range(max(1, first or 1), min(last or count, count) + 1):
            if len(texts) >= most_pages:
                raise Refused(f"More than {most_pages} pages. Give the first and last page of the {what}")
            if clock() - began > PDF_SECONDS:  # checked between pages: one slow page is not cut short
                raise Refused("Reading the PDF took too long. Select fewer pages")
            try:
                texts[number] = reader.pages[number - 1].extract_text() or ""
            except Exception:
                texts[number] = ""
            total += len(texts[number])
            if total > most_characters:  # stop reading as soon as the document is too long to take
                raise Refused(f"The {what} text is longer than {most_characters:,} characters. Give the first and last page of the {what}")
        try:
            ocr = upload_documents.recognize(data, texts, images)
        except ValueError as error:
            raise Refused(str(error)) from None
        except Exception:
            raise Refused("Could not read the scanned pages. Upload a searchable PDF or plain text") from None
        if sum(map(len, texts.values())) > most_characters:
            raise Refused(f"The {what} text is longer than {most_characters:,} characters after OCR. Select fewer pages")
    elif data.startswith(b"PK\x03\x04") and what == "shell":
        try:
            text = upload_documents.docx_text(data)
        except Exception:
            raise Refused("Cannot read this DOCX. Save it as a PDF or plain text") from None
        texts = text_pages(text, first, last, limits)
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            if data.startswith(b"PK\x03\x04"):
                raise Refused("A Word file is taken only for the shell. Upload the SAP as a PDF or a plain text file") from None
            raise Refused("Upload a PDF or a plain text file") from None
        texts = text_pages(text, first, last, limits)
    pages = [[number, number, text, "ocr" if number in ocr else "pdf_text"]
             for number, text in texts.items() if text.strip() or (images and number in images)]
    if not pages:
        raise Refused(f"No text could be read from these pages. A scanned {what} has to be recognized first")
    return pages, [number for number, text in texts.items() if not text.strip()]


class Hosted:
    """The trials of one hosted copy, ready to be traced, and the limits on doing so."""

    def __init__(self, root, client=None, *, model=None, effort="medium", max_usd_per_run=MAX_USD_PER_RUN,
                 max_usd_per_instance=MAX_USD_PER_INSTANCE, runs_per_hour=RUNS_PER_HOUR,
                 max_usd_per_upload_run=MAX_USD_PER_UPLOAD_RUN, run_seconds=RUN_SECONDS, environ=None, hybrid=False):
        self.root, self.environ = Path(root), os.environ if environ is None else environ
        self.model = model or self.environ.get("TRACEABILITY_MODEL") or DEFAULT_MODEL
        self.effort, self.max_usd_per_run, self.runs_per_hour = effort, max_usd_per_run, runs_per_hour
        self.max_usd_per_upload_run, self._component, self.run_seconds = max_usd_per_upload_run, None, run_seconds
        from traceability.hybrid_budget import HybridBudget
        self.hybrid = hybrid
        self.spend = (HybridBudget if hybrid else budget.Budget)(self.model, max_usd_per_instance)
        self._client, self._trials, self._rules = client, {}, None
        self.running, self.lock, self.started = threading.Lock(), threading.Lock(), deque()

    def client(self):
        if self._client is None:
            if not self.environ.get("ANTHROPIC_API_KEY"):
                raise Refused("Live runs are not set up on this copy: the host has no API key")
            import anthropic
            # No retries by the client, and no call longer than a run: the run's own budget decides (see Timed).
            self._client = anthropic.Anthropic(max_retries=0, timeout=float(self.run_seconds))
        return self._client

    def admitted(self, given):
        """Whether a request may call the model or read an upload: always, unless the host set a passcode."""
        wanted = str(self.environ.get("LIVE_PASSCODE", "")).strip()
        return not wanted or hmac.compare_digest(str(given or "").encode("utf-8"), wanted.encode("utf-8"))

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
            self.rules()
            return self._trials[family_id]

    def rules(self):
        if self._rules is None:
            self._rules = load_conventions()
        return self._rules

    def uploads_on(self):
        if str(self.environ.get("LIVE_UPLOADS", "")).strip().lower() == "off":
            raise Refused("Uploads are switched off on this copy")

    def read(self, data, first=None, last=None):
        """Read an uploaded SAP. The reply is what the page keeps and sends back with every later request."""
        self.uploads_on()
        pages, unread = read_upload(data, first, last)
        bundle = self.uploaded({"pages": pages, "unread_pages": unread})
        index = bundle["index"]
        return {"sap": {"pages": pages, "unread_pages": bundle["unread_pages"]}, "unread_pages": unread,
                "digests": page_digests(pages),
                "ocr_pages": [p[0] for p in pages if p[3] == "ocr"],
                "characters": sum(len(page[2]) for page in pages),
                "context": "retrieved" if self.hybrid else index.context_for("auto"), "conventions": self.rules(),
                "passages": [{key: passage[key] for key in ("passage_id", "page", "section", "text", "extraction")}
                             for passage in index.passages]}

    def uploaded(self, sap):
        """A SAP the page holds, as a trial of this request only: its text, indexed, and nothing kept afterwards.

        The pages that were not read come with it. A page number missing between the first and the last
        page counts as unread as well, so leaving the list out does not hide a gap.
        """
        self.uploads_on()
        pages = sap.get("pages") if isinstance(sap, dict) else None
        if not isinstance(pages, list) or not 0 < len(pages) <= MAX_SAP_PAGES:
            raise Refused("The uploaded SAP is missing or has too many pages")
        for page in pages:
            if not (isinstance(page, list) and len(page) == 4 and all(isinstance(page[at], int) and not isinstance(page[at], bool)
                                                                    and page[at] > 0 for at in (0, 1))
                    and isinstance(page[2], str) and page[3] in ("pdf_text", "ocr")):
                raise Refused("The uploaded SAP is not in the form this copy gave it")
        if len({page[0] for page in pages}) != len(pages) or sum(len(page[2]) for page in pages) > MAX_SAP_CHARACTERS:
            raise Refused("The uploaded SAP is too long or repeats a page")
        numbers, unread = {page[0] for page in pages}, sap.get("unread_pages", [])
        if max(numbers) - min(numbers) >= MAX_SAP_PAGES:  # one reading spans 300 pages at most
            raise Refused("The uploaded SAP is not in the form this copy gave it")
        if not isinstance(unread, list) or len(unread) > MAX_SAP_PAGES or len(set(map(repr, unread))) != len(unread) or not all(
                isinstance(number, int) and not isinstance(number, bool) and number > 0 and number not in numbers for number in unread):
            raise Refused("The unread pages of the uploaded SAP are not in the form this copy gave them")
        unread = sorted({*unread, *(set(range(min(numbers), max(numbers))) - numbers)})
        try:
            index = SapIndex(UPLOADED_SAP, [tuple(page) for page in pages])
        except ValueError as problem:
            raise Refused(str(problem)) from None
        self.rules()
        return {"uploaded": True, "family": {"family_id": "UPLOAD", "sap": UPLOADED_SAP, "shells": []}, "index": index,
                "by_id": {}, "shells": {}, "characters": {}, "sizes": {}, "unread_pages": unread,
                "passages": {passage["passage_id"]: passage for passage in index.passages}}

    def component(self, given):
        """A shell component a visitor wrote, taken only in the form the schema gives a component."""
        if self._component is None:
            schema = load_schema()
            self._component = Draft202012Validator({"$ref": "#/$defs/component", "$defs": schema["$defs"]})
        error = next(self._component.iter_errors(given), None)
        if error is not None:
            raise Refused(f"A shell label is not in the form of a component: {error.message[:200]}")
        if len(given["label"]) > 600 or len(json.dumps(given)) > 6000:
            raise Refused("A shell label is too long")
        return given

    def source(self, body):
        """The trial a request is about: the SAP it carries, or else a trial of this copy by its ID."""
        if "sap" in body:
            return self.uploaded(body["sap"])
        if not isinstance(body.get("family"), str):
            raise Refused("Unknown request")
        return self.trial(body["family"])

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
        component = self.component(given.get("component")) if bundle.get("uploaded") else bundle["by_id"].get(given.get("component_id"))
        mapping_id, assessment, candidates = given.get("mapping_id"), given.get("assessment"), given.get("candidates")
        if component is None or not isinstance(mapping_id, str) or not MAPPING_ID.fullmatch(mapping_id) \
                or not isinstance(assessment, dict) or not isinstance(candidates, list) or len(candidates) > 200:
            raise Refused("A proposal is not for a component of this copy")
        index, shell = bundle["index"], bundle["shells"].get(component["shell_id"], {"authenticity": "authentic"})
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

    def review(self, body):
        """Check one decision on one proposal and return the review record. Nothing is kept."""
        bundle = self.source(body)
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

    def export(self, body):
        """The traceability matrix for the proposals and decisions the page holds. Returns (text, kind)."""
        bundle = self.source(body)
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
            if any(entry["component"]["component_id"] == other["component"]["component_id"] for other in entries):
                raise Refused("A component appears twice")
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
        unread = bundle.get("unread_pages")
        if not unread:
            return (matrix_csv if kind == "csv" else matrix_json)(entries, reviews), kind
        # Pages of the uploaded SAP were not read: each row names them, and marks an answer of "not found".
        doubt = {}
        for entry in entries:
            _, standing, _ = resolve(entry, reviews.get(entry["mapping"]["mapping_id"]))
            doubt[entry["component"]["component_id"]] = ABSENT in (standing["status"], entry["mapping"]["assessment"]["status"])
        if kind == "json":
            records = json.loads(matrix_json(entries, reviews))
            for record in records:
                record.update(zip(UNREAD_COLUMNS, (unread, doubt[record["component"]["component_id"]])))
            return json.dumps(records, ensure_ascii=False, indent=2) + "\n", kind
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[*MATRIX_COLUMNS, *UNREAD_COLUMNS], lineterminator="\n")
        writer.writeheader()
        for row in matrix_rows(entries, reviews):
            row.update(zip(UNREAD_COLUMNS, ("; ".join(map(str, unread)), "yes" if doubt[row["component_id"]] else "")))
            writer.writerow({name: csv_cell(value) for name, value in row.items()})
        return output.getvalue(), kind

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

    def run(self, family_id, component_id, on_event=None, stopped=None):
        """Trace one component now. Returns what the page needs to show the result. Raises Refused when it may not start."""
        if str(self.environ.get("LIVE_RUNS", "")).strip().lower() == "off":
            raise Refused("Live runs are switched off on this copy")
        bundle = self.trial(family_id)
        component = bundle["by_id"].get(component_id)
        if component is None:
            raise Refused("Unknown component")
        return self.guarded(bundle, component, bundle["shells"][component["shell_id"]], on_event, self.max_usd_per_run, stopped)

    def trace(self, body, on_event=None, stopped=None):
        """Trace one shell label a visitor wrote against the SAP they uploaded. The same run, on a SAP of this request."""
        if str(self.environ.get("LIVE_RUNS", "")).strip().lower() == "off":
            raise Refused("Live runs are switched off on this copy")
        bundle = self.uploaded(body.get("sap"))
        component = self.component(body.get("component"))
        if body.get("output_type") not in OUTPUT_TYPES:
            raise Refused("The output is a table, a figure, or a listing")
        shell = {"authenticity": "authentic", "type": body["output_type"]}
        return self.guarded(bundle, component, shell, on_event, self.max_usd_per_upload_run, stopped)

    def shell(self, data, first=None, last=None):
        """Read an uploaded shell file: the outputs in it and the labels on each, for the visitor to check and edit.

        One model call lists them and code keeps what the file's text says. It runs under the limits of a live run.
        """
        self.uploads_on()
        if str(self.environ.get("LIVE_RUNS", "")).strip().lower() == "off":
            raise Refused("Live runs are switched off on this copy, so a shell file cannot be read. Type the labels")
        images = {}
        began = time.monotonic()
        pages, unread = read_upload(data, first, last, SHELL_LIMITS, images=images)

        def work(client, count, check):
            try:
                client.ends -= time.monotonic() - began
                return shell_upload.read_shell(pages, client, self.model, SHELL_EFFORT, on_usage=count,
                                               before_call=check, images=images)
            except shell_upload.ShellUnread as problem:
                raise Refused(str(problem)) from None

        found, seconds, usd = self.limited(work, MAX_USD_PER_SHELL)
        if not found["outputs"]:
            raise Refused("No table, figure, or listing shell was found on these pages. Give the pages of the shell, or type the labels")
        return {**found, "pages": len(pages), "unread_pages": unread, "visual_pages": list(images),
                "digests": page_digests(pages),
                "ocr_pages": [p[0] for p in pages if p[3] == "ocr"],
                "run": {"seconds": seconds, "estimated_usd": usd, "model": self.model, "effort": SHELL_EFFORT}}

    def guarded(self, bundle, component, shell, on_event, max_usd, stopped=None):
        """One run under the limits of this instance. `stopped` is set when the visitor's connection has closed."""
        def work(client, count, check):
            index = bundle["index"]
            if not self.hybrid:
                return live_entry(component, shell, index, self._rules, client, self.model, self.effort,
                                  on_event=on_event, on_usage=count, before_call=check)

            from copy import copy
            from traceability import hosted_hybrid

            events = []

            def announce(step):
                events.append(step)
                if on_event:
                    on_event(step)

            initial, elapsed, size = hosted_hybrid.candidates(index, component, client, count, check, announce)
            # Keep the original keyword index available for agent lookups and reviewer searches.
            view = copy(index)
            view.context_for = lambda requested: "retrieved"
            view.first_candidates = lambda component, limit: initial[:limit]

            def relay(step):
                step["seconds"] = round(step["seconds"] + elapsed, 2)
                if step["type"] == "started":
                    step["hybrid"] = True
                if on_event:
                    on_event(step)

            entry = live_entry(component, shell, view, self._rules, client, self.model, self.effort,
                               on_event=relay, on_usage=count, before_call=check)
            entry["agent"]["steps"][:0] = events
            entry["run_settings"].update(retrieval="BM25 + BGE-base INT8", pool_size=size,
                                         reranker=hosted_hybrid.MODEL if size > 1 else None)
            return entry

        entry, seconds, usd = self.limited(work, max_usd, stopped)
        reply = {"agent": system_view(entry, "agent"), "located": self.locate(bundle, entry["mapping"]["assessment"]),
                 "run": {"seconds": seconds, "estimated_usd": usd, "ran_at": entry["run_settings"]["ran_at"],
                         "model": self.model, "effort": self.effort}}
        unread = bundle.get("unread_pages")
        if unread and entry["mapping"]["assessment"]["status"] == ABSENT:
            # The agent read every page it was given. It was not given these, so "not found" is not "absent".
            reply.update(unread_pages=unread, review_flag=unread_note(unread))
        return reply

    def limited(self, work, max_usd, stopped=None):
        """Model work under the limits of this instance: one at a time, a number an hour, estimated spend, and time.

        `work` is given a client that keeps the time budget, and the two callbacks that count and check spend.
        Returns its result, the seconds it took, and its estimated cost.
        """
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
            one = type(self.spend)(self.model, max_usd)

            def count(usage, served_model=None):
                from traceability.hybrid_budget import RERANKER
                if self.hybrid and served_model == RERANKER:
                    one.add_rerank(usage, served_model)
                    self.spend.add_rerank(usage, served_model)
                    return
                one.add(usage, served_model)
                self.spend.add(usage, served_model)

            def check():
                if stopped is not None and stopped.is_set():
                    raise Refused("The connection closed, so the run was stopped before its next model call")
                one.check()
                self.spend.check()

            began = time.monotonic()
            try:
                result = work(Timed(client, self.run_seconds), count, check)
            except Refused:
                raise
            except budget.CapReached:
                raise Refused("The spending limit for one live run was reached, so the run was stopped before its "
                              "next model call") from None
            except OutOfTime:
                raise Refused(f"The run did not finish in the {self.run_seconds} seconds it is given, so it was stopped "
                              "before its next model call. Nothing was recorded. Try again, or try a shorter SAP") from None
            except Exception as problem:
                if spent(problem):
                    raise Refused("Live runs are paused: the spending limit on this copy's API key has been reached. "
                                  "Nothing was recorded") from None
                if type(problem).__name__ in SLOW:
                    raise Refused("The model did not answer in time. Nothing was recorded. Try again") from None
                if type(problem).__name__ in BUSY:
                    raise Refused("The model is busy right now. Nothing was recorded. Try again in a moment") from None
                raise
            return result, round(time.monotonic() - began, 2), one.report()["estimated_usd"]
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

    async def body_of(receive, limit):
        """The whole request body, or None when it is larger than the limit."""
        data = b""
        while True:
            message = await receive()
            data += message.get("body", b"")
            if len(data) > limit:
                return None
            if not message.get("more_body"):
                return data

    async def stream(send, work):
        """Server-sent events for one run: each step as it happens, then the result or the reason there is none."""
        await send({"type": "http.response.start", "status": 200, "headers": [
            (b"content-type", b"text/event-stream; charset=utf-8"), (b"cache-control", b"no-store, no-transform"),
            (b"x-accel-buffering", b"no"), (b"x-robots-tag", b"noindex, nofollow")]})
        loop, queue, stopped = asyncio.get_running_loop(), asyncio.Queue(), threading.Event()

        def put(kind, payload=None):
            try:
                loop.call_soon_threadsafe(queue.put_nowait, (kind, payload))
            except RuntimeError:  # the request is over and its loop is closed, so no one is listening
                pass

        def run():
            try:
                put("done", work(put, stopped))
            except Refused as refusal:
                put("failed", {"error": str(refusal)})
            except Exception as exc:  # the stream is open, so the error travels in it. No detail of the host is sent.
                put("failed", {"error": f"The run failed: {type(exc).__name__}"})
            put(None)

        threading.Thread(target=run, daemon=True).start()
        try:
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
        except BaseException:
            # The visitor has gone: sending failed or the host cancelled the request. A model call already
            # made is paid for and counted. No further one starts.
            stopped.set()
            raise

    async def read(receive, send, query, shell=False):
        """An uploaded SAP, or shell, to read. The body is the file itself."""
        data = await body_of(receive, MAX_UPLOAD)
        if data is None:
            return await reply(send, 413, {"error": f"The file is larger than {MAX_UPLOAD / 1e6:.1f} MB. Upload its pages alone, or as text"})
        try:
            def page(name):
                if name not in query:
                    return None
                if not re.fullmatch(r"[1-9][0-9]{0,6}", query[name]):
                    raise Refused("Page numbers must be positive integers")
                return int(query[name])

            pages = [page("first"), page("last")]
            if not shell and ("shell_first" in query or "shell_last" in query):
                start, end = page("shell_first"), page("shell_last")
                if not all([*pages, start, end]) or start > end or not (pages[1] < start or end < pages[0]):
                    raise Refused("Give separate, non-overlapping SAP and shell page ranges for a combined file")
            return await reply(send, 200, await asyncio.to_thread(hosted.shell if shell else hosted.read, data, *pages))
        except Refused as refusal:
            return await reply(send, 400, {"error": str(refusal)[:500]})

    async def decide(scope, receive, send, headers, action):
        """A review decision to check, a matrix to write, or a label to trace on an uploaded SAP. All are JSON in."""
        if headers.get("content-type", "").split(";")[0].strip() != "application/json":
            return await reply(send, 400, {"error": "Send JSON"})
        data = await body_of(receive, MAX_BODY)
        if data is None:
            return await reply(send, 413, {"error": "The request is too large"})
        try:
            body = json.loads(data)
            if not isinstance(body, dict):
                raise ValueError("Unknown request")
            if action == "trace":
                return await stream(send, lambda put, stopped: hosted.trace(body, lambda step: put("step", step), stopped))
            if action == "run":
                family_id, component_id = str(body.get("family", "")), str(body.get("component", ""))
                return await stream(send, lambda put, stopped: hosted.run(family_id, component_id, lambda step: put("step", step), stopped))
            if action == "review":
                return await reply(send, 200, hosted.review(body))
            text, kind = hosted.export(body)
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
        # A browser says where a request comes from, and only this copy's own page may use the function. This keeps
        # another site's page from using a visitor's browser. A program that writes its own headers passes it.
        if headers.get("sec-fetch-site") != "same-origin":
            return await reply(send, 403, {"error": "A live run must be started from the demo page"})
        method, action = scope.get("method"), query.get("do")
        spends = method == "GET" or action in ("read", "shell", "trace", "run")
        # The passcode comes in a header only. An address is kept in request logs and in history, so one there is ignored.
        if spends and not hosted.admitted(headers.get("x-live-passcode")):
            return await reply(send, 401, {"error": "This copy asks for a passcode before a live run or an upload", "passcode": True})
        if method == "POST" and action in ("read", "shell"):
            return await read(receive, send, query, shell=action == "shell")
        if method == "POST" and action in ("review", "export", "trace", "run"):
            return await decide(scope, receive, send, headers, action)
        if method != "GET":
            return await reply(send, 405, {"error": "Use GET"})
        family_id, component_id = query.get("family", ""), query.get("component", "")
        return await stream(send, lambda put, stopped: hosted.run(family_id, component_id, lambda step: put("step", step), stopped))

    return app
