"""Probe the conflict check on a fictional SAP whose answers are known.

The development trials cannot show whether the check tells a rule that governs a component from one
that only looks like it: they hold few conflicts and no labelled traps. This probe holds both. Seven
components state a value the fictional SAP overrules, two of them beside an exception that is stated
for something else. Eleven are traps, where the SAP gives another value for another population,
endpoint, visit, or analysis, names an exception that covers the component, says the same thing in
other words, or says nothing. Each case goes through the same call and the same checks the agent and
the two-pass baseline use.

    python3 benchmark/conflict_probe.py --repeats 3 --out-json results/conflict-probe/results.json \
      --out-md results/conflict-probe/report.md

Credentials come from the environment (ANTHROPIC_API_KEY). The SAP and the cases are in
benchmark/conflict-probe/ and are fictional, so prompts and results can be stored and shared.
A probe of eighteen cases written by the people who wrote the check shows how the check behaves on
these patterns. It is not an estimate of how often real SAPs produce them.
"""

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traceability import budget  # noqa: E402
from traceability.claude_assessor import DEFAULT_MODEL  # noqa: E402
from traceability.conflicts import check_conflicts  # noqa: E402
from traceability.llm_baseline import TextOnly  # noqa: E402
from traceability.parallel import ordered_map  # noqa: E402
from traceability.sap_text import Sap  # noqa: E402

FOLDER = ROOT / "benchmark" / "conflict-probe"


def load(folder=FOLDER):
    """The fictional SAP and the cases. Every supporting quotation must be on the page it cites."""
    source = json.loads((folder / "sap.json").read_text(encoding="utf-8"))
    sap = Sap({"document_id": source["document_id"], "version": source["version"]},
              [(item["page"], item["page"], item["text"], "pdf_text") for item in source["pages"]])
    cases = json.loads((folder / "cases.json").read_text(encoding="utf-8"))["cases"]
    for case in cases:
        if case["expect"] not in ("conflict", "no_conflict"):
            raise ValueError(f"{case['case_id']}: expect must be conflict or no_conflict")
        for item in case["support"]:
            if sap.check(item["page"], item["quote"])[0] != "verified":
                raise ValueError(f"{case['case_id']}: the supporting quotation is not on SAP page {item['page']}")
    if len({case["case_id"] for case in cases}) != len(cases):
        raise ValueError("Case IDs must be unique")
    return sap, cases


def probe_case(case, sap, client, model, effort, log=None, on_usage=None, before_call=None):
    """One call of the conflict check for one case. Returns what was found and whether it is what the case expects."""
    pool, evidence = {}, []
    for number, item in enumerate(case["support"], 1):
        _, passage = sap.cite(item["page"], item["quote"], number)
        pool[passage["passage_id"]] = passage
        evidence.append({"passage_id": passage["passage_id"], "quote": item["quote"]})
    component = {**case["component"], "component_id": f"PROBE:{case['case_id']}"}
    decision = {"status": "supported", "rationale": "The SAP supports this component.", "evidence": evidence,
                "open_questions": []}
    if before_call is not None:
        before_call()
    conflicts, record, _, _ = check_conflicts(component, case["output_type"], decision, pool, TextOnly(sap), client,
                                              model, effort, log, on_usage)
    found = "conflict" if conflicts else "no_conflict"
    kept = ("slot", "label_value", "sap_value", "relation", "page", "quote", "governs", "scope_page", "scope_quote",
            "set_aside_because")
    return {"case_id": case["case_id"], "type": case["type"], "expect": case["expect"], "found": found,
            "correct": found == case["expect"], "usable_answer": record["usable_answer"],
            "differences_set_aside": record["differences_not_verified"],
            "slots": [{key: slot.get(key) for key in kept if key in slot} for slot in record["slots"]]}


def run(sap, cases, client, model, effort, repeats=1, workers=1, log=None, on_usage=None, stop=None, before_call=None):
    """Every case, `repeats` times. Returns one record per call, in order."""
    jobs = [case for case in cases for _ in range(repeats)]
    return list(ordered_map(lambda case: probe_case(case, sap, client, model, effort, log, on_usage, before_call),
                            jobs, workers, stop))


