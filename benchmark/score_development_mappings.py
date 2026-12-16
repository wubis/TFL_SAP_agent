"""Score proposed or reviewed mappings for a development family against its reference annotations.

Reports, overall, by shell type, and by tagged challenge case: support-status accuracy, link precision and recall against the
reference citation anchors, complete evidence-group coverage, and abstention on components whose
reference status is not_found_in_supplied_sap.

A proposed link counts as matched when its quotation is found in the SAP passage it cites, it cites
the reference page, and that passage contains the reference anchor. A link with no saved source
passage, or whose quotation is not in the passage, is reported as unverified and never matched.
That is a passage-level measure: it says the right passage was found, and it credits a quotation that
sits in that passage beside the anchor without touching it. The stricter quotation-level measure
counts a link only when its quotation overlaps the anchor. Neither measure says whether the quoted
words carry the claim. That is a judgment for a person, and benchmark/adjudication.py lists the links
that need it. With --pdf, passage text is rebuilt from the checksum-verified SAP, so
text supplied by a run file or a reviewer's saved passage is never taken on trust. A link left unmatched may still
be an equivalent valid span, so unmatched links need a human check before they are called unsupported.
Links on components whose reference has no SAP evidence are reported separately.

Three limits of these rules are measured elsewhere, and the rules here stay as published. The reference
anchor is found as a plain substring, so an anchor can be found inside a longer word or number, and one
shared character is enough for the quotation level: benchmark/anchor_sensitivity.py gives whole-word
counts and the share of each anchor a quotation covers. A link's page is compared with the reference
page and is not compared with the page of the passage it cites, and without --pdf the placeholder record
of a quotation that was not found is trusted like any passage: benchmark/evidence_validation.py lists
such links.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traceability.quotes import find_whole, too_short  # noqa: E402
from traceability.review import ReviewStore, load_run, read_jsonl, resolve  # noqa: E402


def development_references(family_id):
    """The reference annotations of one development family, as {component_id: record}.

    The partition is fixed here, so a script that scores through this function cannot be pointed at another one.
    """
    path = ROOT / "benchmark" / "development" / family_id / "reference-annotations.jsonl"
    return {record["component_id"]: record for record in read_jsonl(path)}


def places(needle, text):
    """Every place `needle` occurs in `text`, as (start, end)."""
    found, start = [], text.find(needle) if needle else -1
    while start >= 0:
        found.append((start, start + len(needle)))
        start = text.find(needle, start + 1)
    return found


def overlaps(quote, anchor, text):
    """Whether some occurrence of the quotation shares at least one character with some occurrence of the anchor.

    Occurrences are plain substrings, so one inside a longer word counts. anchor_sensitivity.py has the whole-word form.
    """
    return any(start < anchor_end and anchor_start < end
               for start, end in places(quote, text) for anchor_start, anchor_end in places(anchor, text))


def evidence_facts(assessment, reference, sources):
    """Score the links of one assessment against its reference, at the passage level and at the quotation level.

    `sources` maps passage IDs to passage text taken from the SAP. A link is verified when its passage is
    there and its quotation occurs in that text as whole words. A link whose passage is unknown, or whose
    quotation is not in the passage or is a single short word, is unverified and earns nothing.

    Passage level: a verified link on the reference page whose passage contains the reference anchor
    matches that anchor. Quotation level: the link's own quotation must also overlap the anchor.
    """
    matched, quoted, hits, quoting, unverified = set(), set(), 0, 0, 0
    for link in assessment["evidence"]:
        text, quote = sources.get(link["passage_id"]), " ".join(link["quote"].split())
        if text is None or too_short(quote) or find_whole(quote, text) < 0:
            unverified += 1
            continue
        found = {passage["passage_id"]: passage["quote"] for passage in reference["assessment"]["evidence"]
                 if passage["page"] == link["page"] and passage["quote"] in text}
        touched = {passage_id for passage_id, anchor in found.items() if overlaps(quote, anchor, text)}
        hits += bool(found)
        quoting += bool(touched)
        matched |= found.keys()
        quoted |= touched
    return {"matched": matched, "quoted": quoted, "links_matched": hits, "links_quoting": quoting, "unverified": unverified}


def matched_reference_ids(assessment, reference, sources):
    """Return matched reference passage IDs, links that matched one, and links with no verifiable source.

    The passage-level part of evidence_facts, for callers that need nothing else.
    """
    facts = evidence_facts(assessment, reference, sources)
    return facts["matched"], facts["links_matched"], facts["unverified"]


def same_extractor(entries, where):
    """Refuse to check a run against passages rebuilt by another version of extraction and segmentation.

    A passage ID names a position on a page. When the cutting changes, the same ID can name other text,
    and true quotations would then be counted as unverified. A run made before versions were recorded
    carries none and is not checked: score such a run with the code that made it.
    """
    from traceability.retrieval import EXTRACTOR
    made_with = {(entry.get("run_settings") or {}).get("extractor") for entry in entries} - {None}
    if made_with - {EXTRACTOR}:
        raise ValueError(f"{where}: the run was made with extractor {sorted(made_with)}, and this code rebuilds passages "
                         f"with {EXTRACTOR}. Score the run with the code that made it")


def sap_sources(family, pdf):
    """Passages and page text rebuilt from the checksum-verified SAP, to check run files against.

    OCR is always on so scanned pages are covered. A run made without OCR can therefore differ on a
    document with scanned pages, because repeated lines are counted over the text-layer pages only.
    """
    from traceability.retrieval import extract_pages, segment_pages
    pages = list(extract_pages(family["sap"], pdf, ocr=True))
    passages = {passage.passage_id: passage.text for passage in segment_pages(family["sap"]["document_id"], pages)}
    return passages, {page: " ".join(text.split()) for page, _, text, _ in pages}


def trusted_sources(passages, sap):
    """Map passage IDs to source text. With the SAP at hand, text a run file or sidecar supplies is not taken on trust."""
    if sap is None:
        return {passage["passage_id"]: passage["text"] for passage in passages}
    rebuilt, page_text = sap
    sources = {}
    for passage in passages:
        passage_id, text = passage["passage_id"], passage.get("text") or ""
        if passage_id in rebuilt:
            sources[passage_id] = rebuilt[passage_id]
        elif text and find_whole(text, page_text.get(passage.get("page"), "")) >= 0:
            # A span cut from the page, as the baseline and page-level reads produce. It must be whole words of the page.
            sources[passage_id] = text
    return sources


def score(entries, references, shell_types, reviews=None, extra_passages=None, sap=None, extra_groups=None):
    ids = {entry["component"]["component_id"] for entry in entries}
    if ids != references.keys():
        missing, extra = sorted(references.keys() - ids), sorted(ids - references.keys())
        raise ValueError(f"Run and reference components differ (missing {missing[:3]}, unexpected {extra[:3]})")
    groups = {}
    for entry in entries:
        component = entry["component"]
        reference = references[component["component_id"]]
        mapping = entry["mapping"]
        if any(mapping[key] != reference[key] for key in ("sap_id", "sap_version")):
            raise ValueError(f"Mismatched SAP for {component['component_id']}")
        review = (reviews or {}).get(mapping["mapping_id"])
        action, assessment, _ = resolve(entry, review)
        if reviews is not None and action == "reject":
            # A rejected proposal leaves no standing status or link.
            assessment = {**assessment, "status": "rejected", "evidence": []}
        given = list(entry["retrieval"]["candidates"])
        if reviews is not None and action == "correct":
            # Reviewer-found passages count only when their text was saved with the review.
            given += list((extra_passages or {}).values())
        sources = trusted_sources(given, sap)
        found = evidence_facts(assessment, reference, sources)
        matched, hits, unverified = found["matched"], found["links_matched"], found["unverified"]
        expected = reference["assessment"]
        cases = [f"case: {tag}" for tag in reference.get("challenge_cases", [])]
        # `extra_groups` names further groups for a component, by ID. The held-out evaluation uses it to give
        # every measure apart for components whose reference answers development has seen and for the rest.
        further = (extra_groups or {}).get(component["component_id"], [])
        for name in ("all", *further, shell_types.get(component["shell_id"], "unknown"), *cases):
            tally = groups.setdefault(name, Counter())
            tally["components"] += 1
            tally["status_correct"] += assessment["status"] == expected["status"]
            tally[f"confusion:{expected['status']}->{assessment['status']}"] += 1
            tally["proposed_links"] += len(assessment["evidence"])
            tally["matched_links"] += hits
            tally["unverified_links"] += unverified
            tally["reference_anchors"] += len(expected["evidence"])
            tally["matched_anchors"] += len(matched)
            # Quotation level: the quotation itself overlaps the reference anchor.
            tally["quoting_links"] += found["links_quoting"]
            tally["quoted_anchors"] += len(found["quoted"])
            if expected["evidence"]:
                tally["components_with_citations"] += 1
                tally["complete_components"] += all(
                    any(set(option) <= matched for option in group["alternatives"])
                    for group in reference["evidence_groups"])
                tally["complete_components_quotation_level"] += all(
                    any(set(option) <= found["quoted"] for option in group["alternatives"])
                    for group in reference["evidence_groups"])
            else:
                tally["links_where_reference_has_none"] += len(assessment["evidence"])
            if expected["status"] == "not_found_in_supplied_sap":
                tally["reference_not_found"] += 1
                tally["correct_abstentions"] += assessment["status"] == "not_found_in_supplied_sap"
                # needs_review with no evidence defers to a person without asserting a link.
                tally["deferred_without_links"] += assessment["status"] == "needs_review" and not assessment["evidence"]
    return groups


def report(name, tally):
    def rate(top, bottom):
        return round(tally[top] / tally[bottom], 3) if tally[bottom] else None
    confusion = {key.split(":", 1)[1]: value for key, value in sorted(tally.items()) if key.startswith("confusion:")}
    return {
        "group": name, "components": tally["components"],
        "status_correct": tally["status_correct"], "status_accuracy": rate("status_correct", "components"),
        "proposed_links": tally["proposed_links"], "matched_links": tally["matched_links"],
        "unverified_links": tally["unverified_links"],
        "link_precision_proxy": rate("matched_links", "proposed_links"),
        "reference_anchors": tally["reference_anchors"], "matched_anchors": tally["matched_anchors"],
        "anchor_recall": rate("matched_anchors", "reference_anchors"),
        "quoted_anchors": tally["quoted_anchors"], "anchor_recall_quotation_level": rate("quoted_anchors", "reference_anchors"),
        "quoting_links": tally["quoting_links"],
        # Verified quotations that touch no reference anchor. A person has to say whether each is a valid alternative.
        "verified_links_overlapping_no_anchor": tally["proposed_links"] - tally["unverified_links"] - tally["quoting_links"],
        "complete_components": tally["complete_components"],
        "complete_components_quotation_level": tally["complete_components_quotation_level"],
        "components_with_citations": tally["components_with_citations"],
        "links_where_reference_has_none": tally["links_where_reference_has_none"],
        "reference_not_found": tally["reference_not_found"], "correct_abstentions": tally["correct_abstentions"],
        "deferred_without_links": tally["deferred_without_links"],
        "status_confusion_reference_to_proposed": confusion,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--family", required=True)
    parser.add_argument("--run", type=Path, required=True, help="Run file from the shell pipeline or the bundle command")
    parser.add_argument("--reviews", type=Path, help="Score the assessments that stand after these review decisions")
    parser.add_argument("--pdf", type=Path, help="Original SAP PDF. Passage text is then taken from the SAP, not from the run file")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    family = next((item for item in manifest["families"]
                   if item["family_id"] == args.family and item["partition"] == "development"), None)
    if family is None:
        parser.error("Select a development family")
    try:
        references = development_references(args.family)
        entries = load_run(args.run)
        store = ReviewStore(args.reviews, entries) if args.reviews else None
        shell_types = {shell["document_id"]: shell["type"] for shell in family["shells"]}
        groups = score(entries, references, shell_types, store.current if store else None,
                       store.extra_passages if store else None, sap_sources(family, args.pdf) if args.pdf else None)
        for name in ("all", *sorted(set(groups) - {"all"})):
            print(json.dumps(report(name, groups[name])))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
