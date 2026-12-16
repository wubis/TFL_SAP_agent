"""Input checks on saved runs, made before any of them is scored.

A scorer trusts that each run file is one system's answer to one family's components. These checks say
when that is untrue: the same system and family given twice, a component whose record differs from the
family's inventory although its ID is the same, passages cut by another extractor version, and a run
that records no served model. They read run files and component inventories. They read no reference
answer and change no score.

    python3 benchmark/run_preflight.py --run agent:NCT03469934:runs/agent-NCT03469934.jsonl \
      --run baseline:NCT03469934:runs/baseline-NCT03469934.jsonl

Development families only. The held-out gate in benchmark/evaluate.py makes the same checks itself.
Added after an outside review of December 16, 2026.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.score_development_mappings import same_extractor  # noqa: E402
from traceability.review import load_run, read_jsonl  # noqa: E402


def require_unique(runs, what="runs"):
    """Refuse the same label and family given twice. The later file would replace or double the earlier one.

    `runs` is [(label, family_id, path)].
    """
    seen = set()
    for label, family_id, _ in runs:
        if (label, family_id) in seen:
            raise ValueError(f"Two {what} were given for {label} on {family_id}")
        seen.add((label, family_id))


def canonical(record):
    """One spelling of a record, so two copies can be compared whatever the order of their keys."""
    return json.dumps(record, sort_keys=True, ensure_ascii=False)


def changed_components(entries, inventory):
    """IDs of run entries whose component record differs from the inventory record of the same ID.

    `inventory` is {component_id: record} from the family's components.jsonl. A component keeps its ID
    when its label or context is edited, so equal IDs do not show that a system saw the same task.
    An ID the inventory lacks is left to the coverage checks.
    """
    return sorted(entry["component"]["component_id"] for entry in entries
                  if entry["component"]["component_id"] in inventory
                  and canonical(entry["component"]) != canonical(inventory[entry["component"]["component_id"]]))


def served_models(entries):
    """Every model a run file records as having served a call."""
    return sorted({model for entry in entries for part in ("agent", "baseline")
                   for model in (entry.get(part) or {}).get("served_models", [])})


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def problems(runs, inventories):
    """Everything wrong with a set of run files, as sentences. `inventories` is {family_id: {component_id: record}}."""
    found = []
    try:
        require_unique(runs)
    except ValueError as exc:
        found.append(str(exc))
    for label, family_id, path in runs:
        where = f"{label} on {family_id}"
        entries = load_run(path)
        inventory = inventories[family_id]
        ids = {entry["component"]["component_id"] for entry in entries}
        if ids != inventory.keys():
            found.append(f"{where}: the run has {len(ids)} components and does not cover exactly the "
                         f"{len(inventory)} in the inventory")
        changed = changed_components(entries, inventory)
        if changed:
            found.append(f"{where}: {len(changed)} component records differ from the inventory, the first is {changed[0]}")
        try:
            same_extractor(entries, str(path))
        except ValueError as exc:
            found.append(str(exc))
        if not served_models(entries):
            found.append(f"{where}: the run records no served model")
    return found


def triples(values):
    out = []
    for value in values or []:
        parts = value.split(":", 2)
        if len(parts) != 3 or not all(parts):
            raise ValueError(f"--run takes LABEL:FAMILY_ID:PATH, got {value!r}")
        out.append((parts[0], parts[1], Path(parts[2])))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", action="append", required=True, help="LABEL:FAMILY_ID:PATH to a run file. Repeat as needed.")
    args = parser.parse_args()
    try:
        runs = triples(args.run)
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        development = {family["family_id"] for family in manifest["families"] if family["partition"] == "development"}
        inventories = {}
        for _, family_id, _ in runs:
            if family_id not in development:
                raise ValueError(f"{family_id} is not a development family")
            if family_id not in inventories:
                path = ROOT / "benchmark" / "development" / family_id / "components.jsonl"
                inventories[family_id] = {record["component_id"]: record for record in read_jsonl(path)}
        found = problems(runs, inventories)
        # The checksums say which files were checked, so a later score can be tied to them.
        for label, family_id, path in runs:
            print(json.dumps({"label": label, "family_id": family_id, "path": str(path), "sha256": sha256(path)}))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    if found:
        parser.exit(1, "The runs cannot be scored together:\n- " + "\n- ".join(found) + "\n")
    print("No problem found.")


if __name__ == "__main__":
    main()
