"""What the development of the systems has seen of the held-out references, and the freeze that follows.

The held-out references are kept from everyone who tunes the systems. On December 1, 2026 a
reviewer's changes file, which names the new status and the reason for some held-out records, was read
in the session that develops the systems. benchmark/exposure-record.json records that: when it
happened, which components were named, and the state the systems were frozen in afterwards. This
script and the checks that use it carry out the policy in that record.

1. The files every system runs are frozen. Their fingerprint is in the record. A test fails when one
   of them changes, until the change is entered in the record with its reason and the fingerprint is
   updated. A change is entered only when a person requires it for a reason that does not come from
   held-out content.
2. The held-out report gives every measure three times: for all components, for the components named
   in the record, and for the components that were not exposed. The comparison between systems that
   the project reports as its result is the one on the components that were not exposed.

    python3 benchmark/exposure.py                # check that the systems are as frozen
    python3 benchmark/exposure.py --fingerprint  # print the fingerprint of the files every system runs
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = "benchmark/exposure-record.json"
# The code every system runs on every SAP, and the conventions every system is sent.
SYSTEM_FILES = (
    "traceability/retrieval.py", "traceability/hybrid.py", "traceability/agent.py", "traceability/conflicts.py",
    "traceability/sap_text.py", "traceability/quotes.py", "traceability/rubric.py", "traceability/llm_baseline.py",
    "traceability/claude_assessor.py", "traceability/assessment.py", "traceability/mapping.py", "traceability/pages.py",
    "traceability/parallel.py", "traceability/budget.py", "benchmark/display-conventions.json",
)
EXPOSED, UNSEEN = "exposed to development", "not exposed to development"


def fingerprint(root=ROOT):
    """SHA-256 over the names and contents of the files every system runs."""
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


def freeze_problems(root=ROOT):
    """Reasons the systems are not in the state the record froze. Empty when they are, or when there is no record."""
    record = load(root)
    if record is None:
        return []
    frozen, now = record["system_freeze"]["fingerprint"], fingerprint(root)
    if frozen == now:
        return []
    return ["A file every system runs has changed since the systems were frozen after held-out records were exposed. "
            f"Enter the change and its reason under changes_after_exposure in {RECORD}, and set system_freeze.fingerprint "
            f"to {now}. Make such a change only when a person requires it for a reason that does not come from held-out content"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fingerprint", action="store_true", help="Print the fingerprint of the files every system runs")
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
