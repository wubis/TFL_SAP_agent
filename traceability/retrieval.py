"""Page-bounded SAP retrieval for the TFL traceability project."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
NUMBERED_HEADING = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2}){0,4})\.?\s+[A-Z][A-Za-z -]{2,}\S?.*$")
UNNUMBERED_HEADING = re.compile(r"^[A-Z][A-Z -]{4,}[A-Z]$")
# Page furniture that needs no knowledge of the document: a confidentiality mark, a page counter, a bare page number.
# Running headers and footers are found per document by repeated_lines, so no rule here names a trial or a sponsor.
PAGE_FURNITURE = re.compile(r"^\s*(?:CONFIDENTIAL\b.*|Page \d+ of \d+|\d+)\s*$", re.IGNORECASE)
STOP_WORDS = frozenset("a an and as at be by for from in is of on or that the to using was will with".split())


@dataclass(frozen=True)
class Passage:
    passage_id: str
    page: int
    pdf_page: int
    section: str | None
    text: str
    extraction: str


def tokens(text):
    return [term for term in re.findall(r"[^\W_]+", text.casefold()) if term not in STOP_WORDS]


# Bump when extraction or segmentation changes. Cached page text from an older version is then never reused,
# and a run records the version so that it is not scored against passages cut by another one.
EXTRACTOR = "ghostscript-txtwrite+column-order+tesseract-psm3-200dpi/4"
EDGE_LINES = 8      # a running header or footer sits within this many lines of the top or bottom of a page
SCANNED_WORDS = 20  # a text layer with fewer words than this outside its furniture is a stamp on a scanned page
# One thread per Tesseract process. Its default threading stalls for minutes when several run at once.
OCR_ENVIRONMENT = {**os.environ, "OMP_THREAD_LIMIT": "1"}


@lru_cache(maxsize=None)
def tool_versions():
    """The Ghostscript and Tesseract versions on this machine. Different versions can extract different text."""
    found = []
    for command in (["gs", "--version"], ["tesseract", "--version"]):
        try:
            done = subprocess.run(command, capture_output=True, text=True, check=False)
            found.append(((done.stdout or done.stderr).strip().splitlines() or ["unknown"])[0])
        except OSError:
            found.append("not installed")
    return tuple(found)


def extract_pages(sap, pdf, *, ocr=False):
    """Yield (page, pdf_page, text, method) for the selected SAP pages.

    Set TRACEABILITY_SAP_CACHE to a directory to reuse extracted page text between runs. The cache key
    covers the PDF checksum, the page range, the OCR setting, the extractor version, and the installed
    Ghostscript and Tesseract versions. A cache file is trusted as written, so every run records
    whether the cache was on, and the held-out evaluation refuses a run that had it on.
    """
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != sap["source_pdf_sha256"]:
        raise ValueError("SAP PDF checksum does not match the selected family")
    first, last = sap["pdf_pages"]
    folder = os.environ.get("TRACEABILITY_SAP_CACHE")
    if not folder:
        yield from _extract(pdf, first, last, ocr)
        return
    key = hashlib.sha256(json.dumps([sap["source_pdf_sha256"], first, last, bool(ocr), EXTRACTOR,
                                     *tool_versions()]).encode()).hexdigest()
    cached = Path(folder) / f"{key}.json"
    if cached.is_file():
        yield from (tuple(page) for page in json.loads(cached.read_text(encoding="utf-8")))
        return
    pages = list(_extract(pdf, first, last, ocr))
    cached.parent.mkdir(parents=True, exist_ok=True)
    partial = cached.with_suffix(f".{os.getpid()}.tmp")
    partial.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    partial.replace(cached)
    yield from pages


def find_gutter(lines):
    """The two blank character columns between two text columns, as (start, end), or None for a one-column page.

    Ghostscript lays a page out with spaces, so two text columns sit side by side on each line with
    blanks between them. The gutter is the pair of adjacent character columns, near the middle of the
    page, that the most lines leave blank. It counts only when almost every line leaves it blank, both
    sides hold many lines, and the left side is running text that fills at least half its width on a
    typical line. The last condition keeps a table of short labels and values from being read as two
    columns.
    """
    filled = [line for line in lines if line.strip()]
    if len(filled) < 12:
        return None
    width = max(len(line) for line in filled)

    def clear(line, column):
        return line[column:column + 2].strip() == ""

    counts = {column: sum(clear(line, column) for line in filled) for column in range(int(width * 0.3), int(width * 0.7))}
    if not counts:
        return None
    most = max(counts.values())
    if most < len(filled) - max(1, len(filled) // 8):  # a heading or a table may cross the gutter
        return None
    best = [column for column, count in counts.items() if count == most]
    start = best[len(best) // 2]
    end = start + 2
    columns = [line for line in filled if clear(line, start)]
    left = [line for line in columns if line[:start].strip()]
    right = [line for line in columns if line[end:].strip()]
    both = [line for line in left if line[end:].strip()]
    if min(len(left), len(right)) < 8 or len(both) < 6 or 2 * min(len(left), len(right)) < max(len(left), len(right)):
        return None  # two columns of prose have a similar number of lines on each side
    margin = min(len(line) - len(line.lstrip()) for line in left)
    lengths = sorted(len(line[:start].strip()) for line in left)
    if lengths[len(lengths) // 2] < 0.5 * (start - margin):
        return None
    return start, end


def reorder_columns(text):
    """Return page text with a two-column layout read down the left column and then the right.

    Only the order of lines changes. Words and the spacing inside each column stay exactly as
    Ghostscript produced them, so a quotation taken from one column is unaffected. A line that crosses
    the gutter, such as a running header or a full-width heading, stays in place and ends the block of
    columns above it.
    """
    lines = [line.rstrip("\r") for line in text.split("\n")]
    gutter = find_gutter(lines)
    if gutter is None:
        return text
    start, end = gutter
    out, left, right = [], [], []

    def flush():
        out.extend([*left, *right])
        left.clear()
        right.clear()

    for line in lines:
        if line[start:end].strip():
            flush()
            out.append(line)
            continue
        left.append(line[:start].rstrip())
        right.append(line[end:].rstrip() if len(line) > end else "")
    flush()
    return "\n".join(out)


def masked(line):
    """A line with its numbers masked and its spacing and case removed, so "Page 3 of 46" and "Page 4 of 46" are one line."""
    return re.sub(r"\d+", "#", " ".join(line.split())).casefold()


def edge_lines(lines):
    """Indices of the first and last EDGE_LINES lines of a page that are not blank."""
    filled = [index for index, line in enumerate(lines) if line.strip()]
    return set(filled[:EDGE_LINES]) | set(filled[-EDGE_LINES:])


def repeated_lines(texts):
    """Running headers and footers: lines that recur at the top or bottom of many of a document's pages.

    A line counts when it sits within EDGE_LINES lines of the top or bottom of at least four pages in
    ten, and of at least three pages. Four in ten lets a header that alternates between odd and even
    pages count. Lines are compared with numbers masked. A document of fewer than four pages gives
    nothing, because a repeat there says too little. Only lines that contain a letter are
    considered, so a row of bare numbers is never taken for a header.
    """
    texts = list(texts)
    if len(texts) < 4:
        return frozenset()
    seen = Counter()
    for text in texts:
        lines = text.splitlines()
        seen.update({masked(lines[index]) for index in edge_lines(lines) if any(character.isalpha() for character in lines[index])})
    need = max(3, math.ceil(0.4 * len(texts)))
    return frozenset(line for line, count in seen.items() if count >= need)


def furniture_lines(text, repeated):
    """Indices of the lines of a page that are furniture.

    A confidentiality mark, a page counter, or a bare page number is furniture anywhere. A repeated
    line is furniture only at the top or bottom of the page, so a sentence or a table header that
    recurs in the body of many pages stays in the text.
    """
    lines = text.splitlines()
    edges = edge_lines(lines)
    return {index for index, line in enumerate(lines)
            if PAGE_FURNITURE.match(line) is not None or (index in edges and masked(line) in repeated)}


def own_words(text, repeated):
    """How many words a page's text layer has outside its furniture."""
    skip = furniture_lines(text, repeated)
    return sum(len(tokens(line)) for index, line in enumerate(text.splitlines()) if index not in skip)


