"""Restore only the archived repeat and hybrid runs, verify their digests and audit the scores offline.

Does not call a model, run the official held-out evaluator or alter its completion record.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import evaluate
import predictions
from traceability.retrieval import extract_pages
from traceability.sap_text import Sap

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "results/repeat-2026-12-17"
SYSTEMS = ("agent", "llm_baseline", "llm_two_pass", "hybrid")
FAMILIES = ("NCT03905330", "ISRCTN11079129", "NCT03975894")
TOKENS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def indexed(path):
    items = predictions.read(path)
    data = {r["component_id"]: r for r in items}
    require(len(data) == len(items), f"Duplicate IDs in {path}")
    return data


def restore(path, sap, hashes, out):
    records = []
    for row in predictions.read(path):
        if "mapping" in row:
            records.append(predictions.unpack(row, sap))
        else:
            # The retrieval-only CLI places the candidate list at the top level.
            require(row.pop("packed") == predictions.FORMAT, "Unknown retrieval format")
            for candidate in row["candidates"]:
                candidate["text"] = predictions.passage_text(
                    candidate["passage_id"], sap
                )
            records.append(row)
    raw = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records).encode()
    require(
        hashlib.sha256(raw).hexdigest() == hashes[path.name],
        f"Raw digest mismatch for {path.name}. Check PDF, Ghostscript and OCR versions.",
    )
    (out / path.name).write_bytes(raw)
    return records


def usage(records):
    counts = Counter()
    for r in records:
        a = r.get("agent") or r["baseline"]
        counts.update(calls=a["model_calls"], lookups=len(a.get("lookups", [])))
        for k in TOKENS:
            counts[k] += a["usage"][k]
        rank = r.get("rerank", {})
        if rank.get("called"):
            counts["ranking_calls"] += 1
            for k in TOKENS:
                counts["haiku_" + k] += rank["usage"].get(k) or 0

    def dollars(prefix, rates):
        return sum(counts[prefix + k] * price for k, price in zip(TOKENS, rates)) / 1e6

    counts["estimated_usd"] = round(
        dollars("", (4, 8, 0.2, 20)) + dollars("haiku_", (0.1, 0.2, 0.01, 0.5)), 8
    )
    return dict(counts)


def audit(sources, out):
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((ROOT / "data/source-manifest.json").read_text())
    hashes = json.loads((ARCHIVE / "raw-sha256.json").read_text())
    frozen = json.loads((ARCHIVE / "repeat.json").read_text())
    scores = {s: {} for s in SYSTEMS}
    totals = {s: Counter() for s in SYSTEMS}
    rows, audit_bm25 = [], {}
    for family_id in FAMILIES:
        family = predictions.select_family(manifest, family_id)
        pdf = sources / (family_id + ".pdf")
        pages = list(extract_pages(family["sap"], pdf, ocr=True))
        sap = Sap(family["sap"], pages)
        checked = evaluate.mappings.sap_sources(family, pdf)
        folder = ROOT / "benchmark/held_out" / family_id
        components = indexed(folder / "components.jsonl")
        refs = indexed(folder / "reference-annotations.jsonl")
        require(components.keys() == refs.keys(), family_id)
        types = {x["document_id"]: x["type"] for x in family["shells"]}
        groups = evaluate.exposure.groups(
            refs, evaluate.exposure.exposed_components(ROOT, "held_out")
        )

        def read(system):
            return restore(
                ARCHIVE / "predictions" / f"{system}-{family_id}.jsonl",
                sap,
                hashes,
                out,
            )

        keyword = read("search")
        retrieved = {r["component_id"]: r for r in keyword}
        require(len(keyword) == len(components) == len(retrieved), family_id)
        audit_bm25[family_id] = [
            evaluate.retrieval.coverage(refs, retrieved, k) for k in (1, 5, 10)
        ]
        require(
            audit_bm25[family_id]
            == frozen["retrieval"]["keyword_search"]["families"][family_id],
            "Retrieval disagreement",
        )
        by_id = {}
        for cid, component in components.items():
            expected = refs[cid]["assessment"]
            bm = evaluate.retrieval.coverage(
                {cid: refs[cid]}, {cid: retrieved[cid]}, 10
            )
            by_id[cid] = dict(
                family=family_id,
                component_id=cid,
                shell_type=types[component["shell_id"]],
                label=component["label"],
                reference=expected["status"],
                reference_rationale=expected["rationale"],
                anchors=len(expected["evidence"]),
                bm25_anchors=bm["matched_citation_anchors"],
                bm25_complete=bm["complete_components"] if expected["evidence"] else "",
            )
        for s in SYSTEMS:
            records = read(s)
            evaluate.mappings.same_extractor(records, s)
            require(
                len(records) == len(components)
                and {x["component"]["component_id"]: x["component"] for x in records}
                == components,
                f"Inventory mismatch for {s} {family_id}",
            )
            tally = evaluate.mappings.score(
                records, refs, types, sap=checked, extra_groups=groups
            )
            report = evaluate.mappings.report(family_id, tally["all"])
            if s != "hybrid":
                require(
                    report == frozen["systems"][s]["families"][family_id],
                    f"{s} does not match repeat",
                )
            scores[s][family_id] = dict(
                metrics=report,
                usage=usage(records),
                settings=evaluate.recorded_settings(records, s),
            )
            for name, t in tally.items():
                totals[s].setdefault(name, Counter()).update(t)
            for record in records:
                cid = record["component"]["component_id"]
                m = evaluate.mappings.score(
                    [record], {cid: refs[cid]}, types, sap=checked
                )["all"]
                v = evaluate.citation_counts([record], checked)
                fields = dict(
                    status=record["mapping"]["assessment"]["status"],
                    correct=int(m["status_correct"]),
                    anchors=m["matched_anchors"],
                    quoted=m["quoted_anchors"],
                    citations=v["citations"],
                    verified=v["verified_citations"],
                    lookups=len(record.get("agent", {}).get("lookups", [])),
                )
                for key, metric in [
                    ("complete", "complete_components"),
                    ("quote_complete", "complete_components_quotation_level"),
                ]:
                    fields[key] = int(m[metric]) if by_id[cid]["anchors"] else ""
                by_id[cid].update({s + "_" + k: val for k, val in fields.items()})
        rows.extend(by_id.values())
        print("Verified all five files for", family_id, flush=True)
    require(
        len(rows) == len({r["component_id"] for r in rows}) == 82,
        "Incomplete submission",
    )
    for s in SYSTEMS:
        pooled = {k: evaluate.mappings.report(k, v) for k, v in totals[s].items()}
        verified = sum(row[s + "_verified"] for row in rows)
        if s != "hybrid":
            require(
                pooled == frozen["systems"][s]["pooled"],
                f"Grouped score mismatch for {s}",
            )
            require(
                verified == frozen["systems"][s]["citation_accuracy"]["verified"],
                "Verification mismatch",
            )
        scores[s]["pooled"] = pooled
        scores[s]["verified"] = verified
    dump(out / "scores.json", dict(systems=scores, bm25=audit_bm25))
    with (out / "components.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=Path("sources"))
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="New private directory for restored SAP text",
    )
    args = parser.parse_args()
    audit(args.sources, args.out)
    for name in ["components.csv", "scores.json"]:
        require(
            (args.out / name).read_bytes() == (ARCHIVE / name).read_bytes(),
            f"{name} differs",
        )
    print(
        "Exact match for 328 predictions, 82 BM25 rankings, scores and component rows."
    )
