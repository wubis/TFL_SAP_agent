"""Sensitivity of the anchor measures to whole-word matching. The published measures are left as they are.

The scorers find a reference anchor in a passage as a plain substring. The anchor "Day 1" is therefore
found in "Day 10 only", and a quotation of "randomized" overlaps the anchor "non-randomized" through
the occurrence inside that word. A quotation is checked with the stricter whole-word rule of
traceability/quotes.py. This script applies that rule to the anchor too and reports the result under
its own names, beside the published counts, with every anchor whose result differs.

Whole-word counts can only be equal to or lower than the published ones. A lower count is a
sensitivity figure. It does not replace a published number.

One shared character is enough for the quotation level. The script also gives, for each anchor a
quotation overlaps, the share of the anchor's words that the quotation covers. It sets no threshold.
Look at the shares on development data only.

    python3 benchmark/anchor_sensitivity.py --family NCT03469934 --run runs/agent.jsonl --pdf SAP_001.pdf
    python3 benchmark/anchor_sensitivity.py --family NCT03469934 --retrieval runs/bm25.jsonl

Development families only. Added after an outside review of December 16, 2026.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.score_development_mappings import (development_references, evidence_facts, places,  # noqa: E402
                                                  sap_sources, trusted_sources)
from benchmark.score_development_retrieval import coverage, read_records  # noqa: E402
from traceability.quotes import _inside, find_whole, too_short  # noqa: E402
from traceability.review import load_run  # noqa: E402


def whole_places(needle, text):
    """Every place `needle` occurs in `text` as whole words, as (start, end). The boundary rule is find_whole's."""
    return [(start, end) for start, end in places(needle, text)
            if not _inside(text, start, needle[0], -1) and not _inside(text, end - 1, needle[-1], 1)]


def overlaps_whole(quote, anchor, text):
    """Whether a whole-word occurrence of the quotation shares a character with a whole-word occurrence of the anchor."""
    return any(start < anchor_end and anchor_start < end
               for start, end in whole_places(quote, text) for anchor_start, anchor_end in whole_places(anchor, text))


def anchor_share(quote, anchor, text):
    """The largest share of the anchor's words that one occurrence of the quotation covers. 0.0 when they never overlap.

    A word counts when all of it lies inside the quotation. Occurrences are whole-word ones.
    """
    words, at = [], 0
    for word in anchor.split():
        at = anchor.index(word, at)
        words.append((at, at + len(word)))
        at += len(word)
    best = 0.0
    for start, end in whole_places(quote, text):
        for anchor_start, _ in whole_places(anchor, text):
            covered = sum(start <= anchor_start + first and anchor_start + last <= end for first, last in words)
            best = max(best, covered / len(words))
    return best


def whole_word_facts(assessment, reference, sources):
    """evidence_facts with the anchor found, and overlapped, as whole words only.

    Returns the matched and quoted anchor IDs, and the share of each quoted anchor's words that a
    quotation covers. Link verification is the published rule, unchanged.
    """
    matched, quoted, shares = set(), set(), {}
    for link in assessment["evidence"]:
        text, quote = sources.get(link["passage_id"]), " ".join(link["quote"].split())
        if text is None or too_short(quote) or find_whole(quote, text) < 0:
            continue
        for passage in reference["assessment"]["evidence"]:
            if passage["page"] != link["page"] or find_whole(passage["quote"], text) < 0:
                continue
            matched.add(passage["passage_id"])
            if overlaps_whole(quote, passage["quote"], text):
                quoted.add(passage["passage_id"])
                shares[passage["passage_id"]] = max(shares.get(passage["passage_id"], 0.0),
                                                    anchor_share(quote, passage["quote"], text))
    return {"matched": matched, "quoted": quoted, "shares": shares}


