"""The two-pass LLM with reviewed examples: what it is shown comes from other trials, and its record is the baseline's."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

from traceability.exemplars import INSTRUCTIONS, likeness, read_examples, run_exemplars, select, shown
from traceability.llm_baseline import ANSWER_FORMAT
from traceability.llm_baseline import INSTRUCTIONS as BASE

from conftest import METHOD, entry, findings
from test_agent import FAMILY, METHOD_QUOTE, PAGES, RULES

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)")["component"]


def example(family, name, kind, label, status, reason="The SAP names it.", endpoint=None):
    return {"family_id": family, "component_id": f"{family}:{name}", "output_type": "table",
            "component": {"kind": kind, "label": label,
                          "context": {"population": None, "endpoint": endpoint, "visit": None, "treatment_groups": [], "surrounding_labels": []}},
            "reviewed": {"status": status, "rationale": reason, "open_questions": [], "convention_ids": []}}


EXAMPLES = [example("OTHER", "ls", "table_row", "LS mean (SE)", "supported"),
            example("OTHER", "median", "table_row", "Median", "supported"),
            example("OTHER", "mean", "table_row", "Mean (SD)", "supported"),
            example("OTHER", "column", "table_column", "Placebo (N=XX)", "partially_supported", "The SAP does not say which count heads the column."),
            example("OTHER", "title", "title", "Listing of visits", "not_found_in_supplied_sap"),
            example("TEST", "same-trial", "table_row", "Change from baseline, LS mean (SE)", "partially_supported")]


def test_examples_come_from_other_trials_most_alike_first_with_both_sides_of_the_hard_call():
    chosen = select(EXAMPLES, COMPONENT, "TEST", count=3)
    # The same trial's example is the most alike and is never shown.
    assert all(item["family_id"] != "TEST" for item in chosen) and chosen[0]["component_id"] == "OTHER:ls"
    # The three most alike are all supported, so the least alike gives its place to the best partially supported one.
    assert [item["reviewed"]["status"] for item in chosen] == ["supported", "supported", "partially_supported"]
    assert likeness(COMPONENT, EXAMPLES[0]) > likeness(COMPONENT, EXAMPLES[1]) > likeness(COMPONENT, EXAMPLES[4])
    assert select(EXAMPLES, COMPONENT, "TEST", count=10) == select(EXAMPLES, COMPONENT, "TEST", count=5)  # no more than there are
    assert select([EXAMPLES[-1]], COMPONENT, "TEST") == []
    # The model sees the label, its context, and the reviewer's decision, and no SAP text.
    assert set(shown(EXAMPLES[3])) == {"output_type", "kind", "label", "context", "reviewed_status", "reviewer_reason",
                                       "reviewer_open_questions", "display_conventions_applied"}
    assert INSTRUCTIONS.startswith(BASE) and "They say nothing about this SAP." in INSTRUCTIONS


class Client:
    def __init__(self, first):
        self.first, self.calls = first, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.calls.append(request)
        text = json.dumps(self.first) if len(self.calls) == 1 else json.dumps({"slots": [], "question": ""})
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn", model=request["model"],
                               usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 10}))


def test_a_run_sends_the_examples_with_the_component_and_writes_the_two_pass_record():
    first = {**findings("supported"), "rationale": "The SAP prescribes LS means and standard errors.",
             "evidence": [{"page": METHOD[1], "quote": METHOD_QUOTE}], "open_questions": [], "convention_ids": []}
    client = Client(first)
    result = list(run_exemplars(FAMILY, [COMPONENT], PAGES, RULES, EXAMPLES, client, "claude-opus-5-5", "medium", count=3))[0]
    request = client.calls[0]
    assert request["output_config"] == {"effort": "medium", "format": ANSWER_FORMAT} and request["system"][0]["text"] == INSTRUCTIONS
    sent = json.loads(request["messages"][0]["content"])
    # "Mean (SD)" shares a word with the label and "Median" does not, so it comes second, and the third place goes to the other side.
    assert [item["label"] for item in sent["reviewed_examples"]] == ["LS mean (SE)", "Mean (SD)", "Placebo (N=XX)"]
    assert "same-trial" not in request["messages"][0]["content"] and sent["component"]["label"] == COMPONENT["label"]
    assert result["mapping"]["assessment"]["status"] == "supported" and result["baseline"]["model_calls"] == 2
    assert result["exemplars"]["shown"] == [{"component_id": "OTHER:ls", "status": "supported"}, {"component_id": "OTHER:mean", "status": "supported"},
                                            {"component_id": "OTHER:column", "status": "partially_supported"}]


def test_the_examples_file_is_made_from_the_development_trials_only(tmp_path):
    spec = importlib.util.spec_from_file_location("make_examples", ROOT / "benchmark" / "make_examples.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    made = list(module.examples(manifest))
    development = {family["family_id"] for family in manifest["families"] if family["partition"] == "development"}
    assert made and {item["family_id"] for item in made} <= development
    path = tmp_path / "examples.jsonl"
    path.write_text("".join(json.dumps(item) + "\n" for item in made), encoding="utf-8")
    assert read_examples(path) == made
    # No quotation or passage of a SAP is copied into an example.
    assert all(set(item["reviewed"]) == {"status", "rationale", "open_questions", "convention_ids"} for item in made)