def _extract(pdf, first, last, ocr):
    command = ["gs", "-q", "-dBATCH", "-dNOPAUSE"]
    layers = {}
    for pdf_page in range(first, last + 1):
        page_args = [f"-dFirstPage={pdf_page}", f"-dLastPage={pdf_page}", "-sOutputFile=-", str(pdf.resolve())]
        layers[pdf_page] = subprocess.check_output([*command, "-sDEVICE=txtwrite", *page_args], encoding="utf-8")
    # A scanned page often still carries a header or a stamp as text. Such a page has almost no words of its own,
    # whether or not the header recurs often enough to be recognised as one.
    repeated = repeated_lines(layers.values())
    for pdf_page in range(first, last + 1):
        page_args = [f"-dFirstPage={pdf_page}", f"-dLastPage={pdf_page}", "-sOutputFile=-", str(pdf.resolve())]
        text = layers[pdf_page]
        method = "pdf_text"
        if ocr and own_words(text, repeated) < SCANNED_WORDS:
            raster = subprocess.check_output([*command, "-sDEVICE=pnggray", "-r200", *page_args])
            text = subprocess.check_output(["tesseract", "stdin", "stdout", "--psm", "3"], input=raster,
                                           env=OCR_ENVIRONMENT).decode("utf-8")
            method = "ocr"
        if method == "pdf_text":
            text = reorder_columns(text)
        yield pdf_page - first + 1, pdf_page, text, method


