"""Packing a run file without SAP text and restoring it from the SAP. All data is fictional."""

import importlib.util
import json
from pathlib import Path

import pytest

from traceability.sap_text import NOT_FOUND_TEXT, Sap

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("predictions", ROOT / "benchmark/predictions.py")
predictions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(predictions)

SAP = {"document_id": "DEMO-SAP", "version": "1.0"}
FIRST = "6.1 Primary analysis\n\nThe primary endpoint is the change from baseline in pain score at week 12. " \
        "It will be analysed in the Full Analysis Set with an analysis of covariance.\n\n" \
        "Missing values will be handled by multiple imputation under a missing at random assumption."
SECOND = "6.2 Summaries\n\nContinuous variables will be summarised by mean, standard deviation, median, minimum and maximum."


def sap(first=FIRST):
    return Sap(SAP, [(1, 1, first, "pdf_text"), (2, 2, SECOND, "pdf_text")])


def entry(source):
    """A run-file entry with a window, a span that crosses two paragraphs, and an unverified citation."""
    window = source.cite(2, "summarised by mean, standard deviation", 1)
    span = source.cite(1, "analysis of covariance. Missing values will be handled", 2)
    missing = source.cite(1, "words that are not on the page", 3)
    assert (window[0], span[0], missing[0]) == ("verified", "verified", "not_found")
    assert ":span:" in span[1]["passage_id"] and ":unverified:" in missing[1]["passage_id"]
    first_view = {"passage_id": source.windows[1][0].passage_id, "page": 1, "pdf_page": 1, "section": source.windows[1][0].section,
                  "text": source.windows[1][0].text, "extraction": "pdf_text", "score": 3.2}
    return {"component": {"component_id": "DEMO:row"},
            "retrieval": {"component_id": "DEMO:row", "sap_id": "DEMO-SAP", "sap_version": "1.0",
                          "candidates": [first_view, window[1], span[1], missing[1]]},
            "mapping": {"assessment": {"status": "supported", "rationale": "Fictional.", "evidence": [
                {"passage_id": window[1]["passage_id"], "page": 2, "quote": "summarised by mean, standard deviation"},
                {"passage_id": span[1]["passage_id"], "page": 1, "quote": "analysis of covariance. Missing values will be handled"}]}},
            "run_settings": {"system": "agent", "ocr": False}}


def test_a_packed_entry_holds_no_passage_text_and_keeps_the_answer():
    original = entry(sap())
    packed = predictions.pack(original)
    assert [passage["text"] for passage in packed["retrieval"]["candidates"]] == [None] * 4
    assert packed["mapping"] == original["mapping"] and packed["run_settings"] == original["run_settings"]
    assert FIRST.split("\n\n")[1] not in json.dumps(packed)
    assert original["retrieval"]["candidates"][0]["text"]  # the entry given is not changed


def test_unpacking_gives_the_run_file_entry_back_key_for_key():
    source = sap()
    original = entry(source)
    restored = predictions.unpack(json.loads(json.dumps(predictions.pack(original))), source)
    assert json.dumps(restored) == json.dumps(original)
    assert restored["retrieval"]["candidates"][3]["text"] == NOT_FOUND_TEXT


def test_a_span_that_is_the_quotation_alone_is_restored_from_the_quotation():
    source = sap()
    original = entry(source)
    quote = original["mapping"]["assessment"]["evidence"][1]["quote"]
    import hashlib
    alone = f"DEMO-SAP:p1:span:0-1:{hashlib.sha256(quote.encode()).hexdigest()[:10]}"
    original["retrieval"]["candidates"][2].update(passage_id=alone, text=quote)
    original["mapping"]["assessment"]["evidence"][1]["passage_id"] = alone
    restored = predictions.unpack(predictions.pack(original), source)
    assert restored["retrieval"]["candidates"][2]["text"] == quote


def test_another_text_of_the_sap_is_refused_and_not_filled_in():
    original = entry(sap())
    changed = sap(FIRST.replace("analysis of covariance", "mixed model"))
    with pytest.raises(ValueError, match="not the words the run cut out"):
        predictions.unpack(predictions.pack(original), changed)


def test_an_entry_of_another_sap_an_unknown_passage_and_an_unpacked_entry_are_refused():
    source = sap()
    packed = predictions.pack(entry(source))
    other = Sap({"document_id": "OTHER-SAP", "version": "1.0"}, [(1, 1, FIRST, "pdf_text")])
    with pytest.raises(ValueError, match="OTHER-SAP"):
        predictions.unpack(packed, other)
    unknown = json.loads(json.dumps(packed))
    unknown["retrieval"]["candidates"][0]["passage_id"] = "DEMO-SAP:p2:99"
    with pytest.raises(ValueError, match="no such passage"):
        predictions.unpack(unknown, source)
    with pytest.raises(ValueError, match="Not a packed entry"):
        predictions.unpack(entry(source), source)
