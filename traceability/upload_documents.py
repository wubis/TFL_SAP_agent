"""Bounded document readers for the hosted upload. No source file is written to disk."""

import base64
import io
from pathlib import Path
import re
import threading
import time
import zipfile

# PDFium cannot run concurrently, even on different documents.
_RENDER = threading.Lock()
LANGUAGE = "eng.traineddata"
# Where a live export carries the OCR language data: a folder beside the package. See language_data.
CARRIED = Path(__file__).resolve().parent.parent / "tessdata"
MAX_OCR = 12
MAX_IMAGES = 4
MAX_XML = 8_000_000
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(data):
    """Read body paragraphs and table cells in order. Ignore links, macros and embedded objects."""
    from defusedxml import ElementTree

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entry = archive.getinfo("word/document.xml")
        if entry.file_size > MAX_XML or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ValueError("Unsupported Word document")
        with archive.open(entry) as source:
            parts = []
            for event, node in ElementTree.iterparse(source, events=("end",), forbid_dtd=True):
                if node.tag == WORD + "t":
                    parts.append(node.text or "")
                elif node.tag in (WORD + "p", WORD + "tr", WORD + "br"):
                    parts.append("\n")
                elif node.tag in (WORD + "tc", WORD + "tab"):
                    parts.append("\t")
                node.clear()
    # Word has no stable page layout. Use numbered output headings as logical boundaries.
    return re.sub(r"(?im)^[ \t]*(?=(?:table|figure|listing)\s+[A-Z]?\d)", "\f",
                  "".join(parts).strip()).lstrip("\f")


def language_data(folders=None):
    """The folder that holds the English data Tesseract reads.

    The tessdata-eng wheel installs the file under share/ of the Python prefix, which is outside site-packages.
    A host that bundles only site-packages leaves it out and OCR then fails, so a live export carries its own
    copy beside the package, and that copy is looked for first.
    """
    if folders is None:
        folders = [CARRIED]
        try:
            import tessdata
        except ImportError:
            pass
        else:
            # A host installing wheels with --target can put share/ beside the module.
            folders += [Path(tessdata.data_path()), Path(tessdata.__file__).parent / "share/tessdata"]
    for folder in folders:
        if (Path(folder) / LANGUAGE).is_file():
            return Path(folder)
    raise RuntimeError("The English language data for OCR is not installed")


def render(data, number, color):
    import pypdfium2 as pdf

    with _RENDER, pdf.PdfDocument(data) as document:
        page = document[number - 1]
        scale = min(3.0, 2550 / max(page.get_size()))
        bitmap = page.render(scale=scale, grayscale=not color)
        try:
            return bitmap.to_pil().copy()
        finally:
            bitmap.close()
            page.close()


def recognize(data, texts, images):
    """OCR sparse SAP pages and graphical shells. Return the numbers whose text used OCR."""
    graphical = {n for n, text in texts.items() if images is not None and
                 (len(text.split()) < 20 or re.search(r"(?im)^\s*fig(?:ure)?\.?\s*\d", text))}
    selected = [n for n, text in texts.items() if not text.strip() or n in graphical
                or (images is None and len(text.split()) < 20)]
    if not selected:
        return set()
    if len(selected) > MAX_OCR or len(graphical) > MAX_IMAGES:
        raise ValueError("Select fewer pages. One upload can process 12 OCR pages and 4 shell images.")
    import tesserocr

    folder = language_data()
    used = set()
    started = time.monotonic()
    with tesserocr.PyTessBaseAPI(path=str(folder), lang="eng", oem=tesserocr.OEM.LSTM_ONLY) as api:
        for number in selected:
            if time.monotonic() - started > 35:
                raise ValueError("OCR took too long. Select fewer scanned pages.")
            image = render(data, number, number in graphical)
            if number in graphical:
                preview = image.convert("RGB")
                preview.thumbnail((1500, 1500))
                stream = io.BytesIO()
                preview.save(stream, format="JPEG", quality=85)
                images[number] = base64.b64encode(stream.getvalue()).decode("ascii")
            api.SetImage(image.convert("L"))
            api.SetSourceResolution(216)
            recognized = api.GetUTF8Text().strip()
            original = texts[number].strip()
            if recognized and (number in graphical or len(recognized.split()) > len(original.split())):
                texts[number] = (original + "\f" + recognized).strip() if number in graphical else recognized
                used.add(number)
    return used
