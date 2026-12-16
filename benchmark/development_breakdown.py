"""Three breakdowns of the development results, from committed files only. No run file, model, or SAP is read.

An outside review of December 16, 2026 asked how much the development figures rest on one trial, on one
group of labels, and on evidence that sits on a single SAP page. This script prints:

1. Status correct for each trial and run, and the mean over trials with each trial weighted equally.
   The pooled count over all components stays the reported measure. The equal-trial mean is a sensitivity
   measure beside it, and it changes no published number.
2. The development labels whose reference status is partially supported, by trial and kind of component.
3. For each component with reference evidence, the smallest number of different SAP pages that satisfies
   every evidence group, where a group may name alternative sets of anchors.

    python3 benchmark/development_breakdown.py > results/review-2026-12-16/development-breakdown.md

It reads the committed development report, and components.jsonl and reference-annotations.jsonl under
benchmark/development. It opens no other partition, and none of the systems reads its output.
"""

import argparse
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results/development-2026-12-01-reviewed/report.json"
DEVELOPMENT = ROOT / "benchmark/development"


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def read_families(folder):
    """{family_id: (components, references)} for every trial folder, checked to describe the same components."""
    families = {}
    for path in sorted(Path(folder).glob("*/reference-annotations.jsonl")):
        components, references = read_jsonl(path.with_name("components.jsonl")), read_jsonl(path)
        if sorted(item["component_id"] for item in components) != sorted(item["component_id"] for item in references):
            raise ValueError(f"{path.parent.name}: the components and the references do not name the same components")
        if len({item["component_id"] for item in components}) != len(components):
            raise ValueError(f"{path.parent.name}: a component ID is repeated")
        families[path.parent.name] = (components, references)
    if not families:
        raise ValueError(f"No trial folder with references under {folder}")
    return families


def status_by_trial(report):
    """One row per system: correct of total for each trial and run, and the equal-trial mean of the share correct.

    The equal-trial mean of a run is the plain mean of its per-trial shares, so a trial with 7 components
    counts as much as one with 64. The row's figure is the mean of that over the runs.
    """
    trials = report["by_trial"]["trials"]
    rows = []
    for system in report["by_trial"]["systems"]:
        cells = system["cells"]
        if set(cells) != {trial["key"] for trial in trials}:
            raise ValueError(f"{system['label']}: the report does not give every trial")
        runs = {len(cell["runs"]) for cell in cells.values()}
        if len(runs) != 1 or 0 in runs:
            raise ValueError(f"{system['label']}: the trials do not have the same number of runs")
        for trial in trials:
            cell = cells[trial["key"]]
            if cell["total"] != trial["components"] or not all(0 <= value <= cell["total"] for value in cell["runs"]):
                raise ValueError(f"{system['label']}, {trial['label']}: a count does not fit the trial's {trial['components']} components")
        per_run = [sum(cells[trial["key"]]["runs"][run] / trial["components"] for trial in trials) / len(trials) for run in range(runs.pop())]
        pooled = [sum(cells[trial["key"]]["runs"][run] for trial in trials) for run in range(len(per_run))]
        rows.append({"label": system["label"], "trials": {trial["key"]: cells[trial["key"]]["runs"] for trial in trials},
                     "pooled_runs": pooled, "pooled_share": sum(pooled) / len(pooled) / sum(trial["components"] for trial in trials),
                     "equal_trial_runs": per_run, "equal_trial_mean": sum(per_run) / len(per_run)})
    return rows


def partial_labels(families):
    """{(family_id, kind): Counter of labels} for the components whose reference status is partially supported."""
    groups = {}
    for family_id, (components, references) in families.items():
        by_id = {component["component_id"]: component for component in components}
        for reference in references:
            if reference["assessment"]["status"] == "partially_supported":
                component = by_id[reference["component_id"]]
                groups.setdefault((family_id, component["kind"]), Counter())[component["label"]] += 1
    return groups


def pages_needed(reference):
    """The smallest number of different SAP pages that satisfies every evidence group. 0 with no group.

    A group lists alternative sets of anchors, and any one set satisfies it. Every choice of one set for each
    group is tried, and the pages of the chosen anchors are counted once each.
    """
    pages = {item["passage_id"]: item["page"] for item in reference["assessment"]["evidence"]}
    groups = reference.get("evidence_groups") or []
    if bool(groups) != bool(pages):
        raise ValueError(f"{reference['component_id']}: evidence and evidence groups do not go together")
    if not groups:
        return 0
    for group in groups:
        if not group["alternatives"] or not all(option and set(option) <= set(pages) for option in group["alternatives"]):
            raise ValueError(f"{reference['component_id']}: an evidence group names no anchor, or one the evidence does not hold")
    return min(len({pages[anchor] for option in choice for anchor in option})
               for choice in itertools.product(*(group["alternatives"] for group in groups)))