def summarize(records, cases, model, effort, repeats):
    by_case = {case["case_id"]: [record for record in records if record["case_id"] == case["case_id"]] for case in cases}
    rows = [{"case_id": case["case_id"], "type": case["type"], "expect": case["expect"], "why": case["why"],
             "label": case["component"]["label"], "calls": len(by_case[case["case_id"]]),
             "correct": sum(record["correct"] for record in by_case[case["case_id"]]),
             "found": [record["found"] for record in by_case[case["case_id"]]],
             "differences_set_aside": sum(record["differences_set_aside"] for record in by_case[case["case_id"]])}
            for case in cases]
    reasons = Counter(reason for record in records for slot in record["slots"] for reason in slot.get("set_aside_because") or [])

    def tally(expect):
        chosen = [record for record in records if record["expect"] == expect]
        return {"calls": len(chosen), "correct": sum(record["correct"] for record in chosen),
                "cases": sum(row["expect"] == expect for row in rows),
                "cases_correct_every_time": sum(row["expect"] == expect and row["correct"] == row["calls"] for row in rows)}

    return {"model": model, "effort": effort, "repeats": repeats, "calls": len(records),
            "calls_not_made": len(cases) * repeats - len(records),
            "without_a_usable_answer": sum(not record["usable_answer"] for record in records),
            "true_conflicts": tally("conflict"), "traps": tally("no_conflict"),
            "differences_set_aside_by_check": dict(reasons), "cases": rows, "records": records}


def markdown(results):
    conflicts, traps = results["true_conflicts"], results["traps"]
    lines = ["# Conflict check probe", "",
             f"{len(results['cases'])} cases on a fictional SAP, {results['repeats']} calls each, "
             f"`{results['model']}` at {results['effort']} effort. "
             "The SAP and the cases are in `benchmark/conflict-probe/`.", "",
             f"- True conflicts reported: {conflicts['correct']} of {conflicts['calls']} calls. "
             f"{conflicts['cases_correct_every_time']} of {conflicts['cases']} cases were reported on every call.",
             f"- Traps left alone: {traps['correct']} of {traps['calls']} calls. "
             f"{traps['cases_correct_every_time']} of {traps['cases']} cases were left alone on every call.",
             f"- Calls without a usable answer: {results['without_a_usable_answer']}.",
             "- Differences the model reported that a check set aside: "
             + (", ".join(f"{name} {count}" for name, count in sorted(results["differences_set_aside_by_check"].items())) or "none") + ".",
             "", "| Case | Label | What it tests | Expected | Found on each call |", "| --- | --- | --- | --- | --- |"]
    for row in results["cases"]:
        lines.append(f"| {row['case_id']} | {row['label']} | {row['type']} | {row['expect']} | {', '.join(row['found'])} |")
    lines += ["", "The cases were written by the authors of the check. The probe shows how the check behaves on these "
                  "patterns. It does not estimate how often real SAPs produce them.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=os.environ.get("TRACEABILITY_MODEL", DEFAULT_MODEL))
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--repeats", type=int, default=3, help="Calls per case")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--log", type=Path, help="Append the full prompt, output, and usage of every call")
    parser.add_argument("--out-json", type=Path)
    parser.add_argument("--out-md", type=Path)
    budget.add_arguments(parser)
    args = parser.parse_args()
    import anthropic
    try:
        sap, cases = load()
        spend = budget.Budget(args.model, args.max_usd, args.usd_per_mtok)
        records = run(sap, cases, anthropic.Anthropic(), args.model, args.effort, args.repeats, args.workers, args.log,
                      spend.add, spend.exhausted, spend.check)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    except TypeError as exc:
        if "authentication method" not in str(exc):
            raise
        parser.exit(1, "Anthropic credentials are missing. Set ANTHROPIC_API_KEY.\n")
    results = {**summarize(records, cases, args.model, args.effort, args.repeats), **spend.report()}
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(markdown(results), encoding="utf-8")
    print(markdown(results))


if __name__ == "__main__":
    main()
