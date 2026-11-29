"""The conflict probe: fictional cases with known answers, run through the real check with a stand-in model."""

import json
from types import SimpleNamespace

from benchmark import conflict_probe


class FakeClient:
    """Answers each call with the slots queued for the label it was asked about, or with no slots."""

    def __init__(self, answers=None):
        self.answers, self.calls = answers or {}, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        label = json.loads(kwargs["messages"][0]["content"][-1]["text"])["component"]["label"]
        body = {"slots": self.answers.get(label, []), "question": ""}
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(body))], stop_reason="end_turn",
                               model=kwargs["model"], usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 10, "output_tokens": 2}))


def test_the_probe_data_is_sound_and_covers_each_kind_of_trap():
    sap, cases = conflict_probe.load()
    kinds = {case["type"] for case in cases}
    assert {"rule for another visit and endpoint", "rule for another endpoint", "rule for another population",
            "rule for another analysis", "exception that resolves the difference"} <= kinds
    assert sum(case["expect"] == "conflict" for case in cases) == 7 and sum(case["expect"] == "no_conflict" for case in cases) == 11
    # The SAP is fictional and short: it can be stored, and nothing in it names a real trial.
    assert sap.page_range() == (1, 5) and len(sap.document()) < 4000


def test_the_probe_scores_each_call_against_the_expected_answer():
    sap, cases = conflict_probe.load()
    silent = conflict_probe.run(sap, cases, FakeClient(), "claude-opus-5-5", "medium", repeats=2)
    results = conflict_probe.summarize(silent, cases, "claude-opus-5-5", "medium", 2)
    # A model that never reports a difference passes every trap and misses every conflict.
    assert results["traps"] == {"calls": 22, "correct": 22, "cases": 11, "cases_correct_every_time": 11}
    assert results["true_conflicts"] == {"calls": 14, "correct": 0, "cases": 7, "cases_correct_every_time": 0}

    rule = "Treatment group columns are labelled Velmarin 10 mg, Velmarin 20 mg, and Placebo in every table and listing"
    difference = {"slot": "treatment group label", "label_value": "Low dose", "sap_value": "Velmarin 10 mg",
                  "relation": "different", "page": 5, "quote": rule, "governs": "this_component", "scope": "Every table.",
                  "scope_page": 5, "scope_quote": "in every table and listing"}
    # The review's example: a rule for the secondary endpoints offered against a primary endpoint row.
    mistaken = {"slot": "visit", "label_value": "Week 12", "sap_value": "Week 24", "relation": "different", "page": 2,
                "quote": "Secondary endpoints are assessed at Week 24", "governs": "another_population_endpoint_visit_or_analysis",
                "scope": "Stated for the secondary endpoints.", "scope_page": 2, "scope_quote": "Secondary endpoints are assessed at Week 24"}
    client = FakeClient({"Low dose (N=XX)": [difference], "Week 12": [mistaken]})
    records = {record["case_id"]: record for record in conflict_probe.run(sap, cases, client, "claude-opus-5-5", "medium")}
    assert records["conflict-group-label"]["found"] == "conflict" and records["conflict-group-label"]["correct"]
    trap = records["trap-other-visit"]
    assert trap["found"] == "no_conflict" and trap["correct"] and trap["differences_set_aside"] == 1
    assert trap["slots"][0]["set_aside_because"] == ["governs_this_component"]
    report = conflict_probe.markdown(conflict_probe.summarize(list(records.values()), cases, "claude-opus-5-5", "medium", 1))
    assert "Differences the model reported that a check set aside: governs_this_component 1." in report
