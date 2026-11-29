"""Write the development results the demo and the report read, from saved run files.

A specification file names the runs: several repeats of each system, plus ablations. This script scores
every run with the rules of score_development_mappings.py, averages the repeats, and writes one JSON
file and one Markdown file. Keyword search is run here, since it costs nothing.

    python3 benchmark/development_report.py --spec results/development-2026-11-29/spec.json \
      --runs-root runs --pdf NCT03469934:SAP_001.pdf --pdf NCT02128555:tarva.pdf --pdf ISRCTN12368131:april.pdf \
      --out-json results/development-latest.json --out-md results/development-2026-11-29/report.md

Each run folder holds `<system>-<family>-run.jsonl` for every development family. Development
families only. Held-out references are never read here.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.compare_runs import STATUSES, component_scores, paired_repeats, require_complete  # noqa: E402
from benchmark.score_development_mappings import same_extractor, sap_sources  # noqa: E402
from benchmark.score_development_retrieval import coverage  # noqa: E402
from traceability.retrieval import read_components, retrieve_components, trial_name  # noqa: E402
from traceability.review import load_run, read_jsonl  # noqa: E402


def cell(values, total):
    """A count averaged over repeats, with each repeat kept."""
    return {"mean": round(sum(values) / len(values), 1) if len(set(values)) > 1 else values[0], "total": total, "runs": values}


def score_folder(folder, system, families, references, saps):
    """{component_id: facts} for one run folder, across the development families."""
    scores = {}
    for family_id in families:
        path = folder / f"{system}-{family_id}-run.jsonl"
        entries = load_run(path)
        require_complete(entries, references[family_id], str(path))
        if saps.get(family_id):
            same_extractor(entries, str(path))
        scores.update(component_scores(entries, references[family_id], saps.get(family_id)))
    for component_id, facts in scores.items():
        facts["component_id"] = component_id
    return scores


def totals(scores, keep=lambda facts: True):
    chosen = [facts for facts in scores.values() if keep(facts)]
    return {"components": len(chosen), "status": sum(facts["status_correct"] for facts in chosen),
            "anchors": sum(facts["anchors"] for facts in chosen), "anchors_found": sum(facts["anchors_found"] for facts in chosen),
            "with_evidence": sum(facts["has_reference_evidence"] for facts in chosen),
            "complete": sum(facts["complete"] for facts in chosen), "citations": sum(facts["citations"] for facts in chosen),
            "unverified": sum(facts["unverified"] for facts in chosen),
            "anchors_quoted": sum(facts["anchors_quoted"] for facts in chosen),
            "complete_quoted": sum(facts["complete_quoted"] for facts in chosen),
            "citations_quoting": sum(facts["citations_quoting"] for facts in chosen)}


def summarize(repeats, keep=lambda facts: True):
    """Cells for a system from its repeats."""
    rows = [totals(scores, keep) for scores in repeats]
    first = rows[0]
    return {"components": first["components"],
            "status": cell([row["status"] for row in rows], first["components"]),
            "anchors": cell([row["anchors_found"] for row in rows], first["anchors"]),
            "complete": cell([row["complete"] for row in rows], first["with_evidence"]),
            "unverified": {"mean": round(sum(row["unverified"] for row in rows) / len(rows), 1), "runs": [row["unverified"] for row in rows]},
            "citations": cell([row["citations"] for row in rows], None),
            # Evidence at the quotation level, and the quotations no reference passage accounts for.
            "quoted": cell([row["anchors_quoted"] for row in rows], first["anchors"]),
            "complete_quoted": cell([row["complete_quoted"] for row in rows], first["with_evidence"]),
            "verified": {"runs": [f"{row['citations'] - row['unverified']}/{row['citations']}" for row in rows]},
            "unaccounted": cell([row["citations"] - row["unverified"] - row["citations_quoting"] for row in rows], None)}


def build(spec, runs_root, manifest, pdfs):
    families = {family["family_id"]: family for family in manifest["families"] if family["partition"] == "development"}
    missing = sorted(families.keys() - pdfs.keys())
    if missing:
        raise ValueError(f"Give --pdf for every development family. Missing: {', '.join(missing)}")
    references, saps, inventory = {}, {}, {}
    for family_id, family in families.items():
        folder = ROOT / "benchmark" / "development" / family_id
        references[family_id] = {record["component_id"]: record for record in read_jsonl(folder / "reference-annotations.jsonl")}
        inventory[family_id] = list(read_components(folder / "components.jsonl"))
        saps[family_id] = sap_sources(family, pdfs[family_id])

    # Keyword search: BM25 over the same passages, top 10, no judgment.
    keyword = Counter()
    for family_id, family in families.items():
        results = {item["component_id"]: item
                   for item in retrieve_components(family, pdfs[family_id], inventory[family_id], 10, ocr=True)}
        found = coverage(references[family_id], results, 10)
        keyword.update({"anchors_found": found["matched_citation_anchors"], "anchors": found["total_citation_anchors"],
                        "complete": found["complete_components"], "with_evidence": found["components_with_citations"]})

    repeats = {key: [score_folder(runs_root / name, key, families, references, saps) for name in system["runs"]]
               for key, system in spec["systems"].items()}
    headline = [{"key": "keyword_search", "label": "Keyword search (BM25, top 10)", "runs": 1, "status": None,
                 "anchors": cell([keyword["anchors_found"]], keyword["anchors"]),
                 "complete": cell([keyword["complete"]], keyword["with_evidence"]), "unverified": None}]
    for key, system in spec["systems"].items():
        summary = summarize(repeats[key])
        headline.append({"key": key, "label": system["label"], "runs": len(system["runs"]), **summary,
                         "status_range": [min(summary["status"]["runs"]), max(summary["status"]["runs"])]})

    any_scores = next(iter(repeats.values()))[0]
    family_of = {record_id: family_id for family_id, records in references.items() for record_id in records}
    # Each system against every system listed before it: run against run, by majority answer, and by trial.
    keys = list(spec["systems"])
    comparisons = [{"first": spec["systems"][later]["label"], "second": spec["systems"][earlier]["label"],
                    **paired_repeats(repeats[later], repeats[earlier], family_of)}
                   for position, later in enumerate(keys) for earlier in keys[:position]]
    counts = Counter(facts["reference_status"] for facts in any_scores.values())
    by_status = {"statuses": [{"key": status, "components": counts[status]} for status in STATUSES if counts[status]],
                 "systems": [{"label": spec["systems"][key]["label"],
                              "cells": {status: summarize(repeats[key], lambda facts, status=status: facts["reference_status"] == status)["status"]
                                        for status in STATUSES if counts[status]}} for key in spec["systems"]]}

    def trial_cells(key):
        cells = {}
        for family_id in families:
            rows = [sum(facts["status_correct"] for component_id, facts in scores.items() if family_of[component_id] == family_id)
                    for scores in repeats[key]]
            cells[family_id] = cell(rows, len(references[family_id]))
        return cells

    by_trial = {"trials": [{"key": family_id, "label": trial_name(family), "components": len(references[family_id])}
                           for family_id, family in families.items()],
                "systems": [{"label": spec["systems"][key]["label"], "cells": trial_cells(key)} for key in spec["systems"]]}

    ablations = []
    for item in spec.get("ablations", []):
        if "runs" in item:
            summary = summarize([score_folder(runs_root / name, item["system"], families, references, saps) for name in item["runs"]])
        else:
            summary = summarize(repeats[item["system"]])
        ablations.append({"label": item["label"], "note": item["note"], "status": summary["status"], "anchors": summary["anchors"],
                          "complete": summary["complete"]})

    labels = {component["component_id"]: component for components in inventory.values() for component in components}
    shell_types = {shell["document_id"]: shell.get("type") or "other" for family in families.values() for shell in family["shells"]}
    type_of = {component_id: shell_types.get(component["shell_id"], "other") for component_id, component in labels.items()}
    type_counts = Counter(type_of[component_id] for component_id in any_scores)
    order = [name for name in ("table", "figure", "listing") if type_counts[name]] + sorted(type_counts.keys() - {"table", "figure", "listing"})

    def of_type(name):
        return lambda facts, name=name: type_of[facts["component_id"]] == name

    by_type = {"types": [{"key": name, "components": type_counts[name]} for name in order],
               "systems": [{"label": spec["systems"][key]["label"],
                            "status": {name: summarize(repeats[key], of_type(name))["status"] for name in order},
                            "anchors": {name: summarize(repeats[key], of_type(name))["anchors"] for name in order}}
                           for key in spec["systems"]]}
    agent_runs = repeats.get("agent", [])
    failures = []
    for component_id in any_scores:
        answers = [scores[component_id]["status"] for scores in agent_runs]
        wrong = sum(not scores[component_id]["status_correct"] for scores in agent_runs)
        if agent_runs and 2 * wrong > len(agent_runs):
            component = labels[component_id]
            failures.append({"component_id": component_id, "label": component["label"], "kind": component["kind"],
                             "trial": trial_name(families[family_of[component_id]]),
                             "reference_status": any_scores[component_id]["reference_status"], "agent": answers})
    failures.sort(key=lambda item: (STATUSES.index(item["reference_status"]), item["component_id"]))

    return {"generated_on": spec["generated_on"], "summary": spec["summary"], "components": len(any_scores), "trials": len(families),
            "headline": headline, "comparisons": comparisons,
            "trial_labels": {family_id: trial_name(family) for family_id, family in families.items()},
            "by_reference_status": by_status, "by_trial": by_trial, "by_output_type": by_type,
            "ablations": ablations,
            "history": spec.get("history", []), "failures": failures, "notes": spec["notes"],
            "settings": spec.get("settings", {})}


def show(item):
    if item is None:
        return "no judgment"
    runs = f" (runs: {', '.join(map(str, item['runs']))})" if len(item["runs"]) > 1 else ""
    total = f"/{item['total']}" if item.get("total") else ""
    return f"{item['mean']}{total}{runs}"


def markdown(results):
    lines = ["# Development results", "", results["summary"], "",
             f"{results['components']} components from {results['trials']} development trials. Generated {results['generated_on']}. "
             "The held-out trials have not been run.", "",
             "## The three systems", "",
             "| System | Runs | Support statuses correct | Reference passages found | Components with all required evidence | Quotations not verified |",
             "| --- | ---: | --- | --- | --- | --- |"]
    for system in results["headline"]:
        unverified = "none cited" if system["unverified"] is None else f"{system['unverified']['mean']} (runs: {', '.join(map(str, system['unverified']['runs']))})"
        lines.append(f"| {system['label']} | {system['runs']} | {show(system['status'])} | {show(system['anchors'])} | "
                     f"{show(system['complete'])} | {unverified} |")
    lines += ["", results["notes"]["headline"], "", "## How far the comparison can be trusted", "",
              "| Comparison | Statuses correct, range over runs | Difference, each run against each run | "
              "Components only the first gets right | Components only the second gets right | Sign test p | Mean difference by trial |",
              "| --- | --- | --- | ---: | ---: | ---: | --- |"]
    ranges = {system["label"]: system.get("status_range") for system in results["headline"]}
    for item in results["comparisons"]:
        first, second = ranges[item["first"]], ranges[item["second"]]
        trials = ", ".join(f"{results['trial_labels'][family_id]} {value:+.1f}" for family_id, value in item["by_trial"].items())
        lines.append(f"| {item['first']} against {item['second']} | {first[0]} to {first[1]} against {second[0]} to {second[1]} | "
                     f"{item['difference_min']:+d} to {item['difference_max']:+d}, mean {item['difference_mean']:+.1f}, "
                     f"first ahead in {item['run_pairs_where_first_leads']} of {item['run_pairs']} pairs | "
                     f"{len(item['only_first_right'])} | {len(item['only_second_right'])} | {item['sign_test_p']:.2f} | {trials} |")
    lines += ["", "A component counts for a system when most of its runs get the status right. The sign test is on the "
                  "components only one system gets right. No confidence interval is given. Repeated runs of one component are "
                  "not independent, and components of one trial share a SAP and its shells, so an interval that treats "
                  f"{results['components']} components as independent draws would be too narrow. With {results['trials']} "
                  "trials a bootstrap over trials has too few units to mean anything. It becomes the right tool when more "
                  "independent trials are scored.", "", results["notes"].get("uncertainty", ""),
              "", "## Evidence, three measures kept apart", "",
              "| System | Reference passages found (passage level) | Reference passages a quotation overlaps (quotation level) | "
              "Components with all required evidence, quotation level | Quotations verified on the cited page | "
              "Verified quotations that overlap no reference passage |", "| --- | --- | --- | --- | --- | --- |"]
    for system in results["headline"]:
        if system.get("quoted"):
            lines.append(f"| {system['label']} | {show(system['anchors'])} | {show(system['quoted'])} | {show(system['complete_quoted'])} | "
                         f"{', '.join(system['verified']['runs'])} | {show(system['unaccounted'])} |")
    lines += ["", "The passage level asks whether the passage a link cites, on the reference page, contains the reference "
                  "anchor. It credits a quotation that sits in that passage without touching the anchor. The quotation level "
                  "counts a link only when its quotation overlaps the anchor. Verification checks that a quotation is whole "
                  "words of the page it cites. None of the three says whether the quoted words carry the claim. A verified "
                  "quotation that overlaps no reference passage may be a valid alternative or may be irrelevant, and only a "
                  "person can say which. `benchmark/adjudication.py` lists those links for that check.",
              "", results["notes"].get("evidence", ""), "", "## Status correct, by reference answer", "",
              "| Reference answer | Components | " + " | ".join(system["label"] for system in results["by_reference_status"]["systems"]) + " |",
              "| --- | ---: | " + " | ".join("---" for _ in results["by_reference_status"]["systems"]) + " |"]
    for status in results["by_reference_status"]["statuses"]:
        lines.append(f"| {status['key']} | {status['components']} | "
                     + " | ".join(show(system["cells"][status["key"]]) for system in results["by_reference_status"]["systems"]) + " |")
    lines += ["", results["notes"]["by_reference_status"], "", "## Status correct, by trial", "",
              "| Trial | Components | " + " | ".join(system["label"] for system in results["by_trial"]["systems"]) + " |",
              "| --- | ---: | " + " | ".join("---" for _ in results["by_trial"]["systems"]) + " |"]
    for trial in results["by_trial"]["trials"]:
        lines.append(f"| {trial['label']} | {trial['components']} | "
                     + " | ".join(show(system["cells"][trial["key"]]) for system in results["by_trial"]["systems"]) + " |")
    lines += ["", results["notes"]["by_trial"], "", "## By output type", "",
              "| Output type | Components | " + " | ".join(f"{system['label']}: status | {system['label']}: passages"
                                                          for system in results["by_output_type"]["systems"]) + " |",
              "| --- | ---: | " + " | ".join("--- | ---" for _ in results["by_output_type"]["systems"]) + " |"]
    for kind in results["by_output_type"]["types"]:
        lines.append(f"| {kind['key']} | {kind['components']} | "
                     + " | ".join(f"{show(system['status'][kind['key']])} | {show(system['anchors'][kind['key']])}"
                                  for system in results["by_output_type"]["systems"]) + " |")
    lines += ["", results["notes"].get("by_output_type", ""), "", "## What each part of the agent contributes", "",
              "| Configuration | Support statuses correct | Reference passages found | What it shows |", "| --- | --- | --- | --- |"]
    for item in results["ablations"]:
        lines.append(f"| {item['label']} | {show(item['status'])} | {show(item['anchors'])} | {item['note']} |")
    lines += ["", results["notes"]["ablations"], "", "## How the numbers moved", "",
              "| Step | General-purpose LLM | Agent | What changed |", "| --- | --- | --- | --- |"]
    for item in results["history"]:
        lines.append(f"| {item['label']} | {item['llm_baseline']} | {item['agent']} | {item['note']} |")
    lines += ["", results["notes"]["history"], "", f"## Components the agent still gets wrong ({len(results['failures'])})", "",
              "| Component | Kind | Trial | Reference answer | Agent answered |", "| --- | --- | --- | --- | --- |"]
    for item in results["failures"]:
        lines.append(f"| {item['label']} | {item['kind']} | {item['trial']} | {item['reference_status']} | {', '.join(item['agent'])} |")
    lines += ["", results["notes"]["failures"], ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spec", type=Path, required=True, help="JSON file naming the runs, labels, and notes")
    parser.add_argument("--runs-root", type=Path, required=True, help="Folder that holds the run folders named in the specification")
    parser.add_argument("--pdf", action="append", required=True, help="FAMILY_ID:PATH to the original SAP PDF. Repeat for each family")
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path)
    args = parser.parse_args()
    try:
        pdfs = {}
        for value in args.pdf:
            family_id, _, path = value.partition(":")
            if not family_id or not path:
                raise ValueError(f"--pdf takes FAMILY_ID:PATH, got {value!r}")
            pdfs[family_id] = Path(path)
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        results = build(json.loads(args.spec.read_text(encoding="utf-8")), args.runs_root, manifest, pdfs)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(markdown(results), encoding="utf-8")
    print(markdown(results))


if __name__ == "__main__":
    main()
