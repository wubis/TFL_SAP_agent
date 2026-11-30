"""Shared fixtures. Every shell label and SAP sentence here is fictional and written for the tests."""

import json
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SAP_ID, SAP_VERSION = "TEST-SAP-v1", "1"
POPULATION = ("TEST-SAP-v1:p4:1", 4, "4.1 Analysis populations",
              "The Full Analysis Set (FAS) includes all randomized participants who received at least one dose.")
METHOD = ("TEST-SAP-v1:p9:1", 9, "7.2 Primary endpoint analysis",
          "Change from baseline at Week 12 will be analyzed with an ANCOVA model. "
          "Least squares means and standard errors will be presented by treatment group, using the FAS.")
OTHER_VISIT = ("TEST-SAP-v1:p11:1", 11, "7.4 Secondary endpoint analysis",
               "Change from baseline at Week 24 will be summarized with means and standard deviations.")


FINDINGS = {"supported": ("established", "not_applicable"), "partially_supported": ("partly_established", "not_applicable"),
            "not_found_in_supplied_sap": ("not_established", "not_applicable"), "needs_review": ("conflicting", "not_applicable")}


def findings(status):
    """The two recorded findings that derive to the given status, for stand-in model answers."""
    claim, item = FINDINGS[status]
    return {"claim": "What the label states.", "claim_finding": claim,
            "applies_to": "not applicable", "applies_to_finding": item}


def passage(item, score=1.0):
    passage_id, page, section, text = item
    return {"passage_id": passage_id, "page": page, "pdf_page": page + 1, "section": section,
            "text": text, "extraction": "pdf_text", "score": score}


def entry(key, kind, label, assessment=None, constructed=False):
    component_id = f"TEST-TABLE-1:{key}"
    component = {
        "record_type": "component", "component_id": component_id, "family_id": "TEST",
        "shell_id": "TEST-TABLE-1", "shell_version": "1.0", "locator": f"fictional shell, {key}",
        "kind": kind, "label": label,
        "context": {"population": "Full Analysis Set", "endpoint": "Primary endpoint", "visit": "Week 12",
                    "treatment_groups": ["Treatment A", "Treatment B"], "surrounding_labels": ["Statistic"]},
    }
    retrieval = {"component_id": component_id, "sap_id": SAP_ID, "sap_version": SAP_VERSION,
                 "shell_id": "TEST-TABLE-1", "constructed_shell": constructed,
                 "candidates": [passage(METHOD, 3.0), passage(POPULATION, 2.0), passage(OTHER_VISIT, 1.0)]}
    pending = {"status": "needs_review", "rationale": "Contextual evidence has yet to be assessed.",
               "evidence": [], "convention_ids": [],
               "open_questions": ["Which candidate passages, if any, support this component?"]}
    mapping = {"record_type": "mapping", "mapping_id": f"run1:{component_id}", "component_id": component_id,
               "sap_id": SAP_ID, "sap_version": SAP_VERSION, "assessment": assessment or pending}
    return {"component": component, "retrieval": retrieval, "mapping": mapping}


def cited(item, quote):
    passage_id, page, section, _ = item
    return {"passage_id": passage_id, "page": page, "section": section, "quote": quote, "extraction": "pdf_text"}


@pytest.fixture
def entries():
    supported = {
        "status": "supported", "rationale": "Population and method both apply at Week 12.",
        "evidence": [cited(POPULATION, "includes all randomized participants who received at least one dose"),
                     cited(METHOD, "Least squares means and standard errors will be presented by treatment group, using the FAS.")],
        "convention_ids": [], "open_questions": [],
    }
    return [entry("ls-mean", "table_row", "Change from baseline, LS mean (SE)", supported),
            entry("population", "population_label", "Full Analysis Set"),
            entry("dash-note", "footnote", "Use an em dash for a cell that does not apply.", constructed=True)]


@pytest.fixture
def run_file(tmp_path, entries):
    path = tmp_path / "run.jsonl"
    path.write_text("".join(json.dumps(item) + "\n" for item in entries), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def no_outside_calls(monkeypatch):
    """No test may reach a model or any other outside host. Loopback stays open for the local servers under test."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TRACEABILITY_SAP_CACHE", raising=False)  # a test that wants the cache sets it itself
    # A proxy on loopback would carry a request to an outside host past the check below, so none is configured.
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    monkeypatch.setenv("NO_PROXY", "*")

    def guard(connect):
        def guarded(self, address, *args):
            host = address[0] if isinstance(address, tuple) else address
            if self.family in (socket.AF_INET, socket.AF_INET6) and host not in ("127.0.0.1", "::1", "localhost"):
                raise RuntimeError(f"A test tried to connect to {host}. Tests run offline.")
            return connect(self, address, *args)
        return guarded

    monkeypatch.setattr(socket.socket, "connect", guard(socket.socket.connect))
    monkeypatch.setattr(socket.socket, "connect_ex", guard(socket.socket.connect_ex))
