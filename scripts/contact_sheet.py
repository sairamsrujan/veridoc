#!/usr/bin/env python3
"""Side-by-side field crops for visual review (the human half of the K2 quality gate).

  python -I scripts/contact_sheet.py --kinds C0 E1_edit C1_null --out data/pilot/sheets/e1.png
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

from veridoc.artifacts import ROOT
from veridoc.midv import load_templates


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kinds", nargs="+", required=True)
    ap.add_argument("--field", default="birth_date")
    ap.add_argument("--pad", type=int, default=24)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--every", type=int, default=1, help="take every k-th document")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    by = defaultdict(dict)
    for name in ("pilot_e0.jsonl", "pilot_e1.jsonl"):
        p = ROOT / "manifests" / name
        if p.exists():
            for line in p.read_text().splitlines():
                r = json.loads(line)
                by[r["group"]][r["kind"]] = r
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    groups = [g for g in by if all(k in by[g] for k in args.kinds)][::args.every][:args.n]

    rows = []
    for g in groups:
        tiles = []
        for k in args.kinds:
            img = Image.open(ROOT / by[g][k]["path"])
            b = docs[g].fields[args.field].box.expand(args.pad, *img.size)
            tiles.append(img.crop((b.x, b.y, b.x + b.w, b.y + b.h)))
        h = max(t.height for t in tiles)
        row = Image.new("RGB", (sum(t.width + 8 for t in tiles) + 170, h), "white")
        x = 0
        for t in tiles:
            row.paste(t, (x, 0))
            x += t.width + 8
        ImageDraw.Draw(row).text((x + 4, 4), g, fill=(200, 0, 0))
        rows.append(row)
    header = Image.new("RGB", (max(r.width for r in rows), 18), "white")
    ImageDraw.Draw(header).text((4, 3), "  |  ".join(args.kinds), fill=(0, 0, 0))
    rows.insert(0, header)
    sheet = Image.new("RGB", (max(r.width for r in rows), sum(r.height + 6 for r in rows)),
                      "white")
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 6
    sheet.thumbnail((1800, 2400))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    print(args.out, sheet.size)


if __name__ == "__main__":
    main()
