"""Apply a reviewer's status changes to the reference annotations of one partition.

A reviewer who checked the reference answers writes a file of changes, one entry per component whose
status they changed:

    {"reviewer": "Name", "date": "YYYY-MM-DD", "note": "...",
     "changes": [{"partition": "development", "component_id": "...", "from": "...", "to": "...",
                  "reason": "...", "annotator_tags": [...]}, ...]}

This script applies the entries for one partition and leaves every other record as it is.

    python3 benchmark/apply_review.py --partition development --changes review.json            # check only
    python3 benchmark/apply_review.py --partition development --changes review.json --write    # apply

Each changed record takes the reviewer's status and reason, is marked reviewed with a note naming the
reviewer and the date, and keeps the reviewer's judged challenge tags. The record must still satisfy
the schema, so the script refuses a change it cannot apply as given:

- A record whose current status is not the entry's "from" is refused, so the file is never applied to
  references it was not written against.
- A not-found status drops the record's evidence, evidence groups, and open questions.
- Supported and partially supported need evidence, and partially supported and needs review need an
  open question. When the record lacks what its new status needs, give it in the entry, or in a
  supplement file passed with --supplement, as "evidence", "evidence_groups", and "open_questions".
  A supplement entry replaces those fields of the record.
- A supported status drops open questions that were written for the old status.
- After the changes, each family's records must pass the checks of benchmark/validate_calibration.py:
  every evidence passage is named in an evidence group and the other way round, a passage ID has one
  location and quote, pages lie inside the SAP, and a display convention is approved and within its
  scope. A supplement whose evidence and evidence groups do not agree is refused here.

Nothing is written unless every entry for the partition applies. The files are then replaced together:
if one of them cannot be written, those already replaced are put back. With --write the partition's part of
the changes file is also saved as benchmark/<partition>/review-<date>.json, so the record of who
changed what stays with the references. Then run benchmark/challenge_tags.py --write for the derived
tags, benchmark/validate_calibration.py for each family, and benchmark/sign_off.py.

Whoever applies the held-out entries must be someone who is not tuning the agent: the held-out
references are not opened during development.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark.validate_calibration import approved_conventions, check_records  # noqa: E402
from traceability.review import read_jsonl  # noqa: E402

STATUSES = ("supported", "partially_supported", "not_found_in_supplied_sap", "needs_review")
JUDGED = ("paraphrased_label", "similar_analysis_different_population", "general_convention_with_exception")
SUPPLIED = ("evidence", "evidence_groups", "open_questions")


def family_of(component_id, families):
    """The family whose ID begins the component ID."""
    found = [family for family in families if component_id.startswith(family["family_id"] + "-")]
    if len(found) != 1:
        raise ValueError(f"{component_id}: no single family of this partition matches the component")
    return found[0]


def changed_record(record, change, reviewer, date, supplement=None):
    """The record after one change, or the reasons the change cannot be applied as given."""
    problems, assessment = [], record["assessment"]
    before, after = change.get("from"), change.get("to")
    if after not in STATUSES:
        return None, [f"unknown status {after!r}"]
    if assessment["status"] != before:
        return None, [f"the reference says {assessment['status']}, and the change was written from {before}"]
    if not str(change.get("reason") or "").strip():
        problems.append("the change gives no reason")
    tags = change.get("annotator_tags") or []
    if not set(tags) <= set(JUDGED):
        problems.append(f"annotator_tags may hold only {', '.join(JUDGED)}")
    given = {key: value for source in (change, supplement or {}) for key, value in source.items() if key in SUPPLIED}
    new = json.loads(json.dumps(record))
    assessment = new["assessment"]
    assessment["status"], assessment["rationale"] = after, " ".join(str(change.get("reason") or "").split())
    for key in ("evidence", "open_questions"):
        if key in given:
            assessment[key] = given[key]
    if "evidence_groups" in given:
        new["evidence_groups"] = given["evidence_groups"]
    if after == "not_found_in_supplied_sap":
        assessment["evidence"], new["evidence_groups"], assessment["open_questions"] = [], [], []
    if after == "supported" and "open_questions" not in given:
        assessment["open_questions"] = []
    if after in ("supported", "partially_supported") and not assessment["evidence"]:
        problems.append(f"{after} needs evidence, and the record has none. Give evidence and evidence_groups")
    if after in ("partially_supported", "needs_review") and not assessment["open_questions"]:
        problems.append(f"{after} needs an open question, and the record has none. Give open_questions")
    if assessment["convention_ids"] and after != "not_found_in_supplied_sap":
        problems.append("a display convention is recorded only with a not-found status. Remove it or keep the status")
    new["review_state"] = "reviewed"
    new["review_note"] = f"{reviewer} reviewed this record on {date} and changed its status from {before} to {after}."
    new["challenge_cases"] = [*tags, *[tag for tag in record.get("challenge_cases", []) if tag not in JUDGED]]
    if not new["challenge_cases"]:
        new.pop("challenge_cases")
    return new, problems


def write_together(files):
    """Write several files so that all of them change or none does. `files` maps each path to its new text.

    Every new file is written beside its target first, so a full disk or a refused write is met before
    any target changes. The targets are then replaced one by one. If a replacement fails, the targets
    already replaced are put back as they were.
    """
    temporary, before, replaced = {}, {}, []
    try:
        for path, text in files.items():
            temporary[path] = path.with_name(path.name + ".review-tmp")
            temporary[path].write_text(text, encoding="utf-8")
        for path in files:
            before[path] = path.read_bytes() if path.exists() else None
            os.replace(temporary[path], path)
            replaced.append(path)
    except OSError:
        for path in replaced:
            if before[path] is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(before[path])
        raise
    finally:
        for path in temporary.values():
            path.unlink(missing_ok=True)


def apply(root, changes_file, partition, write=False, supplement=None):
    """Check, and with write=True apply, every entry of one partition. Returns a report."""
    review = json.loads(Path(changes_file).read_text(encoding="utf-8"))
    reviewer, date = str(review.get("reviewer") or "").strip(), str(review.get("date") or "")
    if not reviewer or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("The changes file needs the reviewer's name and the date as YYYY-MM-DD")
    entries = [change for change in review.get("changes", []) if change.get("partition") == partition]
    if not entries:
        raise ValueError(f"The changes file has no entry for the {partition} partition")
    ids = [change["component_id"] for change in entries]
    if len(set(ids)) != len(ids):
        raise ValueError("A component appears twice in the changes file")
    extra = {}
    if supplement:
        supplied = list(read_jsonl(Path(supplement)))
        extra = {item["component_id"]: item for item in supplied}
        if len(extra) != len(supplied):
            raise ValueError("A component appears twice in the supplement")
        if not extra.keys() <= set(ids):
            raise ValueError("The supplement names a component the changes file does not change")
    manifest = json.loads((root / "data/source-manifest.json").read_text(encoding="utf-8"))
    families = [family for family in manifest["families"] if family["partition"] == partition]
    schema = json.loads((root / "schemas/traceability.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator({"$ref": "#/$defs/referenceAnnotation", "$defs": schema["$defs"]})
    grouped = {}
    for change in entries:
        grouped.setdefault(family_of(change["component_id"], families)["family_id"], []).append(change)
    report, staged = {"partition": partition, "reviewer": reviewer, "date": date, "changed": [], "refused": []}, {}
    conventions = approved_conventions(root)
    by_id = {family["family_id"]: family for family in families}
    for family_id, changes in grouped.items():
        path = root / "benchmark" / partition / family_id / "reference-annotations.jsonl"
        records = list(read_jsonl(path))
        index = {record["component_id"]: position for position, record in enumerate(records)}
        for change in changes:
            component_id = change["component_id"]
            if component_id not in index:
                report["refused"].append({"component_id": component_id, "problems": ["no reference record has this ID"]})
                continue
            new, problems = changed_record(records[index[component_id]], change, reviewer, date, extra.get(component_id))
            if new is not None:
                problems += [error.message for error in validator.iter_errors(new)]
            if problems:
                report["refused"].append({"component_id": component_id, "problems": problems})
                continue
            records[index[component_id]] = new
            report["changed"].append({"component_id": component_id, "from": change["from"], "to": change["to"],
                                      "evidence_items": len(new["assessment"]["evidence"])})
        # The whole family is checked as it would stand after the changes, since one passage ID may be
        # cited by several records and an evidence group must name exactly the passages its record cites.
        components = {item["component_id"]: item for item in read_jsonl(path.with_name("components.jsonl"))}
        try:
            check_records(by_id[family_id], components, {record["component_id"]: record for record in records}, conventions)
        except (ValueError, KeyError) as problem:
            report["refused"].append({"component_id": family_id, "problems": [f"after the changes the family's records are inconsistent: {problem}"]})
        staged[path] = records
    report["written"] = False
    if write and not report["refused"]:
        saved = root / "benchmark" / partition / f"review-{date}.json"
        files = {path: "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records) for path, records in staged.items()}
        files[saved] = json.dumps({key: review[key] for key in review if key != "changes"} | {"changes": entries},
                                  indent=2, ensure_ascii=False) + "\n"
        write_together(files)
        report["written"], report["saved_review"] = True, str(saved.relative_to(root))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--partition", choices=("development", "held_out"), required=True)
    parser.add_argument("--changes", type=Path, required=True, help="The reviewer's changes file")
    parser.add_argument("--supplement", type=Path, help="JSONL of {component_id, evidence, evidence_groups, open_questions} "
                                                       "for records that lack what their new status needs")
    parser.add_argument("--write", action="store_true", help="Apply the changes. Without it the script only checks them")
    args = parser.parse_args()
    try:
        report = apply(ROOT, args.changes, args.partition, args.write, args.supplement)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if report["refused"]:
        parser.exit(1, "Nothing was written. Resolve the refused entries and run again.\n")
    if not args.write:
        print("Every entry applies. Run again with --write to apply them.", file=sys.stderr)


if __name__ == "__main__":
    main()
