"""Write the reviewed examples that traceability.exemplars shows the model, from the development references.

    python3 benchmark/make_examples.py --out runs/reviewed-examples-development.jsonl

Each line is one development component with the status and the reason the reviewer recorded for it. No
SAP text and no quotation is copied, only the label, its context, and the reviewer's decision. Only the
development trials are read. The held-out references are never a source of examples, so a system shown
these examples has seen no held-out answer.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def examples(manifest, root=ROOT):
    """One reviewed example for each component of the development families whose reference is signed off as reviewed."""
    for family in manifest["families"]:
        if family["partition"] != "development":
            continue
        folder = root / "benchmark" / "development" / family["family_id"]
        types = {shell["document_id"]: shell.get("type") for shell in family["shells"]}
        components = {json.loads(line)["component_id"]: json.loads(line)
                      for line in (folder / "components.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()}
        for line in (folder / "reference-annotations.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            reference = json.loads(line)
            component, assessment = components[reference["component_id"]], reference["assessment"]
            yield {"family_id": family["family_id"], "component_id": reference["component_id"], "output_type": types.get(component["shell_id"]),
                   "component": {key: component[key] for key in ("kind", "label", "context")},
                   "reviewed": {"status": assessment["status"], "rationale": assessment["rationale"],
                                "open_questions": assessment["open_questions"], "convention_ids": assessment["convention_ids"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    made = list(examples(manifest))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(example, ensure_ascii=False) + "\n" for example in made), encoding="utf-8")
    print(f"{len(made)} reviewed examples from {len({example['family_id'] for example in made})} development trials written to {args.out}")


if __name__ == "__main__":
    main()
