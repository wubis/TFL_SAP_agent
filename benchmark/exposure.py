"""What the development of the systems has seen of the held-out references, and the freeze that follows.

The held-out references are kept from everyone who tunes the systems. On December 1, 2026 a
reviewer's changes file, which names the new status and the reason for some held-out records, was read
in the session that develops the systems. benchmark/exposure-record.json records that: when it
happened, which components were named, and the state the systems were frozen in afterwards. This
script and the checks that use it carry out the policy in that record.

1. Everything that can change how a system behaves is frozen: the code the systems import, the shell
   readers, the display conventions, the schema, the pinned dependencies, and the evaluation settings.
   Their fingerprint is in the record. A test fails when one of them changes, until the change is
   entered in the record with its reason and the fingerprint is updated. A change is entered only
   when a person requires it for a reason that does not come from held-out content.
2. The held-out report gives every measure for all components and for three groups: the components
   whose answers were exposed, the components whose answers were not directly exposed, and the trial
   in which no answer was exposed. That holds for the mapping measures, for citation verification,
   and for keyword retrieval.
3. The components whose answers were not directly exposed are not an independent held-out set. Most
   of them share a trial, a SAP, and its analysis rules with exposed components. The trial with no
   exposed answer is the closest to independent, and it is one trial. A fresh trial family, annotated
   by people who do not tune the systems, would be the independent test.

    python3 benchmark/exposure.py                # check that the systems are as frozen
    python3 benchmark/exposure.py --fingerprint  # print the fingerprint of the frozen files
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = "benchmark/exposure-record.json"
# Everything that can change how a system behaves. The modules are every one the systems' entry points
# import, directly or through another module, plus the shell readers. tests/test_exposure.py checks that.
SYSTEM_ENTRY_POINTS = ("agent", "llm_baseline", "retrieval", "hybrid", "assessment", "claude_assessor", "shell_pipeline")
SYSTEM_FILES = (
    "traceability/retrieval.py", "traceability/hybrid.py", "traceability/agent.py", "traceability/conflicts.py",
    "traceability/sap_text.py", "traceability/quotes.py", "traceability/rubric.py", "traceability/llm_baseline.py",
    "traceability/claude_assessor.py", "traceability/assessment.py", "traceability/mapping.py", "traceability/pages.py",
    "traceability/parallel.py", "traceability/budget.py", "traceability/provenance.py", "traceability/shell_pipeline.py",
    "traceability/anb020_shells.py", "traceability/dev_shells.py",
    "benchmark/display-conventions.json",       # the conventions every system is sent
    "benchmark/evaluation-config.draft.json",   # the model, the effort, and the limits each system runs with
    "schemas/traceability.schema.json",         # what a record may hold
    "requirements.txt",                         # the pinned dependencies
)
EXPOSED = "answers exposed to development"
NOT_DIRECT = "answers not directly exposed"
CLEAN_TRIAL = "trial with no exposed answer"
GROUPS = (EXPOSED, NOT_DIRECT, CLEAN_TRIAL)


def fingerprint(root=ROOT):
    """SHA-256 over the names and contents of the frozen files."""
    digest = hashlib.sha256()
    for name in SYSTEM_FILES:
        digest.update(name.encode("utf-8") + b"\0" + (Path(root) / name).read_bytes() + b"\0")
    return digest.hexdigest()


def load(root=ROOT):
    """The exposure record, or None when the checkout has none."""
    path = Path(root) / RECORD
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def exposed_components(root=ROOT, partition="held_out"):
    """IDs of the components of one partition whose reference answers were exposed to development."""
    record = load(root)
    if record is None:
        return set()
    return {component_id for event in record["exposures"] if event["partition"] == partition
            for component_id in event["component_ids"]}


def groups(component_ids, exposed):
    """The exposure groups of each component of one trial, as {component ID: [group names]}.

    A component whose answer was exposed is in the first group. Every other component is in the second.
    When no answer of the trial was exposed, its components are also in the third.
    """
    component_ids = list(component_ids)
    touched = any(component_id in exposed for component_id in component_ids)
    return {component_id: [EXPOSED] if component_id in exposed else [NOT_DIRECT, *([] if touched else [CLEAN_TRIAL])]
            for component_id in component_ids}


def freeze_problems(root=ROOT):
    """Reasons the systems are not in the state the record froze. Empty when they are, or when there is no record."""
    record = load(root)
    if record is None:
        return []
    frozen, now = record["system_freeze"]["fingerprint"], fingerprint(root)
    if frozen == now:
        return []
    return ["A file that can change how a system behaves has changed since the systems were frozen after held-out records were exposed. "
            f"Enter the change and its reason under changes_after_exposure in {RECORD}, and set system_freeze.fingerprint "
            f"to {now}. Make such a change only when a person requires it for a reason that does not come from held-out content"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fingerprint", action="store_true", help="Print the fingerprint of the frozen files")
    args = parser.parse_args()
    if args.fingerprint:
        print(fingerprint())
        return
    problems = freeze_problems()
    if problems:
        sys.exit("\n".join(problems))
    record = load()
    print("No exposure is recorded." if record is None else
          f"The systems are as frozen on {record['system_freeze']['date']}. "
          f"{len(exposed_components())} held-out components are recorded as exposed.")


if __name__ == "__main__":
    main()
