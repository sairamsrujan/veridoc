#!/usr/bin/env python3
"""Phase 1a: classical E0 edits + C3 controls on the 50-document pilot (train split only).

Per pilot document (field: birth_date, present in all ten types):
  C0          original, re-saved through the canonical pipeline
  C3          classical re-render of the SAME value (process control)
  E0_naive    classical retype of a new year; MRZ left stale
  E0_careful  E0_naive + MRZ birth date and check digits rewritten (MRZ passports only)

Quality is checked automatically with Tesseract: does OCR read the intended value?
Writes manifests/pilot_e0.jsonl and results/pilot_e0_quality.json.
"""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict

import numpy as np
import pytesseract
from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.edits import mrz_glyphs, replace_mrz_chars, retype_field, rng_for, shifted_date
from veridoc.imageio import canonical_save, load_rgb
from veridoc.midv import load_templates
from veridoc.mrz import date_to_yymmdd, parse_td3_line2, replace_fields, validate_td3_line2
from veridoc.splits import Item, check_leakage

OUT = ROOT / "data" / "pilot"
FIELD = "birth_date"
MRZ_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"


def norm(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def ocr(img: Image.Image, box, mrz: bool = False) -> str:
    b = box.expand(4, *img.size)
    crop = img.crop((b.x, b.y, b.x + b.w, b.y + b.h)).convert("L")
    crop = crop.resize((crop.width * 3, crop.height * 3), Image.LANCZOS)
    cfg = "--psm 7" + (f" -c tessedit_char_whitelist={MRZ_CHARS}" if mrz else "")
    return pytesseract.image_to_string(crop, config=cfg).strip().replace(" ", "")


def outside_change(a: Image.Image, b: Image.Image, mask: Image.Image, margin: int = 16) -> float:
    """Fraction of pixels well outside the edit mask that changed by more than 8 levels.
    The margin allows for 8x8/16x16 JPEG blocks that straddle the mask edge."""
    m = np.asarray(mask) > 0
    if margin:
        import cv2
        m = cv2.dilate(m.astype(np.uint8), np.ones((2 * margin + 1,) * 2, np.uint8)) > 0
    d = np.abs(np.asarray(a, int) - np.asarray(b, int)).max(axis=2)
    return float((d[~m] > 8).mean())


def glyph_banks(docs: dict, exclude: set[str]) -> dict[str, dict]:
    """Per MRZ type: glyphs cut from train-split documents that are not in the pilot.
    A careful forger can study other genuine specimens of the same document type."""
    split = {json.loads(line)["doc_id"]: json.loads(line)["split"]
             for line in (ROOT / "manifests" / "midv_templates.jsonl").read_text().splitlines()}
    banks: dict[str, dict] = defaultdict(dict)
    for doc_id, doc in sorted(docs.items()):
        if doc.mrz_lines is None or doc_id in exclude or split[doc_id] != "train":
            continue
        bank = banks[doc.doc_type]
        if len(bank) >= len(MRZ_CHARS):
            continue
        glyphs = mrz_glyphs(load_rgb(doc.image_path), doc.fields["mrz_line1"].box,
                            doc.mrz_lines[1])
        for c, g in glyphs.items():
            bank.setdefault(c, g)
    return banks


def main() -> None:
    pilot = json.loads((ROOT / "manifests" / "pilot50.json").read_text())["doc_ids"]
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    records, checks, secs = [], defaultdict(list), defaultdict(list)
    banks = glyph_banks(docs, set(pilot))

    def save(kind: str, doc, img: Image.Image, mask: Image.Image | None, **extra) -> Image.Image:
        name = f"{doc.doc_type}_{doc.index:02d}"
        path = OUT / kind / f"{name}.jpg"
        sha = canonical_save(img, path)
        if mask is not None:
            (OUT / "masks" / kind).mkdir(parents=True, exist_ok=True)
            mask.save(OUT / "masks" / kind / f"{name}.png")
        records.append({"path": str(path.relative_to(ROOT)), "group": doc.doc_id, "split": "train",
                        "kind": kind, "sha256": sha, "field": FIELD, **extra})
        return Image.open(path).convert("RGB")

    for doc_id in pilot:
        doc = docs[doc_id]
        img = load_rgb(doc.image_path)
        f = doc.fields[FIELD]
        old, new = f.value, shifted_date(f.value, rng_for(doc_id))

        c0 = save("C0", doc, img, None, old=old, new=old, attacker="none")
        checks["C0_ocr_reads_value"].append(norm(ocr(c0, f.box)) == norm(old))

        t = time.perf_counter()
        img3, m3 = retype_field(img, f.box, old, old)
        secs["C3"].append(time.perf_counter() - t)
        c3 = save("C3", doc, img3, m3, old=old, new=old, attacker="none")
        checks["C3_ocr_reads_value"].append(norm(ocr(c3, f.box)) == norm(old))

        t = time.perf_counter()
        imgn, mn = retype_field(img, f.box, old, new)
        secs["E0_naive"].append(time.perf_counter() - t)
        en = save("E0_naive", doc, imgn, mn, old=old, new=new, attacker="naive")
        read = norm(ocr(en, f.box))
        checks["E0_naive_ocr_reads_new"].append(read == norm(new))
        checks["E0_naive_ocr_reads_old"].append(read == norm(old))
        checks["E0_naive_outside_change_frac"].append(outside_change(c0, en, mn))

        if doc.mrz_lines:
            l1 = doc.mrz_lines[1]
            new_l1 = replace_fields(l1, birth_date=date_to_yymmdd(new))
            mbox = doc.fields["mrz_line1"].box
            t = time.perf_counter()
            imgc, mm, n_fb = replace_mrz_chars(imgn, mbox, l1, new_l1, bank=banks[doc.doc_type])
            secs["E0_careful_mrz"].append(time.perf_counter() - t)
            checks["E0_careful_font_fallback_glyphs"].append(n_fb)
            mask = Image.fromarray(np.maximum(np.asarray(mn), np.asarray(mm)))
            ec = save("E0_careful", doc, imgc, mask, old=old, new=new, attacker="careful",
                      mrz_old=l1, mrz_new=new_l1)
            for kind, im, truth in (("C0", c0, l1), ("E0_careful", ec, new_l1)):
                r = ocr(im, mbox, mrz=True)
                checks[f"{kind}_mrz_ocr_exact"].append(r == truth)
                v = validate_td3_line2(r)
                checks[f"{kind}_mrz_ocr_check_digits_valid"].append(v.all_valid is True)
                if v.all_valid is not None:
                    checks[f"{kind}_mrz_ocr_birth_date_matches_intended"].append(
                        parse_td3_line2(r).birth_date == parse_td3_line2(truth).birth_date)

    check_leakage([Item(r["path"], r["group"], r["split"], r["sha256"]) for r in records])
    with (ROOT / "manifests" / "pilot_e0.jsonl").open("w") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {}
    for k, v in checks.items():
        if k.endswith(("_frac", "_glyphs")):
            summary[k] = {"mean": float(np.mean(v)), "max": float(np.max(v)), "n": len(v)}
        else:
            summary[k] = {"rate": sum(v) / len(v), "k": int(sum(v)), "n": len(v)}
    write_result("pilot_e0_quality", {
        "field": FIELD,
        "n_docs": len(pilot),
        "n_files": {k: sum(r["kind"] == k for r in records) for k in
                    ("C0", "C3", "E0_naive", "E0_careful")},
        "ocr_engine": f"tesseract {pytesseract.get_tesseract_version()}",
        "checks": summary,
        "seconds_per_edit_mean": {k: float(np.mean(v)) for k, v in secs.items()},
        "note": "OCR rates measure edit legibility AND Tesseract's own error; read them against "
                "the C0 baseline, not as absolute quality.",
    })
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
