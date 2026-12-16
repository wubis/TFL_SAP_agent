"""Write the demo as a folder of static files that any static host can serve, read-only.

    python3 -m traceability.demo_export --sources path/to/sap-pdfs --runs path/to/run-files --out site

The exported page shows what the local demo shows from saved runs: components, findings, the agent's
steps in replay, SAP page images with the cited words marked, the three systems side by side, search
over the SAP passages, and the Results view. A plain export cannot run the agent and it records no
review decisions, because a static host has no server behind it.

With --live a public copy can also run the agent. The export then adds one server function,
api/run.py, with the agent's code and the SAP text of the exported trials beside it, for a host that
runs Python functions (Vercel does). The function is traceability.demo_live, which says what it
refuses and what limits it keeps. The API key is never part of the export: set ANTHROPIC_API_KEY in
the host's environment. Anyone who can open the page can then start a run and spend from that key.

Everything in the folder is published once it is hosted: the full SAP text, every SAP page image,
the shell labels, and each system's answers. So the export has two kinds of copy and no way to turn
one into the other.

A public copy (--access public, the default) always holds the fictional demonstration trial in
data/demonstration/, which was written for this project and names no real trial. It holds a
development trial only when two things are on record for its SAP and for every one of its shells. The source manifest gives redistribution terms this script
recognises as open (a Creative Commons licence, the public domain, or a project-authored document).
And data/public-hosting-approvals.json names the document, with who approved hosting it and when. No
option overrides either condition. Today no development document is on that list.

A restricted copy (--access restricted) holds every development trial, whatever its terms. It is for
the team only, and the export enforces that at the host: it writes a middleware.js that Vercel runs
before every request, which asks for a user name and password and serves nothing without them. Set
SITE_USER and SITE_PASSWORD in the Vercel project. With either unset, every request is refused. Other
static hosts ignore that file, so on any other host you must set up access control yourself before
uploading. Turn on the host's own protection as well where the plan offers it.

Only development trials are ever exported. The Results view covers every development trial and names
the reference status of the components the agent gets wrong, so it is written only when no trial was
left out, and never with --no-results.

A copy that leaves a trial out gets the pooled scores in its place: how many support statuses each system
gets right over the whole development set, in each run. That summary names no trial and no component, and
holds no label, reference answer, or text of a document. It is left out with --no-results too.
"""

import argparse
import ast
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from traceability import demo_app, demo_live, upload_documents
from traceability.demo_app import STATIC, Workbench
from traceability.retrieval import ROOT
from traceability.review import matrix_csv, matrix_json

HEADERS = [{"key": "X-Robots-Tag", "value": "noindex, nofollow"}, {"key": "X-Frame-Options", "value": "DENY"},
           {"key": "X-Content-Type-Options", "value": "nosniff"}, {"key": "Referrer-Policy", "value": "no-referrer"}]
MARKER = ".traceability-export"
# Everything an export writes at the top of its folder. A re-export replaces these and touches nothing else.
OWN = ("index.html", "app.css", "app.js", "robots.txt", "vercel.json", "middleware.js", "package.json", "data", "pages",
       "api", "_function", "requirements.txt", MARKER)
# The folder of a live copy that holds what its function reads. The host is told to serve nothing from it.
LIVE = "_function"
FUNCTION = """\"\"\"Written by traceability.demo_export --live. Do not edit: a new export replaces it.

One live agent run for the hosted demo page. See traceability/demo_live.py beside it for what it does.
\"\"\"
import os
import sys

LIBRARY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_function")
sys.path.insert(0, LIBRARY)

from traceability.demo_live import make_app  # noqa: E402

app = make_app(LIBRARY)
"""
APPROVALS = ROOT / "data" / "public-hosting-approvals.json"
ACCESS = ("public", "restricted")
# Vercel runs this file before every request to a restricted copy. It imports nothing: the response that lets
# a request through is the one next() from @vercel/functions 3.12 returns, a header on an empty response.
MIDDLEWARE = """// Written by traceability.demo_export for a restricted copy. Do not edit: a new export replaces it.
// Vercel runs this before every request. It serves nothing without the user name and password set in the
// project's environment variables SITE_USER and SITE_PASSWORD. With either unset, every request is refused.

function same(given, expected) {
  // Compares every character whatever the result, so the time taken does not reveal where two values differ.
  const a = new TextEncoder().encode(given), b = new TextEncoder().encode(expected);
  let difference = a.length ^ b.length;
  for (let i = 0; i < b.length; i++) difference |= (a[i] ?? 0) ^ b[i];
  return difference === 0;
}

const plain = { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow" };

export default function middleware(request) {
  const user = process.env.SITE_USER, password = process.env.SITE_PASSWORD;
  if (!user || !password) {
    return new Response("This copy is restricted and no password is configured, so nothing is served.", { status: 503, headers: plain });
  }
  const header = request.headers.get("authorization") || "";
  if (header.startsWith("Basic ")) {
    let given = "";
    try { given = atob(header.slice(6)); } catch (error) { given = ""; }
    const at = given.indexOf(":");
    const userOk = at >= 0 && same(given.slice(0, at), user), passwordOk = at >= 0 && same(given.slice(at + 1), password);
    if (userOk && passwordOk) return new Response(null, { headers: { "x-middleware-next": "1" } });
  }
  return new Response("A user name and password are required.", {
    status: 401, headers: { ...plain, "WWW-Authenticate": 'Basic realm="Restricted copy", charset="UTF-8"' } });
}
"""
OPEN_TERMS = re.compile(r"^(cc0\b|cc[ -]by\b|creative commons\b|public domain\b|project-authored\b)", re.IGNORECASE)


