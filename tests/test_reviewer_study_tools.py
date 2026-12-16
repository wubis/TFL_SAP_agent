"""The tools of the deferred reviewer study: what counts as timed, and which components a crossover plan draws on.

The cases come from an outside review of December 16, 2026. No reviewer time has been measured or published.
"""

import importlib.util
import json
import sys
from pathlib import Path

from traceability.review import ReviewStore

from conftest import entry

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "benchmark" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_pending_component_is_not_timed_and_a_save_without_a_duration_adds_no_time(tmp_path, entries):
    effort = load("reviewer_effort")
    store = ReviewStore(tmp_path / "reviews.jsonl", entries)
    first, second, third = (item["mapping"]["mapping_id"] for item in entries)
    store.save(first, "accept", elapsed_seconds=40, reviewer="R1", condition="with_proposals")
    store.save(first, "pending", elapsed_seconds=20, reviewer="R1", condition="with_proposals")  # put back to pending
    store.save(second, "accept", reviewer="R1", condition="with_proposals")                       # the page sent no usable duration
    store.save(second, "accept", elapsed_seconds=90, reviewer="R1", condition="with_proposals")
    store.save(third, "reject", reviewer="R1", condition="with_proposals")                        # decided, and never timed
    summary = effort.effort(entries, ReviewStore(tmp_path / "reviews.jsonl", entries))
    assert summary["decisions"] == {"accept": 1, "correct": 0, "reject": 1, "pending": 1}
    # Only the second component has both a standing decision and a duration. It is 90 seconds, with no zero averaged in.
    assert summary["time"] == {"components_timed": 1, "total_minutes": 1.5, "median_minutes_per_component": 1.5,
                               "mean_minutes_per_component": 1.5, "saves_without_a_duration": 2}
    assert summary["by_condition"]["with_proposals"]["decisions"] == {"accept": 1}


def test_a_duration_that_is_not_a_finite_number_is_not_counted(tmp_path, entries):
    effort = load("reviewer_effort")
    store = ReviewStore(tmp_path / "reviews.jsonl", entries)
    first = entries[0]["mapping"]["mapping_id"]
    store.save(first, "accept", elapsed_seconds=30)
    with store.timing_path.open("a", encoding="utf-8") as handle:  # events another program might have written
        for value in ("12", True, -5, float("nan")):
            handle.write(json.dumps({"event": "saved", "mapping_id": first, "elapsed_seconds": value}) + "\n")
    summary = effort.effort(entries, store)
    assert summary["time"]["total_minutes"] == 0.5 and summary["time"]["saves_without_a_duration"] == 4


def test_a_save_without_a_condition_is_reported_as_not_recorded(tmp_path, entries):
    effort = load("reviewer_effort")
    store = ReviewStore(tmp_path / "reviews.jsonl", entries)
    first, second, _ = (item["mapping"]["mapping_id"] for item in entries)
    store.save(first, "accept", elapsed_seconds=60)  # a session without a plan writes no condition
    store.save(second, "accept", elapsed_seconds=120, reviewer="R1", condition="without_proposals")
    summary = effort.effort(entries, store)
    assert sorted(summary["by_condition"]) == ["not_recorded", "without_proposals"]
    assert summary["by_condition"]["not_recorded"]["components_timed"] == 1 and summary["by_condition"]["not_recorded"]["total_minutes"] == 1.0


def run_with_a_constructed_shell():
    run = [entry(f"c{number}", "table_row", f"Row {number}") for number in range(8)]
    for number, item in enumerate(run):
        item["component"]["shell_id"] = "TEST-CHALLENGE" if number >= 6 else ("TEST-TABLE-1", "TEST-LISTING-1")[number % 2]
    return run


def test_the_crossover_draw_leaves_out_constructed_shells():
    plan_module = load("crossover_plan")
    run = run_with_a_constructed_shell()
    marks = {"TEST-TABLE-1": "authentic", "TEST-LISTING-1": "authentic", "TEST-CHALLENGE": "constructed"}
    kept, dropped = plan_module.authentic(run, marks)
    assert dropped == 2 and all(item["component"]["shell_id"] != "TEST-CHALLENGE" for item in kept) and len(kept) == 6
    assert plan_module.authentic(run, {}) == (run, 0)  # a shell the manifest does not know is kept
    types = {"TEST-TABLE-1": "table", "TEST-LISTING-1": "listing", "TEST-CHALLENGE": "table"}
    plan = plan_module.build_plan(kept, types, ["R1", "R2"], 6, seed=3)
    assert plan["shell_types"] == {"listing": 3, "table": 3} and not any("c6" in name or "c7" in name for name in plan["order"]["R1"])


def test_the_command_records_how_many_constructed_components_it_left_out(tmp_path, monkeypatch, capsys):
    plan_module = load("crossover_plan")
    run = run_with_a_constructed_shell()
    path = tmp_path / "run.jsonl"
    path.write_text("".join(json.dumps(item) + "\n" for item in run), encoding="utf-8")
    shells = [{"document_id": "TEST-TABLE-1", "type": "table", "authenticity": "authentic"},
              {"document_id": "TEST-LISTING-1", "type": "listing", "authenticity": "authentic"},
              {"document_id": "TEST-CHALLENGE", "type": "table", "authenticity": "constructed"}]
    (tmp_path / "data").mkdir()
    (tmp_path / "data/source-manifest.json").write_text(json.dumps({"families": [{"family_id": "TEST", "shells": shells}]}), encoding="utf-8")
    monkeypatch.setattr(plan_module, "ROOT", tmp_path)
    command = ["crossover_plan.py", "--run", str(path), "--reviewers", "R1", "R2", "--per-reviewer", "6"]
    monkeypatch.setattr(sys, "argv", command)
    plan_module.main()
    plan = json.loads(capsys.readouterr().out)
    assert plan["constructed_components_left_out"] == 2 and plan["shell_types"] == {"listing": 3, "table": 3}
    monkeypatch.setattr(sys, "argv", [*command, "--include-constructed"])
    plan_module.main()
    plan = json.loads(capsys.readouterr().out)
    assert plan["constructed_components_left_out"] == 0 and plan["shell_types"] == {"listing": 3, "table": 3}
    assert any("c6" in name or "c7" in name for name in plan["order"]["R1"])
