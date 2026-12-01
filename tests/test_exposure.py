"""The record of what development has seen of the held-out references, and the freeze that follows."""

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


def test_the_systems_are_as_frozen_after_the_exposure():
    """Fails when a file every system runs changes. Enter the change and its reason in the record before updating the fingerprint."""
    assert exposure.freeze_problems() == []
    # The freeze covers the code every system runs and the conventions every system is sent.
    assert set(exposure.SYSTEM_FILES) == {f"traceability/{name}" for name in GENERAL_CODE} | {"benchmark/display-conventions.json"}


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
    record = json.loads((tmp_path / exposure.RECORD).read_text())
    record["system_freeze"]["fingerprint"] = exposure.fingerprint(tmp_path)
    (tmp_path / exposure.RECORD).write_text(json.dumps(record))
    assert exposure.freeze_problems(tmp_path) == []
    (tmp_path / exposure.RECORD).unlink()
    assert exposure.freeze_problems(tmp_path) == [] and exposure.exposed_components(tmp_path) == set()  # no record, no freeze


def test_exposed_components_are_scored_apart_from_the_rest(entries):
    plain = scorer.score(entries, references(), {"TEST-TABLE-1": "table"})
    assert not [name for name in plain if "exposed" in name]
    groups = scorer.score(entries, references(), {"TEST-TABLE-1": "table"}, exposed={"TEST-TABLE-1:ls-mean"})
    seen, unseen = groups[exposure.EXPOSED], groups[exposure.UNSEEN]
    assert (seen["components"], unseen["components"]) == (1, 2)
    for key in ("components", "status_correct", "proposed_links", "matched_anchors", "reference_anchors"):
        assert seen[key] + unseen[key] == groups["all"][key]
    assert groups["all"] == plain["all"]
