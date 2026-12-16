"""The check of an uploaded shell's labels against the file's own text, on fictional pages and replayed readings."""

import pytest

from test_demo_live import FakeClient, listed, shell_answer
from traceability import shell_upload


def reading(text, *outputs, images=None):
    """What the reader keeps of one replayed model answer. `text` is the shell, one page for each form feed pair."""
    pages = [(number, number, page, "pdf_text") for number, page in enumerate(text, 1)]
    return shell_upload.read_shell(pages, FakeClient(shell_answer(*outputs)), "claude-opus-5-5", "low", images=images)


def rows(*labels):
    return [{"kind": "table_row", "label": label} for label in labels]


def test_a_number_is_matched_whole():
    """An outside review of December 16, 2026 found "5 mg" matched inside "10.5 mg"."""
    for label, page in (("5 mg", "Dose 10.5 mg"), ("5 mg", "Dose 0.5 mg"), ("95% CI", "99.95% CI"), ("1,000", "11,000 cells"),
                        ("0.5", "0.55"), ("10.5", "10.5.2 Methods"), ("5 mg", "Dose 15 mg"), ("Week 2", "Week 12")):
        assert not shell_upload.in_text(label, page), (label, page)
    # A full stop or a comma that ends a clause is still the edge of a number.
    for label, page in (("5 mg", "5 mg twice daily"), ("0.05", "p < 0.05."), ("Week 2", "Week 2, Week 4"), ("N=10", "N=10. Placebo"),
                        ("10.5 mg", "Dose 10.5 mg")):
        assert shell_upload.match_kind(label, page) == "exact", (label, page)


def test_words_near_each_other_count_only_in_the_labels_order():
    """The same review found "B minus A" kept for a page that says "A minus B"."""
    assert shell_upload.match_kind("A minus B", "A minus B") == "exact"
    for label, page in (("B minus A", "Difference A minus B"), ("Placebo vs Drug", "Drug vs Placebo"),
                        ("significant not", "not significant"), ("Mean (SD) (SD)", "Mean (SD)")):
        assert shell_upload.match_kind(label, page) is None, (label, page)
    # A header extracted out of line still counts, and is reported as matched by nearby words.
    assert shell_upload.match_kind("Low dose (N=XX)", "Low dose High dose (N=XX) (N=XX)") == "nearby"
    assert shell_upload.match_kind("Mean (SD) (SD)", "Mean Median (SD) (SD)") == "nearby"
    far = "Low dose " + "filler " * (shell_upload.REACH + 5) + "(N=XX)"
    assert shell_upload.match_kind("Low dose (N=XX)", far) is None
    # Through a reading: the nearby label is kept and named for the visitor, the reversed one is dropped.
    page = "Table 1 Pain\nLow dose High dose\n(N=XX) (N=XX)\nDifference A minus B"
    item = listed(page=1, number="1", title="Pain", population="", endpoint="", visit="", treatment_groups=[],
                  labels=[{"kind": "table_column", "label": "Low dose (N=XX)"}, *rows("Difference A minus B", "Difference B minus A")])
    result = reading([page], item)
    output, = result["outputs"]
    assert [label["label"] for label in output["labels"]] == ["Low dose (N=XX)", "Difference A minus B"]
    assert result["uncertain"] == [{"output": "Pain", "kind": "table_column", "label": "Low dose (N=XX)", "why": "nearby"}]
    assert {"output": "Pain", "kind": "table_row", "label": "Difference B minus A"} in result["dropped"]
    # A title and a population are traced like labels, so one matched by nearby words is named too.
    page = "Table 1\nLow dose High dose\n(N=XX) (N=XX)\nSafety Full Set Analysis\nBaseline"
    item = listed(page=1, number="1", title="Low dose (N=XX)", population="Safety Set", endpoint="", visit="",
                  treatment_groups=[], labels=rows("Baseline"))
    result = reading([page], item)
    assert (result["outputs"][0]["title"], result["outputs"][0]["population"]) == ("Low dose (N=XX)", "Safety Set")
    assert result["uncertain"] == [{"output": "Low dose (N=XX)", "kind": "title", "label": "Low dose (N=XX)", "why": "nearby"},
                                   {"output": "Low dose (N=XX)", "kind": "population_label", "label": "Safety Set", "why": "nearby"}]