def segment_pages(sap_id, pages):
    pages = list(pages)
    repeated = repeated_lines(text for _, _, text, method in pages if method != "ocr")
    section = None
    for page, pdf_page, text, method in pages:
        if method == "ocr":
            section = None
        lines = []
        ordinal = 0
        # A recognized page is compared with the same header lines. Recognition often reproduces them exactly.
        furniture = furniture_lines(text, repeated)
        for number, line in enumerate([*text.splitlines(), None]):
            clean = " ".join(line.split()) if line is not None else ""
            if number in furniture or PAGE_FURNITURE.match(clean) or re.search(r"\.{4,}\s*\d+\s*$", clean):
                continue
            numbered = NUMBERED_HEADING.fullmatch(clean)
            heading = numbered is not None or UNNUMBERED_HEADING.fullmatch(clean) is not None
            if heading or (not clean and method != "ocr") or line is None:
                words = " ".join(lines).split()
                step = 60
                for start in range(0, len(words), step):
                    window = words[start:start + 90]
                    ordinal += 1
                    source_key = f"ocr:{ordinal}" if method == "ocr" else str(ordinal)
                    yield Passage(f"{sap_id}:p{page}:{source_key}", page, pdf_page, section, " ".join(window), method)
                    if start + 90 >= len(words):
                        break
                lines = []
            if heading:
                section = clean
            elif clean:
                lines.append(clean)


class BM25:
    def __init__(self, passages):
        self.passages = list(passages)
        if not self.passages:
            raise ValueError("No SAP passages were extracted")
        self.counts = [Counter(tokens(passage.text + " " + (passage.section or ""))) for passage in self.passages]
        self.lengths = [sum(counts.values()) for counts in self.counts]
        self.mean_length = sum(self.lengths) / len(self.lengths)
        if not self.mean_length:
            raise ValueError("No searchable terms were extracted from the SAP")
        frequency = Counter(term for counts in self.counts for term in counts)
        total = len(self.passages)
        self.idf = {term: math.log1p((total - count + 0.5) / (count + 0.5)) for term, count in frequency.items()}

    def search(self, query, limit):
        scores = []
        for index, counts in enumerate(self.counts):
            norm = 1.2 * (0.25 + 0.75 * self.lengths[index] / self.mean_length)
            score = sum(
                weight * self.idf[term] * (2.2 * counts[term]) / (counts[term] + norm)
                for term, weight in query.items() if term in counts
            )
            if score > 0:
                scores.append((score, index))
        scores.sort(key=lambda item: (-item[0], item[1]))
        return [{**asdict(self.passages[index]), "score": score} for score, index in scores[:limit]]


