"""Fixed-passage LLM: one model call per component, reading only SAP passages that code chose before the call.

The agent in retrieved context (python3 -m traceability.agent --context retrieved) is never sent the
whole SAP. It starts from keyword candidates and chooses what to read next. This module is the plain
call under the same limit. The instructions, the answer format, the record rules, and the quotation
check are those of traceability.llm_baseline, unchanged. There are no tools, no retry, and no conflict
check. The question it answers: with the same amount of reading, does the agent's own choice of what
to read next beat a fixed choice?

The passages are chosen in one of three ways, one per run.

  --passages N        The first N passages of the BM25 ranking for the component, the ranking the
                      agent's first candidates come from. N=8 is the agent's first view.
  --match-count RUN   As many passages as the agent had been shown when it finished the component in
                      RUN, taken from the top of the same ranking. Same amount of reading, fixed choice.
  --replay RUN        The passages the agent had been shown in RUN. Same passages, one call, no loop.

RUN is a run file of the agent in retrieved context. What the agent was shown is read from its trace:
the first candidates in the "started" step, then the passages of each lookup whose result was sent
back. The loop accepts an answer given in the same model call as a lookup. That lookup's passages are
in the loop's pool and in the run file's candidates, but the model answered before it was sent them,
so they are left out here. --match-count is refused when the agent's first candidates are not the top
of this module's ranking, as in a run with a reranker. --replay takes such a run.

    python3 -m traceability.fixed_passages --family FAMILY_ID --pdf sap.pdf --ocr \\
      --components benchmark/development/FAMILY_ID/components.jsonl --replay runs/agent-run.jsonl \\
      --log runs/fixed-log.jsonl --summary runs/fixed-summary.json > runs/fixed-run.jsonl

The model reads the chosen passages grouped by page, under the page markers of the whole-SAP document.
Each quotation is then checked against the full text of the page it cites. That is the rule of the
baseline and of the agent in full context, and the scorers read the entry the same way. A quotation of
SAP text that was not sent still counts when it is on the cited page.

The agent in retrieved context is checked against the passage it cites. The two checks differ in one
case. Segmentation drops a line of page furniture or a contents line inside a paragraph, so the
passage joins words that the page keeps apart. A quotation across that join is in the passage and is
not on the page. Each entry counts the passages sent that have such a join
(passages_not_whole_on_page). When the count is zero, the two checks agree on every quotation taken
from one passage.

This is not one of the systems that were evaluated on December 2, 2026, and it changes none of their
files. Credentials come from the environment (ANTHROPIC_API_KEY). Reference annotations are never read.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import anthropic
from jsonschema import Draft202012Validator

from traceability import budget
from traceability.agent import SapIndex
from traceability.claude_assessor import DEFAULT_MODEL
from traceability.llm_baseline import ask, numbers, summarize, to_entry
from traceability.parallel import ordered_map
from traceability.provenance import run_settings
from traceability.quotes import find_whole
from traceability.retrieval import EXTRACTOR, ROOT, extract_pages, read_components, select_family
from traceability.review import load_run
from traceability.rubric import conventions_for

SELECTIONS = ("first_passages", "match_count", "replay")
AGENT_AMOUNTS = ("agent_passages_shown", "agent_words_shown")


def passage_document(index, passages):
    """The chosen passages as the document the model reads in place of the whole SAP.

    Passages are grouped by page, in page order and in SAP order within a page, under the page markers
    Sap.document() writes, so a page number means the same in both documents. The first line says that
    other SAP text is not shown. Each passage follows a line that gives its section heading, which the
    agent is shown with every passage. Passages cut from one long paragraph overlap, so some words
    appear twice, as they do for the agent.
    """
    sap = index.sap
    place = {passage["passage_id"]: number for number, passage in enumerate(index.passages)}
    pages = {}
    for passage in sorted(passages, key=lambda passage: place[passage["passage_id"]]):
        pages.setdefault(passage["page"], []).append(passage)
    parts = [f"SAP {sap.sap_id}, version {sap.version}. Selected passages of the SAP, grouped by page. "
             "Other text of the SAP is not shown. Pages are numbered within the SAP."]
    for page in sorted(pages):
        note = " (text recognized from a scanned page)" if sap.method.get(page) == "ocr" else ""
        body = "\n\n".join(
            (f"--- Passage. Section: {passage['section']} ---" if passage["section"] else "--- Passage. Section not identified ---")
            + f"\n{passage['text']}" for passage in pages[page])
        parts.append(f"=== SAP page {page}{note} ===\n{body}")
    return "\n\n".join(parts)


def first_step(entry):
    """The "started" step of one agent entry, which lists the first candidates.

    Refused: an entry the agent did not write in retrieved context, and a trace without that step.
    """
    trace = entry.get("agent")
    if not isinstance(trace, dict) or trace.get("context") != "retrieved":
        raise ValueError("it was not run by the agent in retrieved context")
    started = next((step for step in trace.get("steps", []) if step.get("type") == "started"), None)
    if started is None:
        raise ValueError("its trace does not record the first candidates")
    return started


def shown_to_agent(entry):
    """IDs of the SAP passages the agent was sent while it worked on one component, in the order sent.

    The first candidates go out with the first model call. What a lookup returned goes out with the
    next model call. A lookup with no model call after it was never answered: the loop accepted an
    answer from the same call, or it stopped there. Its passages are in the loop's pool and in the
    entry's retrieval.candidates, and the model did not read them, so they are left out. When every
    lookup was answered, the result is the loop's pool. A later step such as the audit can also add a
    passage to retrieval.candidates that the agent never saw. So the trace is read.

    Refused as well: a trace whose steps and whose list of lookups disagree.
    """
    started, trace = first_step(entry), entry["agent"]
    steps = trace["steps"][trace["steps"].index(started) + 1:]
    lookups = [[passage["passage_id"] for passage in step["returned"]] for step in steps if step.get("type") == "lookup"]
    if lookups != [list(lookup["returned"]) for lookup in trace["lookups"]]:
        raise ValueError("its steps and its lookups disagree")
    sent, waiting = list(started["candidates"]), []
    for step in steps:
        if step.get("type") == "model_call":
            sent, waiting = sent + waiting, []
        elif step.get("type") == "lookup":
            waiting += [passage["passage_id"] for passage in step["returned"]]
    return list(dict.fromkeys(sent))


def read_agent_run(path, family, index):
    """Read a run file of the agent in retrieved context.

    Returns {component ID: (component record, passage IDs shown, number of first candidates)}. The first
    candidates are the first of the passage IDs.

    Refused: a run of another trial or SAP, an entry that the agent did not write in retrieved context,
    a run cut by another version of extraction, and a passage that this extraction of the SAP does not
    hold with the same text.
    """
    known = {passage["passage_id"]: passage["text"] for passage in index.passages}
    shown = {}
    for entry in load_run(path):
        component, retrieval = entry["component"], entry["retrieval"]
        component_id, settings = component["component_id"], entry.get("run_settings") or {}
        if (component["family_id"] != family["family_id"] or retrieval.get("sap_id") != index.sap_id
                or retrieval.get("sap_version") != index.version):
            raise ValueError(f"{path.name}: {component_id} was run on another trial or SAP")
        if settings.get("extractor", EXTRACTOR) != EXTRACTOR:
            raise ValueError(f"{path.name}: the run was cut by extractor {settings['extractor']}, and this one is {EXTRACTOR}")
        try:
            passage_ids, first = shown_to_agent(entry), len(dict.fromkeys(first_step(entry)["candidates"]))
        except (KeyError, TypeError) as problem:
            raise ValueError(f"{path.name}: {component_id}: its trace cannot be read ({problem!r})") from problem
        except ValueError as problem:
            raise ValueError(f"{path.name}: {component_id}: {problem}") from problem
        recorded = {passage["passage_id"]: passage.get("text") for passage in retrieval["candidates"]}
        for passage_id in passage_ids:
            if passage_id not in known or recorded.get(passage_id, known[passage_id]) != known[passage_id]:
                raise ValueError(f"{path.name}: {component_id}: passage {passage_id} is not in this extraction of the SAP")
        shown[component_id] = (component, passage_ids, first)
    return shown


def words(passages):
    """Words in the texts of the passages. Words that two overlapping passages share count twice."""
    return sum(len(passage["text"].split()) for passage in passages)


def choose(family, components, index, selection, count=None, shown=None):
    """Choose every component's passages before any model call. Returns {component ID: record}.

    first_passages: the first `count` passages of the BM25 ranking for agent.component_query, which is
    what SapIndex.first_candidates returns. match_count: the same ranking, cut at the number of
    passages the agent had been shown. replay: the passages the agent had been shown, in that order.
    `shown` is what read_agent_run returns. The ranking holds only passages that share a term with the
    query, so fewer passages than asked for can be sent. Each record gives both numbers. For the two
    selections that read an agent run, it also gives the passages and the words the agent was shown.

    Refused: a component of another trial or SAP, a component the agent run does not hold, and a
    component whose record in the agent run differs from the one given here. match_count also refuses
    a component whose first candidates in the agent run are not the top of this ranking. That agent
    started from another ranking, and the comparison would then mix two rankings.
    """
    if selection not in SELECTIONS:
        raise ValueError(f"Unknown selection {selection!r}")
    if selection == "first_passages" and (not isinstance(count, int) or count < 1):
        raise ValueError("--passages must be positive")
    shells = {shell["document_id"]: shell for shell in family["shells"]}
    by_id = {passage["passage_id"]: passage for passage in index.passages}
    chosen = {}
    for component in components:
        component_id, shell = component["component_id"], shells.get(component["shell_id"])
        if component["family_id"] != family["family_id"] or shell is None or shell["linked_sap_id"] != index.sap_id:
            raise ValueError(f"Component {component_id} does not match the selected SAP")
        if selection == "first_passages":
            chosen[component_id] = {"selection": selection, "passages_asked": count,
                                    "passages": index.first_candidates(component, count)}
            continue
        if component_id not in (shown or {}):
            raise ValueError(f"Component {component_id} is not in the agent run file")
        recorded, passage_ids, first = shown[component_id]
        if recorded != component:
            raise ValueError(f"Component {component_id} has another label or context in the agent run file")
        seen = [by_id[passage_id] for passage_id in passage_ids]
        if selection == "match_count":
            top = [passage["passage_id"] for passage in index.first_candidates(component, first)]
            if passage_ids[:first] != top:
                raise ValueError(f"Component {component_id}: the agent's first candidates in the run file are not the top of "
                                 "the BM25 ranking, so --match-count would compare two rankings. Use --replay for this run")
        chosen[component_id] = {"selection": selection, "passages_asked": len(seen),
                                "passages": index.first_candidates(component, len(seen)) if selection == "match_count" else seen,
                                "agent_passages_shown": len(seen), "agent_words_shown": words(seen)}
    return chosen


def run_fixed(family, components, index, chosen, rules, client, model, effort, log=None, workers=1, on_usage=None,
              stop=None, before_call=None):
    """Yield one run-file entry per component, in input order, in the format of the baseline.

    `chosen` is what choose returns. Each component gets one call with its passages as the document.
    The answer is recorded by llm_baseline.to_entry against the whole SAP, so a quotation is checked on
    the page it cites exactly as for the baseline. `fixed_passages` in the entry records how the
    passages were chosen, how many were sent, and their words. The words are those of the passage
    texts, and words that two overlapping passages share count twice, because they are sent twice.
    For a selection that reads an agent run it also records the passages and the words the agent was
    shown, so the two amounts of reading can be compared. `passages_not_whole_on_page` counts the
    passages sent whose text is not one continuous stretch of their page, where the page check and
    the agent's passage check can differ.
    """
    sap, run_id = index.sap, "fixed-" + uuid.uuid4().hex
    shells = {shell["document_id"]: shell for shell in family["shells"]}
    first, last = sap.page_range()
    whole = f" Searches run: read of the whole supplied SAP text, pages {first} to {last}."

    def work(component):
        shell, choice = shells[component["shell_id"]], chosen[component["component_id"]]
        constructed, passages = shell["authenticity"] == "constructed", choice["passages"]
        if before_call is not None:
            before_call()
        answer, usage, served = ask(client, model, effort, passage_document(index, passages), component, constructed,
                                    rules, log, shell.get("type"), on_usage)
        usable = {rule["convention_id"] for rule in conventions_for(rules, constructed)}
        entry = to_entry(component, answer, sap, constructed, usable, run_id)
        assessment = entry["mapping"]["assessment"]
        if assessment["status"] == "not_found_in_supplied_sap" and assessment["rationale"].endswith(whole):
            # to_entry writes the baseline's search note. This model read the chosen passages and nothing else.
            assessment["rationale"] = (assessment["rationale"][:-len(whole)]
                                       + f" Searches run: read of {len(passages)} selected passages of the supplied SAP.")
        broken = sum(find_whole(passage["text"], sap.text.get(passage["page"], "")) < 0 for passage in passages)
        entry["fixed_passages"] = {"selection": choice["selection"], "passages_asked": choice["passages_asked"],
                                   "passages_sent": len(passages), "words_sent": words(passages),
                                   **{key: choice[key] for key in AGENT_AMOUNTS if key in choice},
                                   "passages_not_whole_on_page": broken,
                                   "passage_ids": [passage["passage_id"] for passage in passages]}
        entry["baseline"].update(model_calls=1, usage=numbers(usage), served_models=[served])
        return entry

    yield from ordered_map(work, components, workers, stop)


def summarize_fixed(entries, model, effort):
    """The baseline's totals, plus the passages and words sent in all and for a mean component.

    Also given: the passages asked for, the components that were sent fewer because the ranking ran
    out, the passages whose text is not one stretch of their page, and, for a selection that reads an
    agent run, the passages and words the agent was shown.
    """
    sent = [entry["fixed_passages"] for entry in entries]
    total = lambda key: sum(item[key] for item in sent)
    passages, read = total("passages_sent"), total("words_sent")
    amounts = {key: total(key) for key in AGENT_AMOUNTS if sent and all(key in item for item in sent)}
    return {**summarize(entries, model, effort),
            "fixed_passages": {"selection": sorted({item["selection"] for item in sent}),
                               "passages_asked": total("passages_asked"),
                               "components_sent_fewer_than_asked": sum(item["passages_sent"] < item["passages_asked"] for item in sent),
                               "passages_sent": passages, "mean_passages_sent": round(passages / len(sent), 2) if sent else None,
                               "words_sent": read, "mean_words_sent": round(read / len(sent), 1) if sent else None,
                               **amounts, "passages_not_whole_on_page": total("passages_not_whole_on_page")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--family", required=True)
    parser.add_argument("--pdf", type=Path, required=True, help="Original paired SAP PDF from the source manifest")
    parser.add_argument("--components", type=Path, required=True, help="JSONL inventory of shell components")
    parser.add_argument("--ocr", action="store_true", help="Use Tesseract for SAP pages with no usable text layer")
    way = parser.add_mutually_exclusive_group(required=True)
    way.add_argument("--passages", type=int, metavar="N", help="Send the first N passages of the BM25 ranking for the component")
    way.add_argument("--match-count", type=Path, metavar="RUN",
                     help="Send as many passages as the agent had been shown in this run file, from the top of the BM25 ranking")
    way.add_argument("--replay", type=Path, metavar="RUN", help="Send the passages the agent had been shown in this run file")
    parser.add_argument("--model", default=os.environ.get("TRACEABILITY_MODEL", DEFAULT_MODEL))
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--limit", type=int, help="Only the first N components, for a trial run")
    parser.add_argument("--log", type=Path, help="Append the model, full prompt, output, and usage of every call")
    parser.add_argument("--workers", type=int, default=1,
                        help="Components processed at once. The spending limit can then be passed by the calls "
                             "in flight when it is reached, at most this many")
    budget.add_arguments(parser)
    parser.add_argument("--summary", type=Path, help="Write passages sent, citation accuracy, and usage totals to this JSON file")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.passages is not None and args.passages < 1:
        parser.error("--passages must be positive")
    agent_run = args.match_count or args.replay
    selection = "first_passages" if agent_run is None else "match_count" if args.match_count else "replay"
    try:
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        schema = json.loads((ROOT / "schemas/traceability.schema.json").read_text(encoding="utf-8"))
        rules = json.loads((ROOT / "benchmark/display-conventions.json").read_text(encoding="utf-8"))["conventions"]
        validator = Draft202012Validator({"$ref": "#/$defs/component", "$defs": schema["$defs"]})
        family = select_family(manifest, args.family)
        components = list(read_components(args.components))[:args.limit]
        if not components or not all(validator.is_valid(component) for component in components):
            raise ValueError("Expected schema-valid component records")
        index = SapIndex(family["sap"], extract_pages(family["sap"], args.pdf, ocr=args.ocr))
        # Everything is chosen and every refusal is made here, before a client exists.
        shown = read_agent_run(agent_run, family, index) if agent_run else None
        chosen = choose(family, components, index, selection, args.passages, shown)
        settings = run_settings("llm_fixed_passages", model=args.model, effort=args.effort, tools="none", retries=0,
                                ocr=args.ocr, limit=args.limit, conflict_check=False, retrieval="BM25", selection=selection,
                                passages=args.passages, agent_run=str(agent_run) if agent_run else None,
                                agent_run_sha256=hashlib.sha256(agent_run.read_bytes()).hexdigest() if agent_run else None)
        entries, spend = [], budget.Budget(args.model, args.max_usd, args.usd_per_mtok)
        try:
            for entry in run_fixed(family, components, index, chosen, rules, anthropic.Anthropic(), args.model, args.effort,
                                   args.log, args.workers, on_usage=spend.add, stop=spend.exhausted, before_call=spend.check):
                entry["run_settings"] = settings
                entries.append(entry)
                print(json.dumps(entry, ensure_ascii=False), flush=True)
        except BaseException:
            # Calls already made are paid for whether or not the run finishes.
            print(json.dumps({**spend.report(), "components_written": len(entries)}), file=sys.stderr)
            raise
        stopped = len(entries) < len(components)
        totals = {**summarize_fixed(entries, args.model, args.effort), **spend.report(),
                  "components_not_run": len(components) - len(entries)}
        report = json.dumps(totals, indent=1)
        if args.summary:
            args.summary.parent.mkdir(parents=True, exist_ok=True)
            args.summary.write_text(report + "\n", encoding="utf-8")
        print(report, file=sys.stderr)
        if stopped:
            parser.exit(2, f"Stopped at the spending limit after {len(entries)} of {len(components)} components.\n")
    except TypeError as exc:
        if "authentication method" not in str(exc):
            raise
        parser.exit(1, "Anthropic credentials are missing. Set ANTHROPIC_API_KEY.\n")
    except anthropic.AuthenticationError:
        parser.exit(1, "Anthropic credentials are missing or invalid. Set ANTHROPIC_API_KEY.\n")
    except anthropic.RateLimitError:
        parser.exit(1, "Rate limited by the Anthropic API after retries.\n")
    except anthropic.APIStatusError as exc:
        parser.exit(1, f"Anthropic API error {exc.status_code}: {exc.message}\n")
    except anthropic.APIConnectionError:
        parser.exit(1, "Could not reach the Anthropic API.\n")
    except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