def safe(name):
    """A file name for an identifier. The page applies the same rule."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def open_terms(record):
    """Whether a manifest record carries redistribution terms recognised as open. Anything else is unverified."""
    terms = record.get("redistribution")
    return isinstance(terms, str) and bool(OPEN_TERMS.match(terms.strip()))


def load_approvals(path=None):
    """Document IDs approved for public hosting. Each entry must say who approved it and when."""
    path = APPROVALS if path is None else Path(path)
    if not path.is_file():
        return set()
    entries = json.loads(path.read_text(encoding="utf-8")).get("approved", [])
    for entry in entries:
        if not all(isinstance(entry.get(key), str) and entry[key].strip() for key in ("document_id", "approved_by", "approved_on")):
            raise ValueError(f"{path.name}: every approval needs document_id, approved_by, and approved_on")
    return {entry["document_id"] for entry in entries}


def documents(trial):
    return [trial.sap, *trial.shells.values()]


def publishable(trial, approved):
    """A public copy publishes text from the SAP and from every shell, so each needs open terms and a recorded approval.

    The fictional demonstration trial needs no approval entry. It is loaded only from data/demonstration/,
    its file is checked against the checksum in its record, and its text is reviewed with the repository.
    """
    if trial.family.get("partition") == "demonstration":
        return all(open_terms(record) for record in documents(trial))
    return all(open_terms(record) and record.get("document_id") in approved for record in documents(trial))


def modules_of(entry_point):
    """Every module of the traceability package that `entry_point` imports, directly or through another module."""
    package, found, waiting = ROOT / "traceability", set(), [entry_point]
    while waiting:
        name = waiting.pop()
        if name in found:
            continue
        found.add(name)
        for node in ast.walk(ast.parse((package / f"{name}.py").read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "traceability":
                names = [node.module.split(".")[1]] if "." in node.module else [alias.name for alias in node.names]
            elif isinstance(node, ast.Import):
                names = [alias.name.split(".")[1] for alias in node.names if alias.name.startswith("traceability.")]
            else:
                continue
            waiting += [module for module in names if (package / f"{module}.py").is_file()]
    return sorted(found)


def pinned(*packages):
    """The repository's pinned versions of the packages the function needs."""
    lines = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    wanted = [line.strip() for line in lines if line.split("==")[0].strip() in packages]
    if len(wanted) != len(packages):
        raise ValueError("requirements.txt no longer pins every package the live function needs")
    hosted = [line.strip() for line in (ROOT / "requirements-hosted.txt").read_text(encoding="utf-8").splitlines()
              if line.strip() and not line.startswith("#")]
    return "\n".join([*wanted, *hosted]) + "\n"


