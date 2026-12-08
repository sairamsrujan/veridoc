#!/usr/bin/env python3
"""Did the AI editor actually change the date? (run after `corpus.py ai-finish`)

  python -I scripts/check_edits.py --editor E1

AI editors sometimes return the field unchanged, or write a different value. Such an
"edit" is really a null edit, and counting it as a forgery would bias every result. Qwen3-VL
reads the printed date in each E{k}_edit image (it read 100% of pilot original dates
exactly; Tesseract misses about 1 in 5), and each document is labelled:

  applied    the read equals the intended new value
  unchanged  the read equals the old value
  other      anything else (partial edit, garbled text, or a misread)

Only "applied" edits enter the main results (scripts/score.py evaluate and d4); the failure
rate is a result in its own right. The careful variant shares the edited field, so it shares
the label. Output: manifests/edit_check_E{k}.jsonl, results/edit_check_E{k}.json
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.midv import load_templates
from veridoc.ocr import norm
from veridoc.vlm import MODEL_ID, READ_DATE, VLM


def status_of(read: str, old: str, new: str) -> str:
    r = norm(read)
    if r == norm(new):
        return "applied"
    if r == norm(old):
        return "unchanged"
    return "other"


def main() -> None:
    import mlx.core as mx

    ap = argparse.ArgumentParser()
    ap.add_argument("--editor", required=True, choices=["E1", "E2"])
    ap.add_argument("--manifest", type=Path, help="default manifests/corpus_E{k}.jsonl")
    args = ap.parse_args()
    ed = args.editor
    man = (args.manifest or ROOT / "manifests" / f"corpus_{ed}.jsonl").resolve()
    rows = [json.loads(x) for x in man.read_text().splitlines()]
    edits = [r for r in rows if r["kind"] == f"{ed}_edit"]
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    tmp = ROOT / "data" / "vlm_crops" / f"check_{ed}"
    tmp.mkdir(parents=True, exist_ok=True)

    vlm = VLM.load()
    out, t0 = [], time.perf_counter()
    for i, r in enumerate(edits):
        img = Image.open(ROOT / r["path"])
        b = docs[r["group"]].fields[r["field"]].box.expand(8, *img.size)
        crop = tmp / f"{Path(r['path']).stem}.png"
        img.crop((b.x, b.y, b.x + b.w, b.y + b.h)).save(crop)
        text, _ = vlm.ask(READ_DATE, str(crop), 24)
        out.append({"group": r["group"], "split": r["split"], "doc_type": r.get("doc_type"),
                    "old": r["old"], "new": r["new"], "read": text.strip(),
                    "status": status_of(text, r["old"], r["new"])})
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(edits)} {time.perf_counter() - t0:.0f}s", flush=True)
        mx.clear_cache()

    tag = ed if args.manifest is None else man.stem
    dest = ROOT / "manifests" / f"edit_check_{tag}.jsonl"
    dest.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
    counts = Counter(o["status"] for o in out)
    by_split = {s: dict(Counter(o["status"] for o in out if o["split"] == s))
                for s in sorted({o["split"] for o in out})}
    res = {"editor": ed, "reader": MODEL_ID, "manifest": str(man.relative_to(ROOT)),
           "n_edits": len(out), "counts": dict(counts),
           "applied_rate": counts["applied"] / len(out) if out else None,
           "by_split": by_split,
           "rule": "applied = VLM read of the printed field equals the intended new value"}
    write_result(f"edit_check_{tag}", res)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
