"""Stricter checks of a verified quotation, counted beside the frozen quotation rule.

traceability.quotes and traceability.sap_text decide whether a quotation is verified, and the
evaluated systems and the scorers keep using them unchanged. The checks here name four ways a
verified quotation can still mislead a reader (docs/known-defects.md). A report gives their counts
as separate measures. They change no status, no link, and no published figure.
"""

from traceability.quotes import _inside, find_whole

SIGNS = "-\u2212+.<>\u2264\u2265"  # a sign, a decimal point, or a comparison in front of a digit belongs to the number


def strict_find(quote, text):
    """Index of the first whole occurrence of `quote` that does not start in the middle of a number, or -1.

    find_whole takes "5 mg daily" from "-5 mg daily", from ".5 mg daily", and from "<5 mg daily". Here an
    occurrence that starts with a digit is refused when the character before it is one of SIGNS.
    """
    at = text.find(quote) if quote else -1
    while at >= 0:
        whole = not _inside(text, at, quote[0], -1) and not _inside(text, at + len(quote) - 1, quote[-1], 1)
        if whole and not (quote[0].isdigit() and at > 0 and text[at - 1] in SIGNS):
            return at
        at = text.find(quote, at + 1)
    return -1


def symbols_only(quote):
    """Whether the quotation holds no letter and no digit, such as a run of five hyphens."""
    return not any(character.isalnum() for character in quote)


def windows_with(sap, page, quote):
    """IDs of the passage windows on the page that contain the quotation, in page order.

    Sap.check reports the first. With more than one, the section and the passage of the link depend on
    which came first on the page.
    """
    quote = " ".join(quote.split())
    return [window.passage_id for window in sap.windows.get(page, []) if find_whole(quote, window.text) >= 0]


def link_flags(sap, page, quote):
    """Names of the stricter checks one verified quotation fails. `sap` is a traceability.sap_text.Sap.

    cut_from_a_number: every whole occurrence on the page starts inside a signed, decimal, or compared number.
    symbols_only: no letter and no digit.
    several_windows: more than one passage window on the page contains it.
    not_continuous_on_page: it is in no stretch of the page text. A quotation checked against a passage
    can run across a line that segmentation removed, such as a number alone on its line.
    """
    quote, text = " ".join(quote.split()), sap.text.get(page, "")
    on_page = find_whole(quote, text) >= 0
    checks = (("cut_from_a_number", on_page and strict_find(quote, text) < 0), ("symbols_only", symbols_only(quote)),
              ("several_windows", len(windows_with(sap, page, quote)) > 1), ("not_continuous_on_page", not on_page))
    return [name for name, failed in checks if failed]
