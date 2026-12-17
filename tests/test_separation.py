"""Reference annotations and held-out files must stay out of everything the agent can read."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = ("reference-annotations", "held_out", "calibration-review")


def test_agent_package_never_names_benchmark_answer_files():
    files = [path for path in sorted((ROOT / "traceability").rglob("*")) if path.suffix in (".py", ".html", ".js", ".css")]
    assert {"agent.py", "demo_app.py", "app.js", "index.html"} <= {path.name for path in files}  # the demo folder is covered
    offenders = [(path.name, word) for path in files for word in FORBIDDEN if word in path.read_text(encoding="utf-8")]
    assert offenders == []


def test_only_scoring_scripts_open_reference_annotations():
    readers = sorted(path.name for path in (ROOT / "benchmark").glob("*.py")
                     if "reference-annotations" in path.read_text(encoding="utf-8"))
    # apply_review.py writes a reviewer's changes into the references. None of the systems under evaluation calls it.
    # retrieval_experiments.py scores other ways of cutting and ranking the SAP text against the reference anchors.
    # It is an experiment beside the systems: none of them imports it, and it changes none of them.
    # make_examples.py copies the reviewer's decisions on the development trials into examples for traceability.exemplars,
    # an experiment beside the systems. It reads no other partition, and none of the evaluated systems is shown its output.
    # development_breakdown.py counts development references by trial, kind, and pages of evidence. It reads the development
    # folder only, and none of the systems reads its output.
    # replay_submission.py audits digest-verified saved predictions with the scoring code.
    assert readers == ["adjudication.py", "apply_review.py", "challenge_tags.py", "compare_runs.py", "coverage_report.py",
                       "development_breakdown.py", "development_report.py",
                       "evaluate.py", "make_examples.py", "replay_submission.py", "retrieval_experiments.py", "score_development_mappings.py",
                       "score_development_retrieval.py", "validate_calibration.py"]


def test_replay_is_offline_and_outside_the_agent():
    import ast
    for path in (ROOT / "traceability").rglob("*.py"):
        assert "replay_submission" not in path.read_text(encoding="utf-8")
    tree = ast.parse((ROOT / "benchmark/replay_submission.py").read_text(encoding="utf-8"))
    imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imports.update(a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names)
    assert imports <= {"argparse", "csv", "hashlib", "json", "collections", "pathlib",
                       "evaluate", "predictions", "traceability.retrieval", "traceability.sap_text"}