def run_sensitivity(entries, references, sap=None):
    """Published and whole-word anchor counts for one run, and the anchors on which they differ."""
    totals = {"reference_anchors": 0, "anchors_found_published": 0, "anchors_found_whole_word": 0,
              "anchors_quoted_published": 0, "anchors_quoted_whole_word": 0}
    found_differs, quoted_differs, shares = [], [], []
    for entry in entries:
        component_id = entry["component"]["component_id"]
        reference, assessment = references[component_id], entry["mapping"]["assessment"]
        sources = trusted_sources(list(entry["retrieval"]["candidates"]), sap)
        published, whole = evidence_facts(assessment, reference, sources), whole_word_facts(assessment, reference, sources)
        totals["reference_anchors"] += len(reference["assessment"]["evidence"])
        totals["anchors_found_published"] += len(published["matched"])
        totals["anchors_found_whole_word"] += len(whole["matched"])
        totals["anchors_quoted_published"] += len(published["quoted"])
        totals["anchors_quoted_whole_word"] += len(whole["quoted"])
        found_differs += [[component_id, anchor] for anchor in sorted(published["matched"] - whole["matched"])]
        quoted_differs += [[component_id, anchor] for anchor in sorted(published["quoted"] - whole["quoted"])]
        shares += [round(share, 3) for _, share in sorted(whole["shares"].items())]
    return {"measure": "whole-word anchor match (sensitivity)", **totals,
            "anchors_found_only_as_part_of_a_word": found_differs,
            "anchors_quoted_only_through_part_of_a_word": quoted_differs,
            "share_of_anchor_words_covered_by_the_quotation": share_summary(shares)}


def share_summary(shares):
    """How much of each quoted anchor the quotation covers: the count in each band, and the lowest share."""
    if not shares:
        return {"quoted_anchors": 0}
    return {"quoted_anchors": len(shares), "lowest": min(shares),
            "under_a_quarter": sum(share < 0.25 for share in shares),
            "a_quarter_to_a_half": sum(0.25 <= share < 0.5 for share in shares),
            "a_half_to_all": sum(0.5 <= share < 1 for share in shares),
            "all_words": sum(share == 1 for share in shares)}


def retrieval_sensitivity(annotations, results, top_k):
    """Published retrieval coverage at one k, and the same count with the anchor found as whole words only."""
    published = coverage(annotations, results, top_k)
    whole, differs = 0, []
    for component_id, annotation in annotations.items():
        candidates = results[component_id]["candidates"][:top_k]
        for passage in annotation["assessment"]["evidence"]:
            on_page = [candidate["text"] for candidate in candidates if candidate["page"] == passage["page"]]
            if any(find_whole(passage["quote"], text) >= 0 for text in on_page):
                whole += 1
            elif any(passage["quote"] in text for text in on_page):
                differs.append([component_id, passage["passage_id"]])
    return {"measure": "whole-word anchor match (sensitivity)", "k": top_k,
            "citation_anchors": published["total_citation_anchors"],
            "anchors_found_published": published["matched_citation_anchors"], "anchors_found_whole_word": whole,
            "anchors_found_only_as_part_of_a_word": differs}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--family", required=True)
    parser.add_argument("--run", type=Path, help="Run file from the shell pipeline or the bundle command")
    parser.add_argument("--retrieval", type=Path, help="Retrieval results file")
    parser.add_argument("--pdf", type=Path, help="Original SAP PDF. Passage text of a run is then taken from the SAP")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    family = next((item for item in manifest["families"]
                   if item["family_id"] == args.family and item["partition"] == "development"), None)
    if family is None:
        parser.error("Select a development family")
    if not args.run and not args.retrieval:
        parser.error("Give --run, --retrieval, or both")
    try:
        # The references are opened by the scorer's own reader, which reads the development partition only.
        references = development_references(args.family)
        if args.run:
            sap = sap_sources(family, args.pdf) if args.pdf else None
            print(json.dumps({"input": str(args.run), **run_sensitivity(load_run(args.run), references, sap)}))
        if args.retrieval:
            results = read_records(args.retrieval)
            for top_k in (1, 5, 10):
                print(json.dumps({"input": str(args.retrieval), **retrieval_sensitivity(references, results, top_k)}))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
