"""Compare development runs component by component.

Each run is scored against the development references with the same rules as
score_development_mappings.py. The report gives, per labelled system: support-status accuracy with a
95% Wilson interval, accuracy by reference status, anchors found, complete evidence, citations
matched, and unverified quotations. Every system after the first is then compared with the first on
the components both ran: which components it fixed, which it broke, and an exact two-sided sign test
on the discordant pairs. With 82 components, a difference of a few components is within noise, and
the test says so.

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

from benchmark.score_development_mappings import (matched_reference_ids, same_extractor, sap_sources,  # noqa: E402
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
        matched, hits, unverified = matched_reference_ids(assessment, reference, sources)
        has_evidence = bool(expected["evidence"])
        scores[component_id] = {
            "reference_status": expected["status"], "status": assessment["status"],
            "status_correct": assessment["status"] == expected["status"],
            "anchors": len(expected["evidence"]), "anchors_found": len(matched),
            "has_reference_evidence": has_evidence,
            "complete": has_evidence and all(any(set(option) <= matched for option in group["alternatives"])
                                             for group in reference["evidence_groups"]),
            "citations": len(assessment["evidence"]), "citations_matched": hits, "unverified": unverified,
            "citations_where_reference_has_none": 0 if has_evidence else len(assessment["evidence"]),
            "handed_off": bool((entry.get("agent") or {}).get("handed_off")),
        }
    return scores


def totals(scores):
    tally, by_status = Counter(), defaultdict(Counter)
    for facts in scores.values():
        tally["components"] += 1
        tally["status_correct"] += facts["status_correct"]
        for key in ("anchors", "anchors_found", "citations", "citations_matched", "unverified",
                    "citations_where_reference_has_none", "handed_off"):
            tally[key] += facts[key]
        tally["with_reference_evidence"] += facts["has_reference_evidence"]
        tally["complete"] += facts["complete"]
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


def ratio(top, bottom):
    return f"{top}/{bottom} ({top / bottom:.0%})" if bottom else f"{top}/{bottom}"


def markdown(results):
    lines = ["# Run comparison: development partition", "",
             "| System | Components | Status correct | 95% interval | Anchors found | Complete evidence | Citations matched "
             "| Unverified | Citations where the reference has none | Handed to reviewer |",
             "| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |"]
    for label, item in results["systems"].items():
        low, high = item["status_interval_95"]
        interval = f"{low:.0%} to {high:.0%}" if low is not None else ""
        lines.append(f"| {label} | {item['components']} | {ratio(item['status_correct'], item['components'])} | {interval} | "
                     f"{ratio(item['anchors_found'], item['anchors'])} | {ratio(item['complete'], item['with_reference_evidence'])} | "
                     f"{ratio(item['citations_matched'], item['citations'])} | {item['unverified']} | "
                     f"{item['citations_where_reference_has_none']} | {item['handed_off']} |")
    lines += ["", "## Status correct by reference status", "",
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


def compare(manifest, runs, pdfs=None):
    """runs: [(label, family_id, path)]. Returns per-system totals, per-component scores, and paired comparisons."""
    families = {family["family_id"]: family for family in manifest["families"] if family["partition"] == "development"}
    saps, references, per_system = {}, {}, defaultdict(dict)
    for label, family_id, path in runs:
        if family_id not in families:
            raise ValueError(f"{family_id} is not a development family")
        if family_id not in references:
            path_to_references = ROOT / "benchmark" / "development" / family_id / "reference-annotations.jsonl"
            references[family_id] = {record["component_id"]: record for record in read_jsonl(path_to_references)}
            if pdfs and family_id in pdfs:
                saps[family_id] = sap_sources(families[family_id], pdfs[family_id])
        entries = load_run(path)
        require_complete(entries, references[family_id], str(path))
        if family_id in saps:
            same_extractor(entries, str(path))
        per_system[label].update(component_scores(entries, references[family_id], saps.get(family_id)))
    labels = list(per_system)
    return {"systems": {label: totals(per_system[label]) for label in labels},
            "comparisons": {label: paired(per_system[labels[0]], per_system[label]) for label in labels[1:]},
            "components": {label: per_system[label] for label in labels}}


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
    args = parser.parse_args()
    try:
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        pdfs = {}
        for value in args.pdf or []:
            family_id, _, path = value.partition(":")
            if not family_id or not path:
                raise ValueError(f"--pdf takes FAMILY_ID:PATH, got {value!r}")
            pdfs[family_id] = Path(path)
        results = compare(manifest, triples(args.run, "--run"), pdfs)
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