def write_live(out, kept, hybrid=False):
    """The server function of a live copy, the code it imports, and the text it reads. No key and no PDF."""
    (out / "api").mkdir(parents=True, exist_ok=True)
    (out / "api" / "run.py").write_text(FUNCTION.replace("make_app(LIBRARY)", "make_app(LIBRARY, hybrid=True)")
                                       if hybrid else FUNCTION, encoding="utf-8")
    library = out / LIVE
    (library / "traceability").mkdir(parents=True, exist_ok=True)
    modules = modules_of("demo_live")
    for name in modules:
        shutil.copyfile(ROOT / "traceability" / f"{name}.py", library / "traceability" / f"{name}.py")
    for name in ("benchmark/display-conventions.json", "schemas/traceability.schema.json"):
        (library / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, library / name)
    for family_id, trial in kept.items():
        write_json(library / demo_live.BUNDLES / f"{safe(family_id)}.json", demo_live.bundle_for(trial))
    (out / "requirements.txt").write_text(pinned("anthropic", "jsonschema"), encoding="utf-8")
    if hybrid:
        with (out / "requirements.txt").open("a", encoding="utf-8") as handle:
            handle.write((ROOT / "requirements-hosted-hybrid.txt").read_text(encoding="utf-8"))
    # The English data for OCR, when this computer has it. The wheel installs it outside site-packages, and a host
    # that bundles only site-packages would leave it out. The function looks for this copy first.
    try:
        language = upload_documents.language_data() / upload_documents.LANGUAGE
    except RuntimeError:
        language = None
    if language is not None:
        (library / upload_documents.CARRIED.name).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(language, library / upload_documents.CARRIED.name / upload_documents.LANGUAGE)
    return modules, language is not None


def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def export(bench, out, *, access="public", page_images=True, approved=None, live=False, summary=True, hybrid=False):
    """Write the site and return what was written. `bench` should hold no review state: none is exported either way.

    `access` is "public" or "restricted". A public copy holds only trials whose every document has open
    terms and is in `approved` (by default the list in data/public-hosting-approvals.json). A restricted
    copy holds every trial and carries the middleware that asks for a password.

    The new copy is built beside `out` and moved into place only when it is complete, so a failure
    leaves an earlier export as it was. A folder that is not empty is accepted only when an earlier
    export left its marker there, and then only the export's own files are replaced. Anything else in
    the folder, such as .git or .vercel, is kept.
    """
    out = Path(out)
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise ValueError(f"{out} must be a real folder")
    if out.exists() and any(out.iterdir()) and not (out / MARKER).is_file():
        raise ValueError(f"{out} is not empty and is not an earlier export. Choose another folder")
    if access not in ACCESS:
        raise ValueError(f"access must be one of {', '.join(ACCESS)}")
    if hybrid and not live:
        raise ValueError("--hybrid requires --live")
    if live and access != "public":
        raise ValueError("Live runs are for a public copy. A restricted copy holds documents that must not be "
                         "sent anywhere on a visitor's request")
    approved = load_approvals() if approved is None else set(approved)
    kept = {family_id: trial for family_id, trial in bench.trials.items()
            if access == "restricted" or publishable(trial, approved)}
    left_out = sorted(bench.trials.keys() - kept.keys())
    if not kept:
        raise ValueError("No trial can be in a public copy. Each one has a SAP or a shell without open redistribution terms "
                         "in the manifest, or without an entry in data/public-hosting-approvals.json. Record the approval "
                         "there once a person has given it, or write a restricted copy with --access restricted")
    out.parent.mkdir(parents=True, exist_ok=True)
    build = Path(tempfile.mkdtemp(prefix=".export-", dir=out.parent))
    try:
        report = write_site(bench, build, kept, left_out, page_images, access, live, summary, hybrid)
        out.mkdir(exist_ok=True)
        for name in OWN:
            remove(out / name)
        for name in OWN:
            if (build / name).exists():
                os.replace(build / name, out / name)
    finally:
        shutil.rmtree(build, ignore_errors=True)
    return report


SUMMARY_SYSTEM = ("key", "label", "runs", "status", "anchors", "complete", "unverified", "status_range")
SUMMARY_COMPARISON = ("first", "second", "run_pairs", "difference_min", "difference_max", "difference_mean",
                      "run_pairs_where_first_leads", "sign_test_p")


def results_summary(results):
    """The pooled development scores, for a copy that leaves a trial out. None when there are no scores to give.

    Only counts over the whole development set are kept, field by field. No trial is named, and no component,
    label, reference answer, or text of a document is in it.
    """
    results = results or {}
    headline = [{key: system.get(key) for key in SUMMARY_SYSTEM} for system in results.get("headline") or []]
    if not any(system["status"] for system in headline):
        return None
    by_status = results.get("by_reference_status") or {}
    return {"scope": "summary", "generated_on": results.get("generated_on"), "components": results.get("components"),
            "trials": results.get("trials"), "headline": headline,
            "comparisons": [{key: item.get(key) for key in SUMMARY_COMPARISON} for item in results.get("comparisons") or []],
            "by_reference_status": {
                "statuses": [{"key": status.get("key"), "components": status.get("components")} for status in by_status.get("statuses") or []],
                "systems": [{"label": system.get("label"), "cells": system.get("cells")} for system in by_status.get("systems") or []]}}


