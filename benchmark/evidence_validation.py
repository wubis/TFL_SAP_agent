"""Consistency checks on the evidence a saved run or retrieval file carries. They change no score.

The scorers check a quotation in two places. score_development_mappings.py looks in the passage the
link cites. evaluate.py looks on the page the link cites. A link that names a passage of one page and
the number of another page passes one check and fails the other. Without the SAP PDF, the scorers also
take passage text from the run file, and that includes the placeholder record written for a quotation
that was not found. The retrieval scorer always takes candidate text from the retrieval file.

Each function here lists the records where those gaps show. An empty list means the published counts
do not depend on the gap for that file.

    python3 benchmark/evidence_validation.py --family NCT03469934 --run runs/agent.jsonl \
      --retrieval runs/bm25.jsonl --pdf SAP_001.pdf

Development families only. No reference answer is read. Added after an outside review of December 16, 2026.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.score_development_mappings import sap_sources, trusted_sources  # noqa: E402
from benchmark.score_development_retrieval import read_records  # noqa: E402
from traceability.quotes import find_whole, too_short  # noqa: E402
from traceability.review import load_run  # noqa: E402
from traceability.sap_text import NOT_FOUND_TEXT  # noqa: E402

PAGE_IN_ID = re.compile(r":p(\d+):")
PAGE_DIFFERS = "the link's page differs from the page of the passage it cites"
PASSAGE_ONLY = "the quotation is in the cited passage and is not on the cited page"


def passage_page(passage_id, candidates=()):
    """The page a passage sits on: the page its ID names, or the page its candidate record gives. None when neither does."""
    named = PAGE_IN_ID.search(passage_id)
    if named:
        return int(named.group(1))
    return next((candidate.get("page") for candidate in candidates if candidate["passage_id"] == passage_id), None)


def verified(quote, text):
    """The scorers' rule for a quotation: whole words of the text, and more than one short word."""
    quote = " ".join(quote.split())
    return text is not None and not too_short(quote) and find_whole(quote, text) >= 0


def page_passage_disagreements(entries, sap=None):
    """Links whose page and passage disagree, as [{component_id, passage_id, link_page, passage_page, problem}].

    Two problems are listed. The link's page differs from the page of the passage it cites. Or, with the
    SAP at hand, the quotation is verified in the cited passage and is not on the cited page, so the
    passage-level scorer counts the link and the page-level check does not.
    """
    found = []
    for entry in entries:
        candidates = list(entry["retrieval"]["candidates"])
        sources = trusted_sources(candidates, sap)
        for link in entry["mapping"]["assessment"]["evidence"]:
            page = passage_page(link["passage_id"], candidates)
            row = {"component_id": entry["component"]["component_id"], "passage_id": link["passage_id"],
                   "link_page": link["page"], "passage_page": page}
            if page is not None and page != link["page"]:
                found.append({**row, "problem": PAGE_DIFFERS})
            if sap and verified(link["quote"], sources.get(link["passage_id"])) \
                    and not verified(link["quote"], sap[1].get(link["page"], "")):
                found.append({**row, "problem": PASSAGE_ONLY})
    return found


def placeholder_links(entries):
    """Links that the scorers verify, without the SAP, against the record of a quotation that was not found.

    Such a record holds a fixed sentence in place of SAP text, and its ID has the part ":unverified:".
    A quotation made of words of that sentence passes the check on run-file text. With the SAP PDF the
    record is dropped and the link earns nothing, so this list matters for reports made without --pdf.
    """
    found = []
    for entry in entries:
        texts = {candidate["passage_id"]: candidate.get("text") for candidate in entry["retrieval"]["candidates"]}
        for link in entry["mapping"]["assessment"]["evidence"]:
            text = texts.get(link["passage_id"])
            if (text == NOT_FOUND_TEXT or ":unverified:" in link["passage_id"]) and verified(link["quote"], text):
                found.append({"component_id": entry["component"]["component_id"], "passage_id": link["passage_id"],
                              "quote": link["quote"]})
    return found


def retrieval_text_differences(records, sap):
    """Retrieval candidates whose text is not the SAP's, as [{component_id, passage_id, problem}].

    `records` is {component_id: retrieval record} and `sap` is what sap_sources returns. A candidate
    passes when its ID is a rebuilt passage and its text equals that passage, or when its ID is unknown
    and its text is whole words of the page it names. The retrieval scorer makes neither check.
    """
    rebuilt, page_text = sap
    found = []
    for component_id, record in records.items():
        for candidate in record["candidates"]:
            passage_id, text = candidate["passage_id"], " ".join((candidate.get("text") or "").split())
            if passage_id in rebuilt:
                problem = None if text == " ".join(rebuilt[passage_id].split()) else "the text differs from the rebuilt passage"
            else:
                on_page = text and find_whole(text, page_text.get(candidate.get("page"), "")) >= 0
                problem = None if on_page else "the passage ID is unknown and the text is not on the page it names"
            if problem:
                found.append({"component_id": component_id, "passage_id": passage_id, "problem": problem})
    return found


def run_warnings(entries, sap=None):
    """Counts of the run-file problems above, leaving out those that are zero. Empty for a consistent file."""
    disagreements = page_passage_disagreements(entries, sap)
    counts = {"links_whose_page_differs_from_their_passage": sum(row["problem"] == PAGE_DIFFERS for row in disagreements),
              "links_verified_in_the_passage_and_not_on_the_page": sum(row["problem"] == PASSAGE_ONLY for row in disagreements),
              "links_verified_against_a_placeholder_record": 0 if sap else len(placeholder_links(entries))}
    return {name: count for name, count in counts.items() if count}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--family", required=True)
    parser.add_argument("--run", type=Path, help="Run file from the shell pipeline or the bundle command")
    parser.add_argument("--retrieval", type=Path, help="Retrieval results file. Checked only with --pdf")
    parser.add_argument("--pdf", type=Path, help="Original SAP PDF, to rebuild passages and page text")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    family = next((item for item in manifest["families"]
                   if item["family_id"] == args.family and item["partition"] == "development"), None)
    if family is None:
        parser.error("Select a development family")
    if not args.run and not args.retrieval:
        parser.error("Give --run, --retrieval, or both")
    if args.retrieval and not args.pdf:
        parser.error("--retrieval needs --pdf: candidate text is compared with the SAP")
    try:
        sap = sap_sources(family, args.pdf) if args.pdf else None
        if args.run:
            entries = load_run(args.run)
            for row in page_passage_disagreements(entries, sap):
                print(json.dumps({"check": "page and passage", **row}))
            for row in [] if sap else placeholder_links(entries):
                print(json.dumps({"check": "placeholder record", **row}))
            print(json.dumps({"check": "run summary", "checked_against": "the SAP PDF" if sap else "passage text in the run file",
                              **run_warnings(entries, sap)}))
        if args.retrieval:
            rows = retrieval_text_differences(read_records(args.retrieval), sap)
            for row in rows:
                print(json.dumps({"check": "retrieval text", **row}))
            print(json.dumps({"check": "retrieval summary", "candidates_whose_text_is_not_the_saps": len(rows)}))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