def pages_by_trial(families):
    """{family_id: Counter of pages needed} over that trial's components. 0 counts the components with no reference evidence."""
    return {family_id: Counter(pages_needed(reference) for reference in references) for family_id, (_, references) in families.items()}


def percent(share):
    return f"{100 * share:.1f}%"


def render(report, families):
    """The Markdown text of the three breakdowns."""
    trials = report["by_trial"]["trials"]
    counted = {family_id: len(components) for family_id, (components, _) in families.items()}
    if counted != {trial["key"]: trial["components"] for trial in trials}:
        raise ValueError("The report and the development folders do not hold the same trials and component counts")
    total = sum(counted.values())
    lines = ["# Development breakdown", "",
             "Written by `benchmark/development_breakdown.py` from the committed development report of December 1, 2026 "
             "and the development components and references. It answers three questions of an outside review of "
             "December 16, 2026. Nothing here replaces a published figure.", "",
             "## Status correct by trial, and with each trial weighted equally", "",
             f"The reported measure pools all {total} components: " + ", ".join(
                 f"{trial['components']} of {trial['label']}" for trial in trials) +
             ". The last column is a sensitivity measure: the share correct is taken within each trial, and the "
             f"{len(trials)} shares are averaged. Each cell lists the runs.", "",
             "| System | " + " | ".join(f"{trial['label']}, of {trial['components']}" for trial in trials) +
             f" | All components, of {total} | Pooled share | Equal-trial mean |",
             "| --- |" + " --- |" * (len(trials) + 3)]
    for row in status_by_trial(report):
        cells = [", ".join(str(value) for value in row["trials"][trial["key"]]) for trial in trials]
        lines.append(f"| {row['label']} | " + " | ".join(cells) + f" | {', '.join(str(value) for value in row['pooled_runs'])} | "
                     f"{percent(row['pooled_share'])} | {percent(row['equal_trial_mean'])} |")
    smallest = min(trials, key=lambda trial: trial["components"])
    lines += ["", f"{smallest['label']} has {smallest['components']} components, so one label there moves its share by "
              f"{100 / smallest['components']:.1f} percentage points and the equal-trial mean by "
              f"{100 / smallest['components'] / len(trials):.1f}.", ""]

    groups = partial_labels(families)
    partial = sum(sum(group.values()) for group in groups.values())
    lines += ["## Partially supported labels by trial and kind", "",
              f"{partial} development references have the status partially supported. A number in brackets is how many "
              "components carry that label.", "",
              "| Trial | Kind | Labels | Count |", "| --- | --- | --- | --- |"]
    for trial in trials:
        kinds = sorted(kind for family_id, kind in groups if family_id == trial["key"])
        for kind in kinds:
            group = groups[trial["key"], kind]
            names = "; ".join(f"{label} ({count})" if count > 1 else label for label, count in sorted(group.items())).replace("|", "\\|")
            lines.append(f"| {trial['label']} | {kind.replace('_', ' ')} | {names} | {sum(group.values())} |")
        if not kinds:
            lines.append(f"| {trial['label']} | none | | 0 |")
    lines.append("")

    needed = pages_by_trial(families)
    sizes = sorted({size for tally in needed.values() for size in tally})
    with_evidence = sum(count for tally in needed.values() for size, count in tally.items() if size)
    several = sum(count for tally in needed.values() for size, count in tally.items() if size > 1)
    lines += ["## SAP pages needed for the reference evidence", "",
              "For each component, the smallest number of different SAP pages whose anchors satisfy every evidence group "
              "of its reference. Where a group accepts alternative anchors, the choice that needs the fewest pages is taken.", "",
              "| Pages needed | " + " | ".join(trial["label"] for trial in trials) + " | All |",
              "| --- |" + " --- |" * (len(trials) + 1)]
    for size in sizes:
        name = "No reference evidence" if size == 0 else str(size)
        row = [needed[trial["key"]][size] for trial in trials]
        lines.append(f"| {name} | " + " | ".join(str(value) for value in row) + f" | {sum(row)} |")
    lines += ["", f"{with_evidence} of {total} components have reference evidence, and {several} of those {with_evidence} "
              f"need more than one page ({percent(several / with_evidence) if with_evidence else 'none'}). The count is a "
              "property of the references. No system is told which components need several pages.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--report", type=Path, default=REPORT, help="A development report written by development_report.py")
    parser.add_argument("--development", type=Path, default=DEVELOPMENT, help="Folder with one sub-folder for each development trial")
    args = parser.parse_args()
    try:
        text = render(json.loads(args.report.read_text(encoding="utf-8")), read_families(args.development))
    except (OSError, ValueError, KeyError) as problem:
        parser.exit(1, f"{problem}\n")
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
