"""Two-pass LLM with reviewed examples: the model is shown how a reviewer assessed similar labels of other trials.

The mistakes the evaluated systems still make are mostly close calls about how the rule is read: whether
an unfilled count in a column header needs its own SAP sentence, or whether two things combined in one
column do. A reviewer settles those the same way from trial to trial, and a model that has never seen
the reviewer's decisions cannot know how. Here each component is sent with a few components of other
trials that a reviewer has already assessed, chosen for likeness, with the status and the reason the
reviewer recorded. Nothing else differs from the two-pass baseline: the same rubric, the same SAP text,
the same record rules, and the same second call that looks for a conflicting SAP rule.

    python3 -m traceability.exemplars --family FAMILY_ID --pdf sap.pdf --ocr --examples reviewed-examples.jsonl \\
      --components benchmark/development/FAMILY_ID/components.jsonl > runs/exemplars-run.jsonl

The examples file holds reviewed decisions, one JSON object a line. An example from the trial being
assessed is never used, so a run cannot be shown its own answers. This is not one of the systems that
were evaluated on December 2, 2026, and it changes none of their files.
"""

import argparse
import json
import os
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

import anthropic
from jsonschema import Draft202012Validator

from traceability import budget
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.llm_baseline import ANSWER_FORMAT, TextOnly, numbers, second_pass, summarize, to_entry
from traceability.llm_baseline import INSTRUCTIONS as BASE_INSTRUCTIONS
from traceability.parallel import LOG_LOCK, ordered_map
from traceability.provenance import run_settings
from traceability.retrieval import ROOT, extract_pages, read_components, select_family, tokens
from traceability.rubric import conventions_for
from traceability.sap_text import Sap

COUNT = 6
STATUSES = ("supported", "partially_supported", "not_found_in_supplied_sap", "needs_review")
INSTRUCTIONS = BASE_INSTRUCTIONS + """
The record also holds reviewed_examples: components of other trials' shells that a reviewer has already assessed
against those trials' SAPs, with the status the reviewer recorded and the reason. They show how the rule above is
applied: what counts as a detail the label states, when a general rule covers a label, and when a missing detail
leaves a label partially supported. Read them for how the reviewer reasons. They say nothing about this SAP. The
findings for this component depend only on what this SAP provides, and a label like one of the examples can have
another status here. Do not cite them and do not mention them in the rationale.
"""


def read_examples(path):
    """Reviewed examples from a JSONL file, checked for the fields the prompt uses."""
    examples = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        component, reviewed = item["component"], item["reviewed"]
        if reviewed["status"] not in STATUSES or not all(key in component for key in ("kind", "label", "context")):
            raise ValueError(f"{path}, line {number}: not a reviewed example")
        examples.append(item)
    return examples


def likeness(component, example):
    """How like the component an example is: the same kind of label first, then shared words of the label, then of its context."""
    def words(item):
        context = item["context"]
        around = [context.get("population"), context.get("endpoint"), context.get("visit"), *context.get("treatment_groups", []),
                  *context.get("surrounding_labels", [])]
        return set(tokens(item["label"])), set(tokens(" ".join(value for value in around if value)))

    def overlap(one, other):
        return len(one & other) / len(one | other) if one | other else 0.0

    (label, around), (their_label, their_around) = words(component), words(example["component"])
    return 2.0 * (component["kind"] == example["component"]["kind"]) + 3.0 * overlap(label, their_label) + overlap(around, their_around)


def select(examples, component, family_id, count=COUNT):
    """The examples shown with one component: the most like it from other trials, with both sides of the hard call.

    The call the systems miss most is between supported and partially supported, so when the most like
    examples all have one of the two, the least like of them gives its place to the best example of the other.
    When they have neither, the two least like give their places, one to each side. A substitute never takes
    the place of another substitute or of the only example of the other side, so with one place only the
    supported example is shown.
    """
    others = [example for example in examples if example["family_id"] != family_id]
    ranked = sorted(others, key=lambda example: (-likeness(component, example), example["component_id"]))
    chosen, sides, taken = ranked[:count], ("supported", "partially_supported"), set()
    for status, other in (sides, sides[::-1]):
        if any(example["reviewed"]["status"] == status for example in chosen):
            continue
        substitute = next((example for example in ranked[count:] if example["reviewed"]["status"] == status), None)
        holders = [place for place, example in enumerate(chosen) if example["reviewed"]["status"] == other]
        free = [place for place in range(len(chosen)) if place not in taken and [place] != holders]
        if substitute is not None and free:
            chosen[free[-1]] = substitute  # the least like example that can give its place
            taken.add(free[-1])
    return chosen


