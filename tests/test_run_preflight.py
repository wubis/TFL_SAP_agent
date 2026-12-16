"""Input checks on run files, on fictional runs."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("run_preflight", ROOT / "benchmark/run_preflight.py")
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


def write(path, items, **extra):
    path.write_text("".join(json.dumps({**item, **extra}) + "\n" for item in items))
    return path


def test_the_same_label_and_family_twice_is_refused():
    preflight.require_unique([("a", "TEST", "x"), ("a", "TEST-2", "y"), ("b", "TEST", "z")])
    with pytest.raises(ValueError, match="Two runs were given for a on TEST"):
        preflight.require_unique([("a", "TEST", "x"), ("b", "TEST", "y"), ("a", "TEST", "z")])
    with pytest.raises(ValueError, match="Two retrieval results were given for bm25 on TEST"):
        preflight.require_unique([("bm25", "TEST", "x"), ("bm25", "TEST", "x")], "retrieval results")


def test_a_component_changed_under_the_same_id_is_found(entries):
    inventory = {item["component"]["component_id"]: copy.deepcopy(item["component"]) for item in entries}
    assert preflight.changed_components(entries, inventory) == []
    # The order of keys is not a difference.
    reordered = [{**item, "component": dict(reversed(list(item["component"].items())))} for item in entries]
    assert preflight.changed_components(reordered, inventory) == []
    entries[1]["component"]["label"] = "Per Protocol Set"
    entries[2]["component"]["context"]["visit"] = "Week 24"
    assert preflight.changed_components(entries, inventory) == ["TEST-TABLE-1:dash-note", "TEST-TABLE-1:population"]


def test_problems_lists_every_check_that_fails(entries, tmp_path):
    inventory = {"TEST": {item["component"]["component_id"]: copy.deepcopy(item["component"]) for item in entries}}
    good = write(tmp_path / "good.jsonl", entries, agent={"served_models": ["fictional-model-1"]})
    assert preflight.problems([("agent", "TEST", good)], inventory) == []
    assert preflight.served_models([{"baseline": {"served_models": ["b", "a"]}}, {"agent": None}, {}]) == ["a", "b"]
    changed = copy.deepcopy(entries)
    changed[0]["component"]["label"] = "Another label"
    bad = write(tmp_path / "bad.jsonl", changed[:2], run_settings={"extractor": "an-earlier-version/1"})
    found = preflight.problems([("agent", "TEST", good), ("agent", "TEST", bad)], inventory)
    assert found[0] == "Two runs were given for agent on TEST"
    assert "agent on TEST: the run has 2 components and does not cover exactly the 3 in the inventory" in found
    assert "agent on TEST: 1 component records differ from the inventory, the first is TEST-TABLE-1:ls-mean" in found
    assert any("Score the run with the code that made it" in problem for problem in found)
    assert "agent on TEST: the run records no served model" in found
    assert len(preflight.sha256(good)) == 64 and preflight.sha256(good) != preflight.sha256(bad)


def test_the_command_takes_development_families_only(monkeypatch, capsys, tmp_path, entries):
    import sys
    run = write(tmp_path / "run.jsonl", entries, agent={"served_models": ["fictional-model-1"]})
    (tmp_path / "data").mkdir()
    (tmp_path / "data/source-manifest.json").write_text(json.dumps({"families": [
        {"family_id": "TEST", "partition": "development"}, {"family_id": "TEST-HELD", "partition": "held_out"}]}))
    folder = tmp_path / "benchmark/development/TEST"
    folder.mkdir(parents=True)
    (folder / "components.jsonl").write_text("".join(json.dumps(item["component"]) + "\n" for item in entries))
    monkeypatch.setattr(preflight, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["run_preflight.py", "--run", f"agent:TEST:{run}"])
    preflight.main()
    out = capsys.readouterr().out
    assert "No problem found." in out and preflight.sha256(run) in out
    for arguments, message in ((["--run", f"agent:TEST-HELD:{run}"], "TEST-HELD is not a development family"),
                               (["--run", f"agent:TEST:{run}", "--run", f"agent:TEST:{run}"], "Two runs were given for agent on TEST"),
                               (["--run", "agent-TEST"], "--run takes LABEL:FAMILY_ID:PATH")):
        monkeypatch.setattr(sys, "argv", ["run_preflight.py", *arguments])
        with pytest.raises(SystemExit) as stop:
            preflight.main()
        assert stop.value.code == 1 and message in capsys.readouterr().err
