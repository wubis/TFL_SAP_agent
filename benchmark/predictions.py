"""Per-component predictions of a run, stored without SAP text and restored to a run file from the SAP PDF.

A run file holds, for every component, the answer of a system and the SAP passages it cited or was shown.
The passages are SAP text, and the redistribution status of most SAPs is unverified, so run files are not
stored in the repository. This script makes the form that is stored. `pack` blanks the text of every passage
and keeps the rest: the component, the status, the two findings, the rationale, the open questions, the
quotations with their pages and passage IDs, the trace, and the run settings. `unpack` puts the text back
from the original SAP PDF, so the result is the run file as it was written, and every scorer reads it.

    python3 benchmark/predictions.py pack runs/agent-run.jsonl > agent-predictions.jsonl
    python3 benchmark/predictions.py unpack agent-predictions.jsonl --family FAMILY_ID --pdf sap.pdf > runs/agent-run.jsonl

A passage ID names its text. An ID of a window names a position on a page under the extractor the run
settings record. An ID of a span carries the word range and a hash of the words cut out, and the hash is
checked when the span is cut again. An ID of an unverified citation stands for the fixed note that says so.
`unpack` stops with an error when the PDF, the extractor, or an ID does not give the text back.

Reference answers are never read here.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traceability.retrieval import extract_pages, select_family  # noqa: E402
from traceability.sap_text import NOT_FOUND_TEXT, Sap  # noqa: E402

FORMAT = "predictions-without-sap-text-1"


def pack(entry):
    """A copy of one run-file entry with the text of every passage removed."""
    packed = json.loads(json.dumps(entry))
    for passage in packed["retrieval"]["candidates"]:
        passage["text"] = None  # the key stays in its place, so the restored entry has the same order of keys
    packed["packed"] = FORMAT
    return packed


def passage_text(passage_id, sap):
    """The text a passage ID names in this SAP. Raises ValueError when the ID does not fit the SAP as extracted."""
    prefix = f"{sap.sap_id}:p"
    if not passage_id.startswith(prefix):
        raise ValueError(f"{passage_id} is not a passage of {sap.sap_id}")
    page, _, rest = passage_id[len(prefix):].partition(":")
    if not page.isdigit():
        raise ValueError(f"{passage_id} names no page")
    page = int(page)
    if rest.startswith("unverified:"):
        return NOT_FOUND_TEXT
    if rest.startswith("span:"):
        try:
            _, words, cut = rest.split(":")
            start, end = (int(part) for part in words.split("-"))
        except ValueError:
            raise ValueError(f"{passage_id} is not a span ID") from None
        text = sap.text.get(page, "")
        span = " ".join(text.split()[start:end])
        if hashlib.sha256(span.encode("utf-8")).hexdigest()[:10] == cut:
            return span
        raise ValueError(f"{passage_id}: the words at that place on page {page} are not the words the run cut out")
    for window in sap.windows.get(page, []):
        if window.passage_id == passage_id:
            return window.text
    raise ValueError(f"{passage_id}: the SAP as extracted has no such passage")


def quoted_span(passage_id, entry):
    """For a span that is the quotation itself: the quotation of the entry whose hash the ID carries, or None."""
    cut = passage_id.rsplit(":", 1)[-1]
    quotes = [item["quote"] for item in entry["mapping"]["assessment"]["evidence"] if item["passage_id"] == passage_id]
    return next((quote for quote in quotes if hashlib.sha256(quote.encode("utf-8")).hexdigest()[:10] == cut), None)


def unpack(entry, sap):
    """The run-file entry a packed entry came from, with every passage text taken from the SAP."""
    if entry.get("packed") != FORMAT:
        raise ValueError("Not a packed entry of this format")
    restored = {key: value for key, value in json.loads(json.dumps(entry)).items() if key != "packed"}
    if restored["retrieval"]["sap_id"] != sap.sap_id:
        raise ValueError(f"The entry is for {restored['retrieval']['sap_id']}, and the SAP given is {sap.sap_id}")
    for passage in restored["retrieval"]["candidates"]:
        try:
            text = passage_text(passage["passage_id"], sap)
        except ValueError:
            # Sap.check falls back to the quotation alone when the cut does not contain it. The hash then names the quotation.
            text = quoted_span(passage["passage_id"], restored) if ":span:" in passage["passage_id"] else None
            if text is None:
                raise
        passage["text"] = text
    return restored


def read(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    packing = commands.add_parser("pack", help="Write a run file without SAP text")
    packing.add_argument("run", type=Path)
    unpacking = commands.add_parser("unpack", help="Write the run file again, with SAP text from the PDF")
    unpacking.add_argument("predictions", type=Path)
    unpacking.add_argument("--family", required=True)
    unpacking.add_argument("--pdf", type=Path, required=True, help="Original paired SAP PDF from the source manifest")
    args = parser.parse_args()
    try:
        if args.command == "pack":
            for entry in read(args.run):
                print(json.dumps(pack(entry), ensure_ascii=False))
            return
        entries = read(args.predictions)
        manifest = json.loads((ROOT / "data/source-manifest.json").read_text(encoding="utf-8"))
        family = select_family(manifest, args.family)
        ocr = {bool((entry.get("run_settings") or {}).get("ocr")) for entry in entries}
        if len(ocr) != 1:
            raise ValueError("The entries do not agree on whether OCR was used")
        sap = Sap(family["sap"], list(extract_pages(family["sap"], args.pdf, ocr=ocr.pop())))
        for entry in entries:
            print(json.dumps(unpack(entry, sap), ensure_ascii=False))
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"predictions.py: {error}")


if __name__ == "__main__":
    main()