def shown(example):
    """An example as the model sees it: the label, its context, and what the reviewer recorded. No SAP text."""
    reviewed = example["reviewed"]
    return {"output_type": example.get("output_type"), **{key: example["component"][key] for key in ("kind", "label", "context")},
            "reviewed_status": reviewed["status"], "reviewer_reason": reviewed.get("rationale", ""),
            "reviewer_open_questions": reviewed.get("open_questions", []), "display_conventions_applied": reviewed.get("convention_ids", [])}


def ask(client, model, effort, document, component, constructed, rules, chosen, log=None, output_type=None, on_usage=None):
    """One call. The SAP sits in a cached system block, and the examples go with the component."""
    system = [{"type": "text", "text": INSTRUCTIONS}, {"type": "text", "text": document, "cache_control": {"type": "ephemeral"}}]
    payload = {"component": {key: component[key] for key in ("kind", "label", "context")}, "output_type": output_type,
               "constructed_shell": constructed, "display_conventions": conventions_for(rules, constructed),
               "reviewed_examples": [shown(example) for example in chosen]}
    messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=1)}]
    response = client.beta.messages.create(model=model, max_tokens=16000, system=system, messages=messages,
                                           output_config={"effort": effort, "format": ANSWER_FORMAT},
                                           betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    usage = response.usage.model_dump()
    if on_usage is not None:
        on_usage(usage, response.model)  # counted before anything else can fail
    text = next((block.text for block in response.content if block.type == "text"), None)
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        with LOG_LOCK, log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": round(time.time(), 3), "component_id": component["component_id"], "requested_model": model,
                                     "served_model": response.model, "effort": effort, "messages": messages,
                                     "stop_reason": response.stop_reason, "output": text, "usage": usage},
                                    ensure_ascii=False, default=str) + "\n")
    answer = None
    if response.stop_reason not in ("refusal", "max_tokens") and text is not None:
        try:
            answer = json.loads(text)
        except json.JSONDecodeError:
            answer = None
    return answer, usage, response.model


