"""No credentials or external files required for the submission integrity checks."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "results/repeat-2026-12-17"


def test_packed_cases_and_scores():
    """Every answer belongs to one input and retains neither a page nor a passage body."""
    rows = list(
        csv.DictReader(
            (RESULT / "components.csv").read_text(encoding="utf-8").splitlines()
        )
    )
    assert len(rows) == len({r["component_id"] for r in rows}) == 82
    scores = json.loads((RESULT / "scores.json").read_text())
    paths = set()
    for trial in ("NCT03905330", "ISRCTN11079129", "NCT03975894"):
        inputs = ROOT / "benchmark/held_out" / trial / "components.jsonl"
        expected = {
            c["component_id"] for c in map(json.loads, inputs.read_text().splitlines())
        }
        cases = {r["component_id"]: r for r in rows if r["family"] == trial}
        assert expected == set(cases)
        for system in ("agent", "llm_baseline", "llm_two_pass", "hybrid", "search"):
            path = RESULT / "predictions" / f"{system}-{trial}.jsonl"
            paths.add(path.name)
            entries = list(
                map(json.loads, path.read_text(encoding="utf-8").splitlines())
            )
            assert len(entries) == len(expected)
            assert {e.get("component", e)["component_id"] for e in entries} == expected
            for entry in entries:
                assert entry["packed"] == "predictions-without-sap-text-1"
                assert all(
                    p["text"] is None
                    for p in entry.get("retrieval", entry)["candidates"]
                )
                if system == "search":
                    continue
                row = cases[entry["component"]["component_id"]]
                status = entry["mapping"]["assessment"]["status"]
                assert status == row[system + "_status"]
                assert (status == row["reference"]) == bool(
                    int(row[system + "_correct"])
                )
            if system == "search":
                continue
            metrics = scores["systems"][system][trial]["metrics"]
            for field, metric in (
                ("correct", "status_correct"),
                ("complete", "complete_components"),
                ("quote_complete", "complete_components_quotation_level"),
                ("anchors", "matched_anchors"),
                ("quoted", "quoted_anchors"),
            ):
                assert (
                    sum(int(r[system + "_" + field] or 0) for r in cases.values())
                    == metrics[metric]
                )
    assert set(json.loads((RESULT / "raw-sha256.json").read_text())) == paths
    assert {p.name for p in (RESULT / "predictions").iterdir()} == paths


def test_frozen_results_stay_separate():
    original = json.loads((ROOT / "benchmark/final-evaluation-record.json").read_text())
    repeat = json.loads((RESULT / "repeat-record.json").read_text())
    assert original["status"] == repeat["status"] == "completed"
    assert original["started_at"] != repeat["started_at"]
    assert original["code_commit"] == repeat["code_commit"]
    assert original["frozen_config"]["sha256"] == repeat["frozen_config"]["sha256"]
    assert original["results"] == json.loads(
        (ROOT / "results/held-out-2026-12-02/report.json").read_text()
    )
    assert repeat["results"] == json.loads((RESULT / "repeat.json").read_text())
    assert set(repeat["results"]["systems"]) == {
        "llm_two_pass",
        "llm_baseline",
        "agent",
    }
    meter = json.loads((RESULT / "meter.json").read_text())
    assert (
        abs(
            sum(call["estimated_usd"] for call in meter["calls"])
            - meter["estimated_usd"]
        )
        < 1e-6
    )
    assert meter["estimated_usd"] <= 30
