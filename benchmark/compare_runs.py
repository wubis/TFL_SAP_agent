"""Compare development runs component by component.

Each run is scored against the development references with the same rules as
score_development_mappings.py. The report gives, per labelled system: support-status accuracy with a
95% Wilson interval, accuracy by reference status, anchors found, complete evidence, citations
matched, and unverified quotations. Evidence is then reported at three levels that are kept apart:
whether the reference passage was found, whether a quotation overlaps the reference anchor, and
whether each quotation is in the passage it cites. Every system after the first is compared with the
first on the components both ran: which components it fixed, which it broke, and an exact two-sided
sign test on the discordant pairs. With 82 components, a difference of a few components is within
noise, and the test says so. The same label and family given twice is refused. When the systems did not
run the same components, the report says that the per-system rows describe different sets.

The interval and the test treat components as independent. Components of one trial share a SAP and a
set of shells, so they are not, and the true uncertainty is wider than either figure suggests.

    python3 benchmark/compare_runs.py \
      --run before:NCT03469934:runs/a.jsonl --run after:NCT03469934:runs/b.jsonl \
      --pdf NCT03469934:SAP_001.pdf --out-md runs/comparison.md

Development families only. Held-out references are never read here.
"""

import argparse
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.run_preflight import require_unique  # noqa: E402
from benchmark.score_development_mappings import (evidence_facts, same_extractor, sap_sources,  # noqa: E402
                                                  trusted_sources)
from traceability.review import load_run, read_jsonl  # noqa: E402

STATUSES = ("supported", "partially_supported", "not_found_in_supplied_sap", "needs_review")


def wilson(successes, total, z=1.96):
    """95% Wilson score interval for a proportion, as (low, high). (None, None) when there is no data."""
    if not total:
        return None, None
    rate = successes / total
    centre = rate + z * z / (2 * total)
    spread = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return max(0.0, (centre - spread) / scale), min(1.0, (centre + spread) / scale)


def sign_test(gained, lost):
    """Exact two-sided probability of a split at least this uneven among discordant pairs, under no difference."""
    total = gained + lost
    if not total:
        return 1.0
    tail = sum(math.comb(total, count) for count in range(min(gained, lost) + 1)) / 2 ** total
    return min(1.0, 2 * tail)


def require_complete(entries, references, where):
    """A run file must cover exactly the family's reference components, or its totals cannot be compared."""
    ids = {entry["component"]["component_id"] for entry in entries}
    if ids != references.keys() or len(ids) != len(entries):
        missing, extra = sorted(references.keys() - ids), sorted(ids - references.keys())
        raise ValueError(f"{where}: {len(entries)} entries for {len(references)} reference components "
                         f"(missing {missing[:3]}, unexpected {extra[:3]}). A run stopped early cannot be scored")


def component_scores(entries, references, sap=None):
    """Score each run entry against its reference. Returns {component_id: facts}."""
    scores = {}
    for entry in entries:
        component_id = entry["component"]["component_id"]
        reference = references.get(component_id)
        if reference is None:
            raise ValueError(f"No development reference for {component_id}")
        mapping = entry["mapping"]
        if any(mapping[key] != reference[key] for key in ("sap_id", "sap_version")):
            raise ValueError(f"Mismatched SAP for {component_id}")
        assessment, expected = mapping["assessment"], reference["assessment"]
        sources = trusted_sources(list(entry["retrieval"]["candidates"]), sap)
        found = evidence_facts(assessment, reference, sources)
        matched, hits, unverified = found["matched"], found["links_matched"], found["unverified"]
        has_evidence = bool(expected["evidence"])
        scores[component_id] = {
            "reference_status": expected["status"], "status": assessment["status"],
            "status_correct": assessment["status"] == expected["status"],
            "anchors": len(expected["evidence"]), "anchors_found": len(matched),
            "has_reference_evidence": has_evidence,
            "complete": has_evidence and all(any(set(option) <= matched for option in group["alternatives"])
                                             for group in reference["evidence_groups"]),
            "citations": len(assessment["evidence"]), "citations_matched": hits, "unverified": unverified,
            # Quotation level: the quotation itself overlaps the reference anchor, not only its passage.
            "anchors_quoted": len(found["quoted"]), "citations_quoting": found["links_quoting"],
            "complete_quoted": has_evidence and all(any(set(option) <= found["quoted"] for option in group["alternatives"])
                                                    for group in reference["evidence_groups"]),
            "citations_where_reference_has_none": 0 if has_evidence else len(assessment["evidence"]),
            "handed_off": bool((entry.get("agent") or {}).get("handed_off")),
        }
    return scores


