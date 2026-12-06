#!/usr/bin/env python3
"""Phase 0: index MIDV-2020 templates, assign group-aware splits, check MRZ, pick the pilot.

Writes
  manifests/midv_templates.jsonl   one row per document (paths, hashes, split, MRZ checks)
  manifests/pilot50.json           5 train-split documents per type (Phase 1 pilot)
  results/midv_inventory.json      counts only, with provenance

The manifest holds paths and hashes, never image bytes, so it can be committed.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import imagehash
from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.imageio import load_rgb, sha256_file
from veridoc.midv import DOC_TYPES, load_templates
from veridoc.mrz import date_to_yymmdd, parse_td3_line2, validate_td3_line2
from veridoc.splits import Item, assign_split, bucket, check_leakage

PILOT_PER_TYPE = 5


def mrz_report(doc) -> dict | None:
    lines = doc.mrz_lines
    if lines is None:
        return None
    line2 = lines[1]
    check = validate_td3_line2(line2)
    out = {
        "line2_len": len(line2),
        "check_digits_valid": check.all_valid,
        "per_field": {k: getattr(check, k) for k in
                      ("document_number", "birth_date", "expiry_date", "optional_data",
                       "composite")},
    }
    if check.all_valid is None:
        return out
    td3 = parse_td3_line2(line2)
    printed = {
        "document_number": doc.fields.get("number"),
        "birth_date": doc.fields.get("birth_date"),
        "expiry_date": doc.fields.get("expiry_date"),
    }
    agree = {}
    for name, f in printed.items():
        if f is None or not f.value:
            agree[name] = None
            continue
        if name == "document_number":
            agree[name] = td3.document_number.rstrip("<") == f.value.replace(" ", "")
        else:
            try:
                agree[name] = getattr(td3, name) == date_to_yymmdd(f.value)
            except ValueError:
                agree[name] = None
    out["mrz_matches_printed"] = agree
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=ROOT / "data" / "raw" / "midv2020")
    args = ap.parse_args()

    rows, items = [], []
    for doc in load_templates(args.root):
        with Image.open(doc.image_path) as raw:
            src_mode, size = raw.mode, raw.size
        rgb = load_rgb(doc.image_path)
        row = {
            "doc_id": doc.doc_id,
            "doc_type": doc.doc_type,
            "index": doc.index,
            "path": str(doc.image_path.relative_to(ROOT)),
            "sha256": sha256_file(doc.image_path),
            "phash": str(imagehash.phash(rgb)),
            "source_mode": src_mode,
            "width": size[0],
            "height": size[1],
            "split": assign_split(doc.doc_id),
            "n_fields": len(doc.fields),
            "mrz": mrz_report(doc),
        }
        rows.append(row)
        items.append(Item(row["path"], row["doc_id"], row["split"], row["sha256"], row["phash"]))

    check_leakage(items)  # raises on group / path / exact-bytes leakage

    # Near-duplicates across splits are expected here (same template, different person),
    # so they are reported, not fatal. Edits of one document always stay in one split.
    by_split = defaultdict(list)
    for it in items:
        by_split[it.split].append(int(it.phash, 16))
    min_cross = min(
        (a ^ b).bit_count()
        for s1, s2 in (("train", "val"), ("train", "test"), ("val", "test"))
        for a in by_split[s1] for b in by_split[s2]
    )

    pilot = []
    for t in DOC_TYPES:
        train = sorted((r for r in rows if r["doc_type"] == t and r["split"] == "train"),
                       key=lambda r: bucket(r["doc_id"], seed="veridoc-v3-pilot"))
        pilot += [r["doc_id"] for r in train[:PILOT_PER_TYPE]]

    out_dir = ROOT / "manifests"
    out_dir.mkdir(exist_ok=True)
    with (out_dir / "midv_templates.jsonl").open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out_dir / "pilot50.json").write_text(json.dumps(
        {"seed": "veridoc-v3-pilot", "per_type": PILOT_PER_TYPE, "split": "train",
         "doc_ids": pilot}, indent=2) + "\n")

    per_type = {}
    for t in DOC_TYPES:
        rs = [r for r in rows if r["doc_type"] == t]
        mrz = [r["mrz"] for r in rs if r["mrz"]]
        entry = {
            "n_docs": len(rs),
            "splits": dict(Counter(r["split"] for r in rs)),
            "source_modes": dict(Counter(r["source_mode"] for r in rs)),
            "n_with_mrz_label": len(mrz),
        }
        if mrz:
            entry["n_mrz_check_digits_valid"] = sum(m["check_digits_valid"] is True for m in mrz)
            entry["n_mrz_check_digits_invalid"] = sum(m["check_digits_valid"] is False
                                                      for m in mrz)
            entry["n_mrz_unparseable"] = sum(m["check_digits_valid"] is None for m in mrz)
            for field in ("document_number", "birth_date", "expiry_date"):
                vals = [m.get("mrz_matches_printed", {}).get(field) for m in mrz]
                entry[f"n_mrz_{field}_matches_printed"] = sum(v is True for v in vals)
                entry[f"n_mrz_{field}_differs_from_printed"] = sum(v is False for v in vals)
        per_type[t] = entry

    conflicts = [
        {"doc_id": r["doc_id"], "field": k}
        for r in rows if r["mrz"]
        for k, v in r["mrz"].get("mrz_matches_printed", {}).items() if v is False
    ]
    write_result("midv_inventory", {
        "n_docs": len(rows),
        "splits": dict(Counter(r["split"] for r in rows)),
        "source_modes": dict(Counter(r["source_mode"] for r in rows)),
        "n_with_mrz_label": sum(r["mrz"] is not None for r in rows),
        "leakage_check": "passed (group, path, sha256)",
        "min_phash_distance_across_splits": min_cross,
        "pilot_doc_ids": pilot,
        # Genuine templates whose printed field disagrees with their own MRZ (label AND image;
        # spot-checked visually for aze_passport/29 and grc_passport/40). These set D6's
        # false-alarm floor on originals and are kept in evaluation, not dropped.
        "mrz_printed_conflicts": conflicts,
        "per_type": per_type,
    })
    print("docs", len(rows), "| mrz", sum(r["mrz"] is not None for r in rows),
          "| conflicts", conflicts, "| pilot∩conflicts",
          sorted({c["doc_id"] for c in conflicts} & set(pilot)))


if __name__ == "__main__":
    main()
