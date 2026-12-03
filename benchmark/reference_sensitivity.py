"""Evidence-only sensitivity to a documented reference-anchor defect, without rerunning a system.

The original report and frozen references are inputs and are never changed. Exclusion is a
conditional scenario: it assumes the named anchors could not match in the frozen extraction.
Repair bounds say how many matches could change, not what a corrected rescoring would find.
"""

import argparse
import hashlib
import json
from pathlib import Path


def analyze(report, references, family, anchors):
    anchors = set(anchors)
    known = {item["passage_id"] for record in references for item in record["assessment"]["evidence"]}
    if not anchors or not anchors <= known:
        raise ValueError("Name at least one anchor, and only anchors in the supplied references")
    affected, occurrences, blocked = [], 0, 0
    for record in references:
        found = anchors & {item["passage_id"] for item in record["assessment"]["evidence"]}
        if not found:
            continue
        affected.append(record["component_id"])
        occurrences += len(found)
        # Every alternative for at least one required group relies on an excluded anchor.
        impossible = any(all(anchors.intersection(alternative) for alternative in group["alternatives"])
                         for group in record["evidence_groups"])
        blocked += bool(impossible)

    def measures(score, retrieval=False):
        total = score["total_citation_anchors" if retrieval else "reference_anchors"]
        found = score["matched_citation_anchors" if retrieval else "matched_anchors"]
        complete, components = score["complete_components"], score["components_with_citations"]
        if found > total - occurrences or complete > components - blocked:
            raise ValueError("The report cannot support exclusion with unchanged numerators; use saved outputs to rescore")
        return {"original": {"anchors": [found, total], "complete_evidence": [complete, components]},
                "conditional_exclusion": {"anchors": [found, total - occurrences],
                                          "complete_evidence": [complete, components - blocked]},
                "anchor_only_repair_bounds": {"anchors_found": [found, min(total, found + occurrences)],
                                               "complete_components": [complete, min(components, complete + blocked)]}}

    systems = {}
    for name, body in report["systems"].items():
        systems[name] = {"all": measures(body["pooled"]["all"]), "family": measures(body["families"][family]),
                         "status_correct_unchanged": body["pooled"]["all"]["status_correct"]}
    retrieval = {}
    for name, body in report.get("retrieval", {}).items():
        retrieval[name] = [{"k": int(k), **measures(row, retrieval=True)}
                           for k, row in sorted(body["pooled"].items(), key=lambda pair: int(pair[0]))]
    return {"scope": "post-hoc evidence sensitivity; not a replacement evaluation", "family": family,
            "anchors": sorted(anchors), "affected_components": sorted(affected), "anchor_occurrences": occurrences,
            "components_unable_to_complete_under_exclusion": blocked, "systems": systems, "retrieval": retrieval,
            "assumptions": [
                "Exclusion assumes each named anchor is unmatchable in the original run's extracted text and contributed no match.",
                "Affected components with no alternative evidence group are excluded only from complete-evidence coverage denominators.",
                "Repair bounds change only the named reference anchors, leaving saved proposals, source passages, statuses and quotation verification unchanged.",
                "Bounds are possible changes, not achieved improvements. Exact corrected scores require the saved outputs and frozen extraction.",
                "The official frozen report, reference records, model code and one-run evaluation record are unchanged.",
            ]}


def markdown(result):
    lines = ["# Reference-anchor sensitivity", "", result["scope"] + ".", "",
             f"The recorded anchor affects {result['anchor_occurrences']} component-level citations and "
             f"{result['components_unable_to_complete_under_exclusion']} complete-evidence coverage opportunities.", "",
             "| System | Original anchors | Conditional exclusion | Original complete evidence | Conditional exclusion | Anchor-only repair bounds |",
             "| --- | --- | --- | --- | --- | --- |"]
    pair = lambda values: f"{values[0]}/{values[1]}"
    for name, body in result["systems"].items():
        whole = body["all"]
        old, excluded, bounds = whole["original"], whole["conditional_exclusion"], whole["anchor_only_repair_bounds"]
        lines.append(f"| {name} | {pair(old['anchors'])} | {pair(excluded['anchors'])} | "
                     f"{pair(old['complete_evidence'])} | {pair(excluded['complete_evidence'])} | "
                     f"{bounds['anchors_found'][0]}–{bounds['anchors_found'][1]} anchors; "
                     f"{bounds['complete_components'][0]}–{bounds['complete_components'][1]} complete components |")
    statuses = ", ".join(f"{name}: {body['status_correct_unchanged']}" for name, body in result["systems"].items())
    lines += ["", f"Status counts are unchanged ({statuses}). No model was rerun.", "",
              *[f"- {text}" for text in result["assumptions"]], ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--family", required=True)
    parser.add_argument("--anchor", action="append", required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    args = parser.parse_args()
    if {args.out_json.resolve(), args.out_md.resolve()} & {args.report.resolve(), args.references.resolve()}:
        parser.error("Sensitivity outputs must not overwrite either input")
    references = [json.loads(line) for line in args.references.read_text().splitlines() if line.strip()]
    result = analyze(json.loads(args.report.read_text()), references, args.family, args.anchor)
    result["inputs"] = {"report": str(args.report), "report_sha256": hashlib.sha256(args.report.read_bytes()).hexdigest(),
                        "references": str(args.references), "references_sha256": hashlib.sha256(args.references.read_bytes()).hexdigest()}
    args.out_json.write_text(json.dumps(result, indent=1) + "\n")
    args.out_md.write_text(markdown(result))


if __name__ == "__main__":
    main()