def totals(scores):
    tally, by_status = Counter(), defaultdict(Counter)
    for facts in scores.values():
        tally["components"] += 1
        tally["status_correct"] += facts["status_correct"]
        for key in ("anchors", "anchors_found", "anchors_quoted", "citations", "citations_matched", "citations_quoting",
                    "unverified", "citations_where_reference_has_none", "handed_off"):
            tally[key] += facts[key]
        tally["with_reference_evidence"] += facts["has_reference_evidence"]
        tally["complete"] += facts["complete"]
        tally["complete_quoted"] += facts["complete_quoted"]
        by_status[facts["reference_status"]]["components"] += 1
        by_status[facts["reference_status"]]["status_correct"] += facts["status_correct"]
        by_status[facts["reference_status"]][f"answered:{facts['status']}"] += 1
    low, high = wilson(tally["status_correct"], tally["components"])
    return {**dict(tally), "status_interval_95": [low, high],
            "by_reference_status": {status: dict(by_status[status]) for status in STATUSES if status in by_status}}


def paired(base, other):
    """Compare two systems on the components both ran."""
    shared = sorted(base.keys() & other.keys())
    fixed = [key for key in shared if other[key]["status_correct"] and not base[key]["status_correct"]]
    broken = [key for key in shared if base[key]["status_correct"] and not other[key]["status_correct"]]
    return {"shared_components": len(shared), "fixed": fixed, "broken": broken,
            "net": len(fixed) - len(broken), "sign_test_p": sign_test(len(fixed), len(broken)),
            "anchors_found_change": sum(other[key]["anchors_found"] - base[key]["anchors_found"] for key in shared),
            "complete_change": sum(other[key]["complete"] - base[key]["complete"] for key in shared),
            "citations_change": sum(other[key]["citations"] - base[key]["citations"] for key in shared)}


def majority(repeats):
    """{component_id: whether most of the repeats got the status right}. A tie counts as wrong."""
    return {component_id: 2 * sum(scores[component_id]["status_correct"] for scores in repeats) > len(repeats)
            for component_id in repeats[0]}


def paired_repeats(first, second, family_of=None):
    """Compare two systems that each ran several times on the same components.

    Returns the difference in statuses correct for every run of the first against every run of the
    second, the components only one of them gets right by majority of its runs with the sign test on
    those, and the mean difference by trial. Nothing here is an interval: repeats of one component are
    not independent draws, and components of one trial share a SAP.
    """
    right = lambda scores: sum(facts["status_correct"] for facts in scores.values())
    differences = sorted(right(a) - right(b) for a in first for b in second)
    ours, theirs = majority(first), majority(second)
    only_first = sorted(key for key in ours if ours[key] and not theirs[key])
    only_second = sorted(key for key in ours if theirs[key] and not ours[key])
    result = {"run_pairs": len(differences), "difference_min": differences[0], "difference_max": differences[-1],
              "difference_mean": round(sum(differences) / len(differences), 1),
              "run_pairs_where_first_leads": sum(value > 0 for value in differences),
              "only_first_right": only_first, "only_second_right": only_second,
              "sign_test_p": round(sign_test(len(only_first), len(only_second)), 3)}
    if family_of:
        def mean_right(repeats, family_id):
            return sum(sum(facts["status_correct"] for key, facts in scores.items() if family_of[key] == family_id)
                       for scores in repeats) / len(repeats)
        result["by_trial"] = {family_id: round(mean_right(first, family_id) - mean_right(second, family_id), 1)
                              for family_id in dict.fromkeys(family_of.values())}
    return result


