"""The selected SAP pages as text a model can read whole, with quotation checks against that text."""

import hashlib

from traceability.retrieval import segment_pages

NOT_FOUND_TEXT = "Quotation not found in the text of the cited SAP page."


def find_whole(quote, text):
    """Index of the first place `quote` occurs in `text` as whole words, or -1.

    A match that starts or ends inside a word does not count, so a fragment such as "opulation"
    cannot stand for a passage that says "population".
    """
    start = text.find(quote) if quote else -1
    while start >= 0:
        end = start + len(quote)
        inside_before = start > 0 and text[start - 1].isalnum() and quote[0].isalnum()
        inside_after = end < len(text) and text[end].isalnum() and quote[-1].isalnum()
        if not inside_before and not inside_after:
            return start
        start = text.find(quote, start + 1)
    return -1


def too_short(quote):
    """A quotation of one short word identifies nothing. Two words, or twelve characters, is the least that counts."""
    return len(quote.split()) < 2 and len(quote) < 12


class Sap:
    """The selected SAP pages as the model sees them, plus the passage windows used to locate quotations."""

    def __init__(self, sap, pages):
        pages = list(pages)
        self.sap_id, self.version = sap["document_id"], sap["version"]
        self.pages = [(page, pdf_page, " ".join(text.split()), method) for page, pdf_page, text, method in pages]
        if not any(text for _, _, text, _ in self.pages):
            raise ValueError("No SAP text was extracted")
        self.text = {page: text for page, _, text, _ in self.pages}
        self.pdf_page = {page: pdf_page for page, pdf_page, _, _ in self.pages}
        self.method = {page: method for page, _, _, method in self.pages}
        self.windows = {}
        for passage in segment_pages(self.sap_id, pages):
            self.windows.setdefault(passage.page, []).append(passage)

    def document(self):
        parts = [f"SAP {self.sap_id}, version {self.version}. Pages are numbered within the SAP."]
        for page, _, text, method in self.pages:
            note = " (text recognized from a scanned page)" if method == "ocr" else ""
            parts.append(f"=== SAP page {page}{note} ===\n{text}")
        return "\n\n".join(parts)

    def page_range(self):
        numbers = [page for page, _, _, _ in self.pages]
        return min(numbers), max(numbers)

    def pages_with(self, quote):
        """SAP pages whose text contains the quotation."""
        quote = " ".join(quote.split())
        return sorted(page for page, text in self.text.items() if find_whole(quote, text) >= 0)

    def check(self, page, quote):
        """Classify one citation. For a verified one, return a source passage that contains the quotation.

        The passage is the agent's own window when the quotation sits inside one. A quotation that
        crosses windows or paragraphs gets a span of the same size cut from the page around it, so it
        is scored and adjudicated like any other verified link. The quotation must be whole words of
        the page and long enough to identify a passage.
        """
        quote = " ".join(quote.split())
        text = self.text.get(page, "")
        if too_short(quote):
            return "too_short", None
        at = find_whole(quote, text)
        if at >= 0:
            inside = next((window for window in self.windows.get(page, []) if find_whole(quote, window.text) >= 0), None)
            if inside is not None:
                return "verified", {"passage_id": inside.passage_id, "section": inside.section, "text": inside.text,
                                    "extraction": inside.extraction}
            words, before = text.split(), len(text[:at].split())
            room = max(0, 90 - len(quote.split())) // 2
            # Whole words either side, then widen to the nearest word boundaries that still contain the quotation.
            start, end = max(0, before - room - 1), min(len(words), before + len(quote.split()) + room + 1)
            span = " ".join(words[start:end])
            if quote not in span:
                span = quote
            # The ID names the exact words cut out, so two different spans on one page never share an ID.
            cut = hashlib.sha256(span.encode("utf-8")).hexdigest()[:10]
            return "verified", {"passage_id": f"{self.sap_id}:p{page}:span:{start}-{end}:{cut}", "section": None, "text": span,
                                "extraction": self.method[page]}
        return ("on_another_page" if self.pages_with(quote) else "not_found"), None

    def cite(self, page, quote, number):
        """Check one citation and return (outcome, passage record) ready for a run file.

        An unverified quotation still gets a record, flagged, so it can be counted and reviewed.
        """
        outcome, window = self.check(page, quote)
        if window is not None:
            return outcome, {**window, "page": page, "pdf_page": self.pdf_page[page], "score": 0.0}
        return outcome, {"passage_id": f"{self.sap_id}:p{page}:unverified:{number}", "page": page,
                         "pdf_page": self.pdf_page.get(page, page), "section": None, "text": NOT_FOUND_TEXT,
                         "extraction": self.method.get(page, "pdf_text"), "score": 0.0}