def run_exemplars(family, components, pages, rules, examples, client, model, effort, log=None, workers=1, on_usage=None, stop=None,
                  conflict_check=True, before_call=None, count=COUNT):
    """Yield one run-file entry per component, in input order, in the format of the two-pass baseline."""
    sap = Sap(family["sap"], list(pages))
    shells = {shell["document_id"]: shell for shell in family["shells"]}
    document, run_id, view = sap.document(), "exemplars-" + uuid.uuid4().hex, TextOnly(sap)

    def work(component):
        shell = shells.get(component["shell_id"])
        if component["family_id"] != family["family_id"] or shell is None or shell["linked_sap_id"] != sap.sap_id:
            raise ValueError(f"Component {component['component_id']} does not match the selected SAP")
        constructed = shell["authenticity"] == "constructed"
        chosen = select(examples, component, family["family_id"], count)
        if before_call is not None:
            before_call()
        answer, usage, served = ask(client, model, effort, document, component, constructed, rules, chosen, log, shell.get("type"), on_usage)
        usable = {rule["convention_id"] for rule in conventions_for(rules, constructed)}
        entry = to_entry(component, answer, sap, constructed, usable, run_id)
        entry["exemplars"] = {"shown": [{"component_id": example["component_id"], "status": example["reviewed"]["status"]} for example in chosen]}
        usage, models = Counter(numbers(usage)), [served]
        if conflict_check and entry["mapping"]["assessment"]["status"] in ("supported", "partially_supported"):
            if before_call is not None:
                before_call()
            entry["exemplars"]["status_before_conflict_check"] = entry["mapping"]["assessment"]["status"]
            extra, served = second_pass(entry, component, shell.get("type"), view, client, model, effort, log, on_usage)
            usage.update(numbers(extra))
            models += [served] if served not in models else []
        entry["baseline"]["model_calls"] = 2 if "conflict_check" in entry["baseline"] else 1
        entry["baseline"]["usage"] = dict(usage)
        entry["baseline"]["served_models"] = models
        return entry

    yield from ordered_map(work, components, workers, stop)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--family", required=True)
    parser.add_argument("--pdf", type=Path, required=True, help="Original paired SAP PDF from the source manifest")
    parser.add_argument("--components", type=Path, required=True, help="JSONL inventory of shell components")
    parser.add_argument("--examples", type=Path, required=True, help="JSONL of reviewed examples. Those of this family are not used")
    parser.add_argument("--count", type=int, default=COUNT, help="Examples shown with each component")
    parser.add_argument("--ocr", action="store_true", help="Use Tesseract for SAP pages with no usable text layer")
    parser.add_argument("--model", default=os.environ.get("TRACEABILITY_MODEL", DEFAULT_MODEL))
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--no-conflict-check", action="store_true", help="Skip the second call that looks for a conflicting SAP rule")
    parser.add_argument("--limit", type=int, help="Only the first N components, for a trial run")
    parser.add_argument("--log", type=Path, help="Append the prompt, output, and usage of every call")
    parser.add_argument("--workers", type=int, default=1)
    budget.add_arguments(parser)
    parser.add_argument("--summary", type=Path, help="Write totals to this JSON file")
    args = parser.parse_args()
    if min(args.workers, args.count) < 1:
        parser.error("--workers and --count must be positive")
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schemas/traceability.schema.json").read_text(encoding="utf-8"))
    rules = json.loads((ROOT / "benchmark/display-conventions.json").read_text(encoding="utf-8"))["conventions"]
    validator = Draft202012Validator({"$ref": "#/$defs/component", "$defs": schema["$defs"]})
    try:
        family = select_family(manifest, args.family)
        components = list(read_components(args.components))[:args.limit]
        if not components or not all(validator.is_valid(component) for component in components):
            raise ValueError("Expected schema-valid component records")
        examples = read_examples(args.examples)
        usable = [example for example in examples if example["family_id"] != args.family]
        if not usable:
            raise ValueError("The examples file holds no reviewed example from another trial")
    except (OSError, ValueError, KeyError) as problem:
        parser.exit(1, f"{problem}\n")
    pages = extract_pages(family["sap"], args.pdf, ocr=args.ocr)
    settings = run_settings("llm_exemplars", model=args.model, effort=args.effort, tools="none", retries=0, ocr=args.ocr, limit=args.limit,
                            conflict_check=not args.no_conflict_check, examples_shown=args.count, examples_available=len(usable),
                            example_families=sorted({example["family_id"] for example in usable}))
    entries, spend = [], budget.Budget(args.model, args.max_usd, args.usd_per_mtok)
    try:
        for entry in run_exemplars(family, components, pages, rules, usable, anthropic.Anthropic(), args.model, args.effort, args.log,
                                   args.workers, on_usage=spend.add, stop=spend.exhausted, conflict_check=not args.no_conflict_check,
                                   before_call=spend.check, count=args.count):
            entry["run_settings"] = settings
            entries.append(entry)
            print(json.dumps(entry, ensure_ascii=False), flush=True)
    finally:
        # Calls already made are paid for whether or not the run finishes.
        totals = {**summarize(entries, args.model, args.effort), "examples": {"shown": args.count, "available": len(usable)},
                  **spend.report(), "components_not_run": len(components) - len(entries)}
        report = json.dumps(totals, indent=1)
        if args.summary:
            args.summary.parent.mkdir(parents=True, exist_ok=True)
            args.summary.write_text(report + "\n", encoding="utf-8")
        print(report, file=sys.stderr)
    if len(entries) < len(components):
        parser.exit(2, f"Stopped at the spending limit after {len(entries)} of {len(components)} components.\n")


if __name__ == "__main__":
    main()
