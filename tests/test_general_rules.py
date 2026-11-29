"""Retrieval and the agent must work on a SAP they have never seen: no rule may name a trial."""

import json
import re
from pathlib import Path

from traceability import retrieval

ROOT = Path(__file__).resolve().parents[1]
# Code every system runs on every SAP. The shell readers for particular development layouts are not in this list.
GENERAL_CODE = ("retrieval.py", "hybrid.py", "agent.py", "conflicts.py", "sap_text.py", "quotes.py", "rubric.py", "llm_baseline.py",
                "claude_assessor.py", "assessment.py", "mapping.py", "pages.py", "parallel.py", "budget.py")


def trial_identifiers():
    """Registry numbers, protocol numbers, study names, and document IDs of every family in the manifest."""
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    found = {"AnaptysBio"}  # a development sponsor, which the manifest does not record as a field
    for family in manifest["families"]:
        found.add(family["family_id"])
        found.add(family["sap"]["document_id"])
        for field in ("protocol_id", "study_name"):
            for word in re.findall(r"[A-Za-z0-9-]+", family.get(field) or ""):
                # A code such as ANB020-004 or a name in capitals such as TARVA. Ordinary words are not identifiers.
                if any(character.isdigit() for character in word) and len(word) >= 5 or (word.isupper() and len(word) >= 4):
                    found.add(word)
    return found


def test_no_trial_identifier_appears_in_the_code_every_system_runs():
    identifiers = trial_identifiers()
    assert len(identifiers) > 8
    # Whole words, in any letter case: the rule the test protects was matched without regard to case.
    offenders = [(name, identifier) for name in GENERAL_CODE for identifier in sorted(identifiers)
                 if re.search(rf"(?<![A-Za-z0-9]){re.escape(identifier)}(?![A-Za-z0-9])",
                              (ROOT / "traceability" / name).read_text(encoding="utf-8"), re.IGNORECASE)]
    assert offenders == []


def page(number, body, total=6):
    header = f"ACME Pharma        Study Plan\nPROTOCOL XY-{100 + 1}        Page {number} of {total}\n"
    footer = f"\nVersion Date: 0{number} May 2031\n{number}\n"
    return header + "\n" + body + "\n" + footer


def test_running_headers_and_footers_are_found_by_repetition_not_by_name():
    bodies = ["The primary endpoint is summarized by visit.", "Listings include every randomized participant.",
              "Missing values are not imputed.", "The safety set is used for adverse events.",
              "Page 2 of the appendix lists the visit windows.", "7 8 9\n10 11 12"]
    texts = [page(number, body) for number, body in enumerate(bodies, 1)]
    repeated = retrieval.repeated_lines(texts)
    assert repeated == {"acme pharma study plan", "protocol xy-# page # of #", "version date: # may #"}
    assert retrieval.repeated_lines(texts[:3]) == frozenset()  # too few pages to tell a header from a sentence

    passages = list(retrieval.segment_pages("S", [(number, number, text, "pdf_text") for number, text in enumerate(texts, 1)]))
    everything = " ".join(passage.text for passage in passages)
    assert "ACME" not in everything and "PROTOCOL" not in everything and "Version Date" not in everything
    assert all(body.split("\n")[0] in everything for body in bodies[:5])
    assert "10 11 12" in everything  # a row of numbers is content, not a page number


def test_a_scanned_page_that_carries_only_the_header_as_text_is_sent_to_ocr(monkeypatch, tmp_path):
    pdf = tmp_path / "sap.pdf"
    pdf.write_bytes(b"fictional")
    topics = ["populations", "endpoints", "", "methods", "missing data", "appendices"]
    bodies = [f"This page sets out the {topic} of the trial in enough words that nobody could take its text layer "
              f"for a stamp: the {topic} are defined, listed, explained, and cross-referenced here." if topic else "" for topic in topics]
    layers = {number: page(number, body) for number, body in enumerate(bodies, 1)}
    calls = []

    def fake(command, **kwargs):
        if command[0] == "tesseract":
            calls.append("ocr")
            return b"Recognized words of the scanned page."
        number = int(next(item for item in command if item.startswith("-dFirstPage=")).split("=")[1])
        if "-sDEVICE=pnggray" in command:
            return b"raster"
        return layers[number]

    monkeypatch.setattr(retrieval.subprocess, "check_output", fake)
    pages = list(retrieval._extract(pdf, 1, 6, True))
    assert [method for _, _, _, method in pages] == ["pdf_text", "pdf_text", "ocr", "pdf_text", "pdf_text", "pdf_text"]
    assert pages[2][2] == "Recognized words of the scanned page." and calls == ["ocr"]
    assert all(method == "pdf_text" for _, _, _, method in retrieval._extract(pdf, 1, 6, False))

    # A three-page range gives too few pages to recognise a header by repetition. A page that carries only a
    # stamp as text is still seen as scanned, because it has almost no words of its own.
    calls.clear()
    layers.update({1: bodies[0], 2: "STATISTICAL ANALYSIS PLAN        Page 2 of 3", 3: bodies[1]})
    assert [method for _, _, _, method in retrieval._extract(pdf, 1, 3, True)] == ["pdf_text", "ocr", "pdf_text"] and calls == ["ocr"]


def test_a_line_that_recurs_in_the_body_of_many_pages_is_kept():
    """Only the top and bottom of a page can hold a running header. A sentence or a table header that recurs lower down stays."""
    filler = "\n".join(f"Sentence {letter} of the body stands alone on its line." for letter in "abcdefghijklmnopqr")
    texts = [page(number, f"{filler}\nStatistic    n    Mean (SD)    Median\n{filler.upper()}") for number in range(1, 7)]
    assert "statistic n mean (sd) median" not in retrieval.repeated_lines(texts)
    passages = list(retrieval.segment_pages("S", [(number, number, text, "pdf_text") for number, text in enumerate(texts, 1)]))
    for number in range(1, 7):  # the line is in the passages of every page
        assert any("Statistic n Mean (SD) Median" in passage.text for passage in passages if passage.page == number)
    assert "ACME" not in " ".join(passage.text for passage in passages)


def test_headers_that_alternate_between_odd_and_even_pages_are_both_found():
    def sheet(number):
        header = "ACME Pharma" if number % 2 else "STUDY XY-101 ANALYSIS PLAN"
        return f"{header}\n\nBody of page {number} says something of its own about topic {'abcdefghi'[number - 1]}.\n"

    texts = [sheet(number) for number in range(1, 10)]  # nine pages: the even header is on four of them
    assert retrieval.repeated_lines(texts) == {"acme pharma", "study xy-# analysis plan"}
    # The share is four pages in ten, and never fewer than three pages.
    assert retrieval.repeated_lines([sheet(1), sheet(2), sheet(3), sheet(4), sheet(6), sheet(8), sheet(8), sheet(8)]) == {"study xy-# analysis plan"}
    assert retrieval.repeated_lines(texts[:3] + ["Other text only.\n"] * 2) == frozenset()


def test_a_query_is_built_from_the_component_alone():
    component = {"kind": "table_column", "label": "Drug A (N=XX)",
                 "context": {"population": "Full Analysis Set", "endpoint": "Endpoint", "visit": None,
                             "treatment_groups": ["Drug A", "Placebo"], "surrounding_labels": []}}
    query = retrieval.component_query(component)
    assert set(query) <= set(retrieval.tokens("Drug A (N=XX) Full Analysis Set Endpoint Drug A Placebo"))
