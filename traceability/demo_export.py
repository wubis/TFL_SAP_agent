"""Write the demo as a folder of static files that any static host can serve, read-only.

    python3 -m traceability.demo_export --sources path/to/sap-pdfs --runs path/to/run-files --out site

The exported page shows what the local demo shows from saved runs: components, findings, the agent's
steps in replay, SAP page images with the cited words marked, the three systems side by side, search
over the SAP passages, and the Results view. It cannot run the agent and it records no review
decisions, because a static host has no server behind it and must never hold an API key.

Everything in the folder is published once it is hosted: the full SAP text, every SAP page image,
the shell labels, and each system's answers. The source manifest records, for the SAP and for every
shell, whether it may be redistributed. A trial is exported only when all of them carry terms this
script recognises as open (a Creative Commons licence, the public domain, or a project-authored
fixture). Anything else, a missing field included, counts as unverified, and the trial is left out
unless you pass --acknowledge-unverified. Do that only when access to the hosted copy is restricted
to the team or the terms have been checked. Only development trials are ever exported.

The Results view covers every development trial and names the reference status of the components
the agent gets wrong, so it is written only when no trial was left out, and never with --no-results.
"""

import argparse
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from traceability.demo_app import STATIC, Workbench
from traceability.retrieval import ROOT
from traceability.review import matrix_csv, matrix_json

HEADERS = [{"key": "X-Robots-Tag", "value": "noindex, nofollow"}, {"key": "X-Frame-Options", "value": "DENY"},
           {"key": "X-Content-Type-Options", "value": "nosniff"}, {"key": "Referrer-Policy", "value": "no-referrer"}]
MARKER = ".traceability-export"
# Everything an export writes at the top of its folder. A re-export replaces these and touches nothing else.
OWN = ("index.html", "app.css", "app.js", "robots.txt", "vercel.json", "data", "pages", MARKER)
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


def unverified(trial):
    """The SAP and every shell of the trial must carry open terms: the export publishes text from all of them."""
    return not (open_terms(trial.sap) and all(open_terms(shell) for shell in trial.shells.values()))


def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def export(bench, out, *, acknowledge_unverified=False, page_images=True):
    """Write the site and return what was written. `bench` should hold no review state: none is exported either way.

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
    kept = {family_id: trial for family_id, trial in bench.trials.items() if acknowledge_unverified or not unverified(trial)}
    left_out = sorted(bench.trials.keys() - kept.keys())
    if not kept:
        raise ValueError("No trial can be exported: the manifest records no open redistribution terms for the SAP or a shell "
                         "of every trial. Pass --acknowledge-unverified once access to the hosted copy is restricted "
                         "or the terms have been checked")
    out.parent.mkdir(parents=True, exist_ok=True)
    build = Path(tempfile.mkdtemp(prefix=".export-", dir=out.parent))
    try:
        report = write_site(bench, build, kept, left_out, page_images)
        out.mkdir(exist_ok=True)
        for name in OWN:
            remove(out / name)
        for name in OWN:
            if (build / name).exists():
                os.replace(build / name, out / name)
    finally:
        shutil.rmtree(build, ignore_errors=True)
    return report


def write_site(bench, out, kept, left_out, page_images):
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
    write_json(out / "vercel.json", {"cleanUrls": False, "headers": [{"source": "/(.*)", "headers": HEADERS}]})

    overview = bench.overview()
    overview["trials"] = [{**item, "reviews": None} for item in overview["trials"] if item["family_id"] in kept]
    if left_out:
        overview["results"] = None  # the results cover every trial, including the ones left out
    overview["live"] = {"enabled": False, "static": True, "model": bench.model, "effort": bench.effort,
                        "prices": bench.budget.rates, "estimated_usd": None, "max_usd": None, "exhausted": True}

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
    megabytes = round(sum(path.stat().st_size for path in out.rglob("*") if path.is_file()) / 1e6, 1)
    (out / MARKER).write_text("Written by traceability.demo_export. A re-export replaces the export's own files in this folder.\n",
                              encoding="utf-8")
    return {**counts, "results_view": overview["results"] is not None, "left_out_as_unverified": left_out, "megabytes": megabytes}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", type=Path, required=True, help="Folder holding the SAP PDFs from the source manifest")
    parser.add_argument("--runs", type=Path, required=True, help="Folder of saved run files to show")
    parser.add_argument("--out", type=Path, required=True, help="Folder to write. It must be empty or an earlier export")
    parser.add_argument("--acknowledge-unverified", action="store_true",
                        help="Include trials for which the manifest records no open redistribution terms. "
                             "Use only when access to the hosted copy is restricted or the terms have been checked")
    parser.add_argument("--no-page-images", action="store_true",
                        help="Leave out the SAP and shell page images. Some pages carry signatures or a confidential mark")
    parser.add_argument("--no-results", action="store_true",
                        help="Leave out the Results view, which names the reference status of the agent's misses")
    parser.add_argument("--no-ocr", action="store_true", help="Skip Tesseract for pages with no text layer")
    args = parser.parse_args()
    try:
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as state:  # no review decisions or live results are exported
            bench = Workbench(manifest, args.sources, args.runs, state, ocr=not args.no_ocr, results=not args.no_results)
            report = export(bench, args.out, acknowledge_unverified=args.acknowledge_unverified,
                            page_images=not args.no_page_images)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(report, indent=1))
    if report["left_out_as_unverified"]:
        print("Left out because the manifest records no open redistribution terms for the SAP or a shell: "
              + ", ".join(report["left_out_as_unverified"]) + ". The Results view was left out with them.")


if __name__ == "__main__":
    main()