def test_the_output_number_is_the_one_the_page_prints():
    """The same review found a model's "Table 99" passed on for a page headed "Table 1"."""
    item = lambda **changes: listed(page=1, title="Safety", population="", endpoint="", visit="", treatment_groups=[],
                                    labels=rows("Baseline"), **changes)
    result = reading(["Table 1 Safety\nBaseline"], item(number="99"))
    output, = result["outputs"]
    assert output["number"] == "1" and output["labels"] == rows("Baseline")
    assert {"output": "Safety", "kind": "number", "label": "99"} in result["dropped"]
    # The printed number stands, and so does one whose dots were extracted as spaces. Neither is reported.
    for text, number in (("Table 1 Safety\nBaseline", "1"), ("Table 14 2 1 Safety\nBaseline", "14.2.1")):
        result = reading([text], item(number=number))
        assert result["outputs"][0]["number"] == number and result["dropped"] == []
    # With no number from the model, none is made up. With two tables on the page, a wrong number matches neither.
    assert reading(["Table 1 Safety\nBaseline"], item(number=""))["outputs"][0]["number"] == ""
    assert reading(["Table 1 Safety\nBaseline\nTable 2 Other\nWeek 12"], item(number="99"))["outputs"] == []
    # On a figure page the PDF text and the OCR text each print a heading. A digit OCR misread does not replace
    # the number the PDF text confirms. Where only the OCR text has a heading, its number is used and the model's named.
    figure = listed(type="figure", page=1, number="1", title="Blood pressure", population="", endpoint="", visit="",
                    treatment_groups=[], labels=[{"kind": "figure_axis", "label": "Week"}])
    result = reading(["Figure 1 Blood pressure\nWeek\fFigure 7 Blood pressure\nWeek"], figure)
    assert result["outputs"][0]["number"] == "1" and result["dropped"] == []
    result = reading(["Blood pressure\nWeek\fFigure 7 Blood pressure\nWeek"], figure)
    assert result["outputs"][0]["number"] == "7" and result["dropped"] == [{"output": "Blood pressure", "kind": "number", "label": "1"}]


def test_one_reading_takes_as_many_components_as_the_page_does():
    """Titles and populations are traced like labels, so they count toward the 200."""
    names = [f"Row{number}" for number in range(10)]
    text = [f"Table {number} Pain\nFull Analysis Set\n" + "\n".join(names) for number in range(1, 21)]
    outputs = lambda count, population: [
        listed(page=number, number=str(number), title="Pain", population=population, endpoint="", visit="", treatment_groups=[],
               labels=rows(*names[:count])) for number in range(1, 21)]
    # 20 outputs of 8 labels, a title, and a population are 200 components, and are taken.
    assert len(reading(text, *outputs(8, "Full Analysis Set"))["outputs"]) == 20
    # 20 outputs of 10 labels are 200 labels and 240 components. The page would refuse them, so the reader does.
    with pytest.raises(shell_upload.ShellUnread, match="more than 20 outputs or 200 labels, titles and populations counted"):
        reading(text, *outputs(10, "Full Analysis Set"))
    with pytest.raises(shell_upload.ShellUnread, match="more than 20 outputs"):
        reading(text + ["Table 21 Pain\nRow0"], *outputs(1, ""), listed(page=21, number="21", title="Pain", population="",
                                                                        endpoint="", visit="", treatment_groups=[], labels=rows("Row0")))


def test_a_repeated_label_is_listed_once_and_context_is_held_once():
    """Two known limits of the reading, written down in docs/demo.md. This test states them so they cannot change silently."""
    text = "Table 1 Lung function\nFEV1\nMean (SD)\nFVC\nMean (SD)\nPeak flow\nMean (SD)"
    item = listed(page=1, number="1", title="Lung function", population="", endpoint="FEV1", visit="", treatment_groups=[],
                  labels=rows("FEV1", "Mean (SD)", "FVC", "Mean (SD)", "Peak flow", "Mean (SD)"))
    output, = reading([text], item)["outputs"]
    assert output["labels"] == rows("FEV1", "Mean (SD)", "FVC", "Peak flow")
    assert output["endpoint"] == "FEV1" and all(set(label) == {"kind", "label"} for label in output["labels"])


def test_a_label_found_only_in_the_ocr_text_of_a_figure_page_is_named():
    """A figure page holds its PDF text and then its OCR text. Both are searched, and the page is listed as OCR."""
    layers = "Figure 1 Blood pressure\nWeek\fFigure 1 Blood pressure\nWeek\nPlacebo"
    axis = lambda label: {"kind": "figure_axis", "label": label}
    item = listed(type="figure", page=1, number="1", title="Blood pressure", population="", endpoint="", visit="",
                  treatment_groups=[], labels=[axis("Week"), axis("Placebo"), axis("Active")])
    result = reading([layers], item)
    output, = result["outputs"]
    assert output["labels"] == [axis("Week"), axis("Placebo")]
    assert result["uncertain"] == [{"output": "Blood pressure", "kind": "figure_axis", "label": "Placebo", "why": "ocr"}]
    assert reading(["Figure 1 Blood pressure\nWeek\nPlacebo"], item)["uncertain"] == []
