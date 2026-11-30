"""The one rule for whether a quotation counts as words of a text. Every check and every scorer uses it."""

JOINERS = ".,-'\u2019_/"


def find_whole(quote, text):
    """Index of the first place `quote` occurs in `text` as whole words and whole numbers, or -1.

    A match that starts or ends inside a word or a number does not count. "opulation" cannot stand for
    "population", "5 mg" cannot be cut from "10.5 mg", and "randomized" cannot be cut from
    "non-randomized". A footnote mark that extraction glued to a word is part of that word, so quote
    the word as the page gives it.
    """
    start = text.find(quote) if quote else -1
    while start >= 0:
        if not _inside(text, start, quote[0], -1) and not _inside(text, start + len(quote) - 1, quote[-1], 1):
            return start
        start = text.find(quote, start + 1)
    return -1


def _inside(text, at, edge, step):
    """Whether the quotation's edge character at text[at] continues, in direction `step`, into the same word or number."""
    near = text[at + step] if 0 <= at + step < len(text) else " "
    far = text[at + 2 * step] if 0 <= at + 2 * step < len(text) else " "
    if near.isalnum():
        return edge.isalnum() or edge in JOINERS
    return edge.isalnum() and near in JOINERS and far.isalnum()


def too_short(quote):
    """One very short word identifies nothing. Two words, or one word of five characters, is the least that counts."""
    return len(quote.split()) < 2 and len(quote) < 5
