import shutil
import subprocess

import pytest

from traceability import pages

POSTSCRIPT = """%!PS
/Helvetica findfont 12 scalefont setfont
72 700 moveto (The Full Analysis Set includes all randomized) show
72 684 moveto (participants who received at least one dose.) show
72 640 moveto (Listings include excluded participants.) show
showpage
"""


@pytest.fixture(scope="module")
def pdf(tmp_path_factory):
    if shutil.which("gs") is None:
        pytest.skip("Ghostscript is not installed")
    folder = tmp_path_factory.mktemp("pages")
    source, target = folder / "page.ps", folder / "page.pdf"
    source.write_text(POSTSCRIPT)
    subprocess.check_call(["gs", "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", f"-sOutputFile={target}", str(source)])
    return target


def test_page_is_rendered_as_a_png_of_the_expected_size(pdf):
    image = pages.page_png(pdf, 1, dpi=72)
    assert pages.png_size(image) == (595, 842)  # Ghostscript's default page here is A4
    with pytest.raises(ValueError):
        pages.png_size(b"not an image")


def test_a_quotation_that_wraps_gets_one_box_per_line_in_reading_order(pdf):
    characters = pages.text_characters(pdf, 1)
    boxes = pages.quote_boxes(characters, "all randomized participants who received")
    assert len(boxes) == 2
    first, second = boxes
    assert first[1] < second[1] and second[0] == pytest.approx(72, abs=2)
    assert 120 < first[1] < 142 and first[3] - first[1] < 16  # the baseline is 842 - 700 = 142 points from the top


def test_spacing_is_ignored_and_a_missing_quotation_gives_no_box(pdf):
    characters = pages.text_characters(pdf, 1)
    assert pages.quote_boxes(characters, "Listings   include\nexcluded participants.")
    assert pages.quote_boxes(characters, "a sentence that is not on the page") == []
    assert pages.quote_boxes(characters, "   ") == []


def test_boxes_follow_ligatures_and_separate_lines():
    characters = [("ﬁ", 10, 0, 16, 10), ("x", 16, 0, 22, 10), ("ed", 22, 0, 34, 10), ("r", 10, 20, 15, 30)]
    assert pages.quote_boxes(characters, "xedr") == [[16, 0, 34, 10], [10, 20, 15, 30]]