def component_query(component):
    context = component["context"]
    contextual_values = [context["population"], context["endpoint"], context["visit"],
                         *context["treatment_groups"], *context["surrounding_labels"]]
    query = dict.fromkeys(tokens(" ".join(value for value in contextual_values if value)), 1)
    label_terms = tokens(component["label"])
    query.update(dict.fromkeys(label_terms, 2))
    return query


def select_family(manifest, family_id):
    family = next((item for item in manifest["families"] if item["family_id"] == family_id), None)
    if manifest["partition_status"] != "frozen" or family is None or family["source_status"] != "verified_pair":
        raise ValueError("Select a verified family from the frozen source manifest")
    return family


def trial_name(family):
    """The short name people use for a trial: its study name when that is one word, else its protocol ID."""
    study, protocol = family.get("study_name") or "", family.get("protocol_id") or ""
    return study if study and " " not in study else protocol or study or family["family_id"]


def read_components(component_path):
    for line_number, line in enumerate(component_path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            yield json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Component line {line_number}: {exc.msg}") from exc


def retrieve(manifest, family_id, pdf, component_path, limit, *, ocr=False):
    return retrieve_components(select_family(manifest, family_id), pdf, read_components(component_path), limit, ocr=ocr)


def retrieve_components(family, pdf, records, limit, *, ocr=False):
    family_id = family["family_id"]
    sap = family["sap"]
    if not sap.get("pdf_pages") or not sap.get("source_pdf_sha256"):
        raise ValueError("The selected SAP has no verified PDF page range and checksum")
    if limit < 1:
        raise ValueError("Top-k must be positive")
    schema = json.loads((ROOT / "schemas/traceability.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    components = []
    component_ids = set()
    shells = {shell["document_id"]: shell for shell in family["shells"]}
    for line_number, component in enumerate(records, 1):
        if not isinstance(component, dict) or component.get("record_type") != "component" or not validator.is_valid(component):
            raise ValueError(f"Component line {line_number}: expected a schema-valid component record")
        shell = shells.get(component["shell_id"])
        if (component["family_id"] != family_id or shell is None or shell["version"] != component["shell_version"]
                or shell["linked_sap_id"] != sap["document_id"]):
            raise ValueError(f"Component {component['component_id']} does not match the selected SAP and shell version")
        if component["component_id"] in component_ids:
            raise ValueError(f"Duplicate component ID {component['component_id']}")
        component_ids.add(component["component_id"])
        components.append(component)
    if not components:
        raise ValueError("No component records were supplied")
    index = BM25(segment_pages(sap["document_id"], extract_pages(sap, pdf, ocr=ocr)))
    for component in components:
        yield {
            "component_id": component["component_id"], "sap_id": sap["document_id"],
            "sap_version": sap["version"], "shell_id": component["shell_id"],
            "constructed_shell": shells[component["shell_id"]]["authenticity"] == "constructed",
            "candidates": index.search(component_query(component), limit),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--components", type=Path, required=True, help="JSONL inventory of shell components")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--ocr", action="store_true", help="Use Tesseract for SAP pages with no usable text layer")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
    try:
        from traceability.provenance import run_settings
        settings = run_settings("keyword_search", method="BM25", top_k=args.top_k, ocr=args.ocr)
        for result in retrieve(manifest, args.family, args.pdf, args.components, args.top_k, ocr=args.ocr):
            print(json.dumps({**result, "run_settings": settings}, ensure_ascii=False))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
