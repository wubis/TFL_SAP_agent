"""The record of what development has seen of the held-out references, and the freeze that follows."""

import ast
import importlib.util
import json
import shutil
from pathlib import Path

from test_general_rules import GENERAL_CODE
from test_score_mappings import references, scorer

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("exposure", ROOT / "benchmark/exposure.py")
exposure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exposure)


def imported_modules(entry_points):
    """Every module of the traceability package that the entry points import, directly or through another module."""
    found, waiting = set(), list(entry_points)
    while waiting:
        name = waiting.pop()
        if name in found:
            continue
        found.add(name)
        for node in ast.walk(ast.parse((ROOT / "traceability" / f"{name}.py").read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "traceability":
                names = [node.module.split(".")[1]] if "." in node.module else [alias.name for alias in node.names]
            elif isinstance(node, ast.Import):
                names = [alias.name.split(".")[1] for alias in node.names if alias.name.startswith("traceability.")]
            else:
                continue
            waiting += [module for module in names if (ROOT / "traceability" / f"{module}.py").is_file()]
    return found


def test_the_systems_are_as_frozen_after_the_exposure():
    """Fails when a frozen file changes. Enter the change and its reason in the record before updating the fingerprint."""
    assert exposure.freeze_problems() == []


def test_the_freeze_covers_everything_that_can_change_how_a_system_behaves():
    frozen = set(exposure.SYSTEM_FILES)
    assert len(frozen) == len(exposure.SYSTEM_FILES) and all((ROOT / name).is_file() for name in frozen)
    # Every module a system imports, however indirectly. A new import by a system has to be added to the freeze.
    reached = imported_modules(exposure.SYSTEM_ENTRY_POINTS)
    assert {"provenance", "shell_pipeline", "anb020_shells", "conflicts"} <= reached
    assert {f"traceability/{name}.py" for name in reached} <= frozen
    assert {f"traceability/{name}" for name in GENERAL_CODE} <= frozen
    # What the systems are sent, what a record may hold, the pinned dependencies, and the settings the systems run with.
    assert {"benchmark/display-conventions.json", "schemas/traceability.schema.json", "requirements.txt",
            "benchmark/evaluation-config.draft.json"} <= frozen


def test_the_record_names_components_and_no_answers():
    record = exposure.load()
    assert len(exposure.exposed_components()) == 18 and exposure.exposed_components(partition="development") == set()
    assert all(set(event) == {"date", "partition", "what", "component_ids"} for event in record["exposures"])
    for change in record["changes_after_exposure"]:
        assert change["from_held_out_content"] is False and change["required_by"] and change["commit"]
    text = json.dumps(record["exposures"])
    for status in ("partially_supported", "not_found_in_supplied_sap", "needs_review"):
        assert status not in text  # no reference status is repeated here


def test_a_changed_system_file_is_reported_until_it_is_entered_in_the_record(tmp_path):
    for name in (*exposure.SYSTEM_FILES, exposure.RECORD):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    assert exposure.freeze_problems(tmp_path) == []
    rubric = tmp_path / "traceability/rubric.py"
    rubric.write_text(rubric.read_text() + "\n# a rule added after the exposure\n")
    problems = exposure.freeze_problems(tmp_path)
    assert len(problems) == 1 and "changes_after_exposure" in problems[0] and exposure.fingerprint(tmp_path) in problems[0]
    # Approving a proposed convention changes what the systems are sent, so it is caught the same way.
    rubric.write_text((ROOT / "traceability/rubric.py").read_text())
    conventions = tmp_path / "benchmark/display-conventions.json"
    conventions.write_text(conventions.read_text().replace('"proposed"', '"approved"'))
    assert exposure.freeze_problems(tmp_path)
    # So are a dependency, the schema, the evaluation settings, and a module a system reaches only through another.
    conventions.write_text((ROOT / "benchmark/display-conventions.json").read_text())
    assert exposure.freeze_problems(tmp_path) == []
    for name in ("requirements.txt", "schemas/traceability.schema.json", "benchmark/evaluation-config.draft.json",
                 "traceability/provenance.py", "traceability/anb020_shells.py"):
        original = (tmp_path / name).read_text()
        (tmp_path / name).write_text(original + "\n")
        assert exposure.freeze_problems(tmp_path), name
        (tmp_path / name).write_text(original)
    conventions.write_text(conventions.read_text().replace('"proposed"', '"approved"'))
    record = json.loads((tmp_path / exposure.RECORD).read_text())
    record["system_freeze"]["fingerprint"] = exposure.fingerprint(tmp_path)
    (tmp_path / exposure.RECORD).write_text(json.dumps(record))
    assert exposure.freeze_problems(tmp_path) == []
    (tmp_path / exposure.RECORD).unlink()
    assert exposure.freeze_problems(tmp_path) == [] and exposure.exposed_components(tmp_path) == set()  # no record, no freeze


def test_a_component_is_grouped_by_what_development_saw_of_its_trial():
    touched = exposure.groups(["A:1", "A:2", "A:3"], {"A:2", "B:9"})
    assert touched == {"A:1": [exposure.NOT_DIRECT], "A:2": [exposure.EXPOSED], "A:3": [exposure.NOT_DIRECT]}
    # A trial in which no answer was exposed is also its own group, the closest to an independent test.
    clean = exposure.groups(["C:1", "C:2"], {"A:2", "B:9"})
    assert clean == {"C:1": [exposure.NOT_DIRECT, exposure.CLEAN_TRIAL], "C:2": [exposure.NOT_DIRECT, exposure.CLEAN_TRIAL]}
    assert exposure.GROUPS == (exposure.EXPOSED, exposure.NOT_DIRECT, exposure.CLEAN_TRIAL)
    # The name of the second group does not claim that its components are unexposed or independent.
    assert "directly" in exposure.NOT_DIRECT


def test_exposed_components_are_scored_apart_from_the_rest(entries):
    plain = scorer.score(entries, references(), {"TEST-TABLE-1": "table"})
    assert not [name for name in plain if "exposed" in name]
    labels = exposure.groups(references(), {"TEST-TABLE-1:ls-mean"})
    groups = scorer.score(entries, references(), {"TEST-TABLE-1": "table"}, extra_groups=labels)
    seen, unseen = groups[exposure.EXPOSED], groups[exposure.NOT_DIRECT]
    assert exposure.CLEAN_TRIAL not in groups and (seen["components"], unseen["components"]) == (1, 2)
    for key in ("components", "status_correct", "proposed_links", "matched_anchors", "reference_anchors"):
        assert seen[key] + unseen[key] == groups["all"][key]
    assert groups["all"] == plain["all"]