def ratio(top, bottom):
    return f"{top}/{bottom} ({top / bottom:.0%})" if bottom else f"{top}/{bottom}"


def markdown(results):
    partition = results.get("partition", "development")
    lines = [f"# Run comparison: {partition.replace('_', '-')} partition", "",
             *(["An exploratory comparison made after the single evaluation of December 2, 2026. These trials were open "
                "when the systems compared here were built, so it is not a second evaluation.", ""] if partition != "development" else []),
             "| System | Components | Status correct | 95% interval, one run | Anchors found | Complete evidence | Citations matched "
             "| Unverified | Citations where the reference has none | Handed to reviewer |",
             "| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |"]
    for label, item in results["systems"].items():
        low, high = item["status_interval_95"]
        interval = f"{low:.0%} to {high:.0%}" if low is not None else ""
        lines.append(f"| {label} | {item['components']} | {ratio(item['status_correct'], item['components'])} | {interval} | "
                     f"{ratio(item['anchors_found'], item['anchors'])} | {ratio(item['complete'], item['with_reference_evidence'])} | "
                     f"{ratio(item['citations_matched'], item['citations'])} | {item['unverified']} | "
                     f"{item['citations_where_reference_has_none']} | {item['handed_off']} |")
    if "families_by_system" in results:
        lines += ["", "These systems did not run the same components, so the rows in each per-system table describe different "
                      "sets and are not comparable. Each paired row under \"Against\" uses only the components both systems ran."]
    lines += ["", "The interval treats the components as independent. Components of one trial share a SAP, so the true "
                  "uncertainty is wider.", "", "## Evidence, three measures kept apart", "",
              "| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) "
              "| Quotations verified in the cited passage | Verified quotations that overlap no reference passage |",
              "| --- | --- | --- | --- | ---: |"]
    for label, item in results["systems"].items():
        verified = item["citations"] - item["unverified"]
        lines.append(f"| {label} | {ratio(item['anchors_found'], item['anchors'])} | {ratio(item['anchors_quoted'], item['anchors'])} | "
                     f"{ratio(verified, item['citations'])} | {verified - item['citations_quoting']} |")
    lines += ["", "The passage level credits a quotation that sits in the reference passage without touching the reference "
                  "anchor. The quotation level does not. Neither says whether the quoted words carry the claim: a quotation "
                  "that overlaps no reference passage may be a valid alternative or may be irrelevant, and a person has to "
                  "decide which. `benchmark/adjudication.py` lists those links.",
              "", "Quotations verified is a passage-level check here: the quotation is whole words of the passage the link "
                  "cites. `benchmark/evaluate.py` reports the page-level check, which also accepts a quotation found elsewhere "
                  "on the cited page.",
              "", "## Status correct by reference status", "",
              "| System | " + " | ".join(STATUSES) + " |", "| --- | " + " | ".join("---" for _ in STATUSES) + " |"]
    for label, item in results["systems"].items():
        cells = [ratio(item["by_reference_status"][status]["status_correct"], item["by_reference_status"][status]["components"])
                 if status in item["by_reference_status"] else "" for status in STATUSES]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    if results["comparisons"]:
        first = next(iter(results["systems"]))
        lines += ["", f"## Against {first}", "",
                  "| System | Shared components | Fixed | Broken | Net | Sign test p | Anchors found | Complete evidence | Citations |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for label, item in results["comparisons"].items():
            lines.append(f"| {label} | {item['shared_components']} | {len(item['fixed'])} | {len(item['broken'])} | "
                         f"{item['net']:+d} | {item['sign_test_p']:.2f} | {item['anchors_found_change']:+d} | "
                         f"{item['complete_change']:+d} | {item['citations_change']:+d} |")
        for label, item in results["comparisons"].items():
            lines += ["", f"### {label}", "", "Fixed: " + (", ".join(item["fixed"]) or "none"), "",
                      "Broken: " + (", ".join(item["broken"]) or "none")]
    return "\n".join(lines) + "\n"


def compare(manifest, runs, pdfs=None, partition="development"):
    """runs: [(label, family_id, path)]. Returns per-system totals, per-component scores, and paired comparisons.

    A label and family given twice is refused: the second file would silently replace the first. Systems
    that ran different components are still compared, on the shared ones, and `families_by_system` then
    records which families each system ran.
    """
    require_unique(runs)
    families = {family["family_id"]: family for family in manifest["families"] if family["partition"] == partition}
    saps, references, per_system, ran = {}, {}, defaultdict(dict), defaultdict(list)
    for label, family_id, path in runs:
        if family_id not in families:
            raise ValueError(f"{family_id} is not a {partition.replace('_', '-')} family")
        if family_id not in references:
            path_to_references = ROOT / "benchmark" / partition / family_id / "reference-annotations.jsonl"
            references[family_id] = {record["component_id"]: record for record in read_jsonl(path_to_references)}
            if pdfs and family_id in pdfs:
                saps[family_id] = sap_sources(families[family_id], pdfs[family_id])
        entries = load_run(path)
        require_complete(entries, references[family_id], str(path))
        if family_id in saps:
            same_extractor(entries, str(path))
        per_system[label].update(component_scores(entries, references[family_id], saps.get(family_id)))
        ran[label].append(family_id)
    labels = list(per_system)
    results = {"partition": partition, "systems": {label: totals(per_system[label]) for label in labels},
               "comparisons": {label: paired(per_system[labels[0]], per_system[label]) for label in labels[1:]},
               "components": {label: per_system[label] for label in labels}}
    if any(per_system[label].keys() != per_system[labels[0]].keys() for label in labels[1:]):
        # Recorded only when the populations differ, so a comparison on equal populations reads as before.
        results["families_by_system"] = {label: sorted(ran[label]) for label in labels}
    return results


def triples(values, name):
    out = []
    for value in values or []:
        parts = value.split(":", 2)
        if len(parts) != 3 or not all(parts):
            raise ValueError(f"{name} takes LABEL:FAMILY_ID:PATH, got {value!r}")
        out.append((parts[0], parts[1], Path(parts[2])))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", action="append", required=True, help="LABEL:FAMILY_ID:PATH to a run file. Repeat as needed.")
    parser.add_argument("--pdf", action="append", help="FAMILY_ID:PATH to the original SAP PDF, to verify quotations")
    parser.add_argument("--out-json", type=Path)
    parser.add_argument("--out-md", type=Path)
    parser.add_argument("--partition", default="development", choices=("development", "held_out"))
    parser.add_argument("--after-the-evaluation", action="store_true",
                        help="Required with the held-out partition. The report then says it is an exploratory comparison "
                             "made after the single evaluation, on trials that were open by then")
    args = parser.parse_args()
    if args.partition != "development" and not args.after_the_evaluation:
        parser.error("The held-out evaluation ran once. A comparison on those trials is exploratory: pass --after-the-evaluation")
    try:
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        pdfs = {}
        for value in args.pdf or []:
            family_id, _, path = value.partition(":")
            if not family_id or not path:
                raise ValueError(f"--pdf takes FAMILY_ID:PATH, got {value!r}")
            pdfs[family_id] = Path(path)
        results = compare(manifest, triples(args.run, "--run"), pdfs, args.partition)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")
    report = markdown(results)
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