def write_site(bench, out, kept, left_out, page_images, access="public", live=False, summary=True, hybrid=False):
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    page = page.replace('href="/static/app.css"', 'href="app.css"')
    page = page.replace('<script src="/static/app.js"></script>',
                        '<script>window.TRACEABILITY_STATIC = true;</script>\n<script src="app.js"></script>')
    page = page.replace("<head>", '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
    if "TRACEABILITY_STATIC" not in page or 'href="app.css"' not in page:
        raise ValueError("The demo page no longer has the lines the export rewrites")
    (out / "index.html").write_text(page, encoding="utf-8")
    for name in ("app.css", "app.js"):
        shutil.copyfile(STATIC / name, out / name)
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    host = {"cleanUrls": False, "headers": [{"source": "/(.*)", "headers": HEADERS}]}
    if live:
        # The host stops the function after the time a run is planned around. Nothing under the folder it reads is served.
        host["functions"] = {"api/run.py": {"maxDuration": demo_live.FUNCTION_SECONDS}}
        host["redirects"] = [{"source": f"/{LIVE}/(.*)", "destination": "/", "permanent": False}]
    write_json(out / "vercel.json", host)
    if access == "restricted":
        (out / "middleware.js").write_text(MIDDLEWARE, encoding="utf-8")
        write_json(out / "package.json", {"private": True, "type": "module"})

    # A reviewer session never exports scored results, including the fallback summaries.
    summary = summary and bench.reviewer is None
    overview = bench.overview()
    overview["trials"] = [{**item, "reviews": None} for item in overview["trials"] if item["family_id"] in kept]
    if left_out or overview["results"] is None:
        # The full results cover every trial, including the ones left out. A copy without them gets the pooled scores.
        recorded = json.loads(demo_app.RESULTS.read_text(encoding="utf-8")) if summary and demo_app.RESULTS.is_file() else None
        overview["results"] = results_summary(recorded)
    # Public fictional-only copies request summaries explicitly even though their local
    # workbench has no development results. --no-results disables both kinds of summary.
    overview["final_test"] = demo_app.final_test_summary() if (bench.show_results or summary) and bench.reviewer is None else None
    overview["access"] = access
    overview["live"] = {"enabled": bool(live), "hybrid": hybrid, "static": True, "model": bench.model, "effort": bench.effort,
                        "prices": bench.budget.rates, "estimated_usd": None,
                        "max_usd": demo_live.MAX_USD_PER_RUN if live else None, "exhausted": not live,
                        "uploads": bool(live), "upload_bytes": demo_live.MAX_UPLOAD if live else None}

    counts = {"trials": len(kept), "components": 0, "page_images": 0, "quotations_located": 0, "quotations_not_located": 0}
    for family_id, trial in kept.items():
        folder = out / "data" / safe(family_id)
        detail = trial.detail()
        for row in detail["rows"]:
            row["review"], row["reviewer_passages"] = None, []
        detail["summary"] = None
        if not page_images:
            for shell in detail["shells"].values():
                shell["has_image"] = False
        detail["page_images"] = page_images
        write_json(folder / "trial.json", detail)
        counts["components"] += len(detail["rows"])
        write_json(folder / "keyword.json", {component["component_id"]: trial.keyword_candidates(component)
                                             for component in trial.components})
        write_json(folder / "passages.json", [{key: passage[key] for key in ("passage_id", "page", "section", "text", "extraction")}
                                              for passage in trial.index.passages])
        located = {}
        if page_images:
            for row in detail["rows"]:  # only what the page shows: this trial's own components
                for system in row["systems"].values():
                    for item in system["assessment"]["evidence"]:
                        key = f"{item['page']}|{item['quote']}"
                        if key not in located:
                            try:
                                located[key] = trial.locate(item["page"], item["quote"])["boxes"]
                            except (ValueError, KeyError):
                                located[key] = []
        write_json(folder / "locate.json", located)
        counts["quotations_located"] += sum(bool(boxes) for boxes in located.values())
        counts["quotations_not_located"] += sum(not boxes for boxes in located.values())
        (folder / "matrix.csv").write_text(matrix_csv(trial.agent_entries(), {}), encoding="utf-8")
        (folder / "matrix.json").write_text(matrix_json(trial.agent_entries(), {}), encoding="utf-8")
        if page_images:
            images = out / "pages" / safe(family_id)
            images.mkdir(parents=True, exist_ok=True)
            for info in detail["sap_pages"]:
                (images / f"sap-{info['page']}.png").write_bytes(trial.sap_image(info["page"]))
                counts["page_images"] += 1
            for shell_id in trial.shells:
                shell_page = trial.shell_page(shell_id)
                if shell_page is not None:
                    (images / f"shell-{safe(shell_id)}.png").write_bytes(trial.image(shell_page))
                    counts["page_images"] += 1
    write_json(out / "data" / "overview.json", overview)
    modules, ocr_data = write_live(out, kept, hybrid) if live else ([], False)
    megabytes = round(sum(path.stat().st_size for path in out.rglob("*") if path.is_file()) / 1e6, 1)
    (out / MARKER).write_text("Written by traceability.demo_export. A re-export replaces the export's own files in this folder.\n",
                              encoding="utf-8")
    whole = overview["results"] is not None and overview["results"].get("scope") != "summary"
    return {**counts, "access": access, "results_view": whole, "results_summary": overview["results"] is not None and not whole,
            "left_out_as_unverified": left_out, "megabytes": megabytes, "live_runs": bool(live),
            "function_modules": modules, "ocr_data": ocr_data}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", type=Path, help="Folder holding the SAP PDFs from the source manifest. "
                                                      "Without it, only the fictional demonstration trial is exported")
    parser.add_argument("--runs", type=Path, help="Folder of saved run files to show for the development trials")
    parser.add_argument("--out", type=Path, required=True, help="Folder to write. It must be empty or an earlier export")
    parser.add_argument("--access", choices=ACCESS, default="public",
                        help="public: only trials whose every document has open terms and a recorded hosting approval. "
                             "restricted: every development trial, with a middleware.js that makes Vercel ask for a password")
    parser.add_argument("--hybrid", action="store_true", help="Enable BGE and Haiku for hosted live runs")
    parser.add_argument("--live", action="store_true",
                        help="Add a server function that runs the agent on request, for a public copy on a host that "
                             "runs Python functions. Set ANTHROPIC_API_KEY on the host. Anyone who can open the page can "
                             "then start a run")
    parser.add_argument("--no-page-images", action="store_true",
                        help="Leave out the SAP and shell page images. Some pages carry signatures or a confidential mark")
    parser.add_argument("--no-results", action="store_true",
                        help="Leave out the Results view, which names the reference status of the agent's misses, "
                             "and the pooled scores a copy without that view shows in its place")
    parser.add_argument("--no-ocr", action="store_true", help="Skip Tesseract for pages with no text layer")
    args = parser.parse_args()
    try:
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as state:  # no review decisions or live results are exported
            bench = Workbench(manifest, args.sources, args.runs, state, ocr=not args.no_ocr,
                              results=not args.no_results and args.sources is not None, demonstration=True)
            report = export(bench, args.out, access=args.access, page_images=not args.no_page_images, live=args.live, hybrid=args.hybrid,
                            summary=not args.no_results)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(report, indent=1))
    if report["left_out_as_unverified"]:
        print("Left out because a document has no open redistribution terms or no recorded hosting approval: "
              + ", ".join(report["left_out_as_unverified"]) + ". The Results view was left out with them"
              + (", and the copy shows the pooled scores in its place." if report["results_summary"] else "."))
    if report["live_runs"]:
        print("This copy can run the agent. Set ANTHROPIC_API_KEY in the host's environment before deploying. Anyone who "
              "can open the page can start a run and spend from that key, so set a spending limit on the key. "
              "LIVE_RUNS=off in the host's environment turns live runs off.")
        if not report["ocr_data"]:
            print("This computer has no English data for OCR, so the copy carries none. On a host that bundles only "
                  "site-packages, the copy will not read scanned pages. Install requirements-hosted.txt and export again.")
    if report["access"] == "restricted":
        print("This is a restricted copy. Before sharing its address: set SITE_USER and SITE_PASSWORD in the Vercel project, "
              "deploy, open the site in a private window, and confirm it asks for the password. On any host other than "
              "Vercel the middleware does nothing, so set up access control there first.")


if __name__ == "__main__":
    main()
