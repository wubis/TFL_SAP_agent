"""SAP pages as images, and where a quotation sits on a page.

Used to show a reviewer the cited words on the page itself and to give the model an image of a
scanned page. Everything comes from Ghostscript and Tesseract, the tools extraction already needs.
Coordinates are PDF points measured from the top-left corner of the page.
"""

import re
import struct
import subprocess
from pathlib import Path

from traceability.retrieval import OCR_ENVIRONMENT

GS = ["gs", "-q", "-dBATCH", "-dNOPAUSE"]
OCR_DPI = 200
CHARACTER = re.compile(r'<char bbox="(-?\d+) (-?\d+) (-?\d+) (-?\d+)" c="([^"]*)"/>')
SPAN = re.compile(r'<span bbox="[^"]*" font="[^"]*" size="([\d.]+)">')
ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'"}


def page_arguments(pdf, pdf_page):
    return [f"-dFirstPage={pdf_page}", f"-dLastPage={pdf_page}", "-sOutputFile=-", str(Path(pdf).resolve())]


def page_png(pdf, pdf_page, dpi=110, colour=False):
    """One PDF page as PNG bytes."""
    device = "png16m" if colour else "pnggray"
    return subprocess.check_output([*GS, f"-sDEVICE={device}", f"-r{dpi}", *page_arguments(pdf, pdf_page)])


def png_size(data):
    """Width and height in pixels, read from the PNG header."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Not a PNG image")
    return struct.unpack(">II", data[16:24])


def text_characters(pdf, pdf_page):
    """Characters of a page's text layer as (character, x0, top, x1, bottom), in reading order as Ghostscript emits them."""
    output = subprocess.check_output([*GS, "-sDEVICE=txtwrite", "-dTextFormat=0", *page_arguments(pdf, pdf_page)],
                                     encoding="utf-8", errors="replace")
    characters, size = [], 10.0
    for line in output.splitlines():
        span = SPAN.search(line)
        if span:
            size = float(span.group(1))
            continue
        found = CHARACTER.search(line)
        if found:
            x0, baseline, x1, _, text = found.groups()
            text = ENTITIES.get(text, text)
            if text.strip():
                characters.append((text, int(x0), int(baseline) - 0.82 * size, int(x1), int(baseline) + 0.24 * size))
    return characters


def ocr_characters(pdf, pdf_page):
    """Recognized words of a scanned page, spread over their boxes one character at a time."""
    raster = subprocess.check_output([*GS, "-sDEVICE=pnggray", f"-r{OCR_DPI}", *page_arguments(pdf, pdf_page)])
    table = subprocess.check_output(["tesseract", "stdin", "stdout", "--psm", "3", "tsv"], input=raster,
                                    env=OCR_ENVIRONMENT).decode("utf-8", errors="replace")
    scale, characters = 72 / OCR_DPI, []
    for row in table.splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) < 12 or cells[0] != "5" or not cells[11].strip():
            continue
        left, top, width, height = (int(value) * scale for value in cells[6:10])
        word = cells[11].strip()
        step = width / len(word)
        characters.extend((letter, left + index * step, top, left + (index + 1) * step, top + height)
                          for index, letter in enumerate(word))
    return characters


def quote_boxes(characters, quote):
    """Rectangles (x0, top, x1, bottom) covering the quotation, one per line. Empty when it is not on the page.

    Matching ignores spacing, so a quotation that wraps across lines is still found.
    """
    target = "".join(quote.split())
    if not target:
        return []
    text = "".join(item[0] for item in characters)
    at = text.find(target)
    if at == -1:
        return []
    # A source character can hold more than one letter, such as a ligature. Map letters back to their source.
    owners = [index for index, item in enumerate(characters) for _ in item[0]]
    chosen = [characters[index] for index in sorted(set(owners[at:at + len(target)]))]
    boxes = []
    for _, x0, top, x1, bottom in chosen:
        last = boxes[-1] if boxes else None
        same_line = last is not None and abs(last[1] - top) < 0.6 * (bottom - top) and x0 >= last[0] - 1
        if same_line:
            boxes[-1] = [last[0], min(last[1], top), max(last[2], x1), max(last[3], bottom)]
        else:
            boxes.append([x0, top, x1, bottom])
    return [[round(value, 1) for value in box] for box in boxes]


def page_characters(pdf, pdf_page, method):
    """Character boxes for a page: from the text layer, or from recognition for a scanned page."""
    return ocr_characters(pdf, pdf_page) if method == "ocr" else text_characters(pdf, pdf_page)
