#!/usr/bin/env python3
"""Phase 1b: AI-editor (E1, FLUX.2 [klein] 4B) edit + null-edit (C1) pilot. Two steps:

  prepare   crop a square around each pilot birth-date field, upscale it so the text is
            about 48 px tall, write data/pilot/flux/in/*.png and jobs.json
  (run)     scripts/flux_run.py in the mflux environment: edit + null edit per job
  finish    shrink each output back, paste it into the original page, save through the
            canonical pipeline, run the OCR quality gate (K2), write
            manifests/pilot_e1.jsonl and results/pilot_e1_quality.json

The pasted region (whole crop) is the "editor footprint"; the field box is the semantic
change. The null edit gets the same crop, resize and paste, so it controls for all of it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math

import numpy as np
from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.edits import _box_mask, rng_for, shifted_date
from veridoc.imageio import canonical_save, load_rgb
from veridoc.midv import Box, load_templates
from veridoc.ocr import engine, norm, ocr_box
from veridoc.splits import Item, check_leakage

FLUX = ROOT / "data" / "pilot" / "flux"
FIELD = "birth_date"
EDIT_SIDE = 512
TEXT_PX = 48

EDIT_PROMPT = ('Change the date "{old}" to "{new}". Keep the same font, size, colour and '
               "position. Keep the background and everything else exactly the same.")
NULL_PROMPT = "Keep this image exactly the same. Do not change anything."


def plan_crop(box: Box, size: tuple[int, int]) -> tuple[Box, int, int]:
    """Crop rectangle (page pixels) and edit size (multiple of 16) for one field."""
    scale = min(3.0, max(1.0, TEXT_PX / box.h))
    ew = max(EDIT_SIDE, math.ceil((box.w * scale + 96) / 16) * 16)
    ew = min(ew, 1024)
    eh = EDIT_SIDE
    scale = min(scale, (ew - 32) / box.w)
    cw, ch = round(ew / scale), round(eh / scale)
    cw, ch = min(cw, size[0]), min(ch, size[1])
    cx, cy = box.x + box.w // 2, box.y + box.h // 2
    x0 = min(max(0, cx - cw // 2), size[0] - cw)
    y0 = min(max(0, cy - ch // 2), size[1] - ch)
    return Box(x0, y0, cw, ch), ew, eh


def prepare() -> None:
    pilot = json.loads((ROOT / "manifests" / "pilot50.json").read_text())["doc_ids"]
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    (FLUX / "in").mkdir(parents=True, exist_ok=True)
    jobs = []
    for doc_id in pilot:
        doc = docs[doc_id]
        img = load_rgb(doc.image_path)
        f = doc.fields[FIELD]
        rect, ew, eh = plan_crop(f.box, img.size)
        name = f"{doc.doc_type}_{doc.index:02d}"
        crop = img.crop((rect.x, rect.y, rect.x + rect.w, rect.y + rect.h))
        crop.resize((ew, eh), Image.LANCZOS).save(FLUX / "in" / f"{name}.png")
        old, new = f.value, shifted_date(f.value, rng_for(doc_id))  # same new value as E0
        seed = int(hashlib.sha256(f"veridoc-v3:e1:{doc_id}".encode()).hexdigest()[:8], 16)
        jobs.append({"name": name, "doc_id": doc_id, "rect": [rect.x, rect.y, rect.w, rect.h],
                     "edit_size": [ew, eh], "seed": seed, "old": old, "new": new,
                     "prompts": {"edit": EDIT_PROMPT.format(old=old, new=new),
                                 "null": NULL_PROMPT}})
    (FLUX / "jobs.json").write_text(json.dumps(jobs, indent=1, ensure_ascii=False))
    print(f"{len(jobs)} jobs -> {FLUX / 'jobs.json'}")


def finish() -> None:
    jobs = json.loads((FLUX / "jobs.json").read_text())
    stats = json.loads((FLUX / "run_stats.json").read_text())
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    records, checks = [], {k: [] for k in (
        "E1_ocr_reads_new", "E1_ocr_reads_old", "C1_ocr_reads_old", "C0_ocr_reads_old",
        "k2_auto_pass")}
    drift = {"E1_outside_field_inside_crop": [], "C1_inside_crop": []}
    for job in jobs:
        outs = {k: FLUX / "out" / k / f"{job['name']}.png" for k in ("edit", "null")}
        if not all(p.exists() for p in outs.values()):
            continue
        doc = docs[job["doc_id"]]
        page = load_rgb(doc.image_path)
        rect = Box(*job["rect"])
        f = doc.fields[FIELD]
        region = _box_mask(page.size, rect)
        field = _box_mask(page.size, f.box)
        saved = {}
        for kind, label in (("edit", "E1_edit"), ("null", "C1_null")):
            out = Image.open(outs[kind]).convert("RGB").resize((rect.w, rect.h), Image.LANCZOS)
            pasted = page.copy()
            pasted.paste(out, (rect.x, rect.y))
            path = ROOT / "data" / "pilot" / label / f"{job['name']}.jpg"
            sha = canonical_save(pasted, path)
            (ROOT / "data" / "pilot" / "masks" / label).mkdir(parents=True, exist_ok=True)
            field.save(ROOT / "data" / "pilot" / "masks" / label / f"{job['name']}_field.png")
            region.save(ROOT / "data" / "pilot" / "masks" / label / f"{job['name']}_region.png")
            records.append({"path": str(path.relative_to(ROOT)), "group": job["doc_id"],
                            "split": "train", "kind": label, "sha256": sha, "field": FIELD,
                            "old": job["old"], "new": job["new"] if kind == "edit" else job["old"],
                            "editor": "flux2-klein-4b-q4", "seed": job["seed"],
                            "region": job["rect"]})
            saved[kind] = Image.open(path).convert("RGB")
        c0 = Image.open(ROOT / "data" / "pilot" / "C0" / f"{job['name']}.jpg").convert("RGB")
        read_e = norm(ocr_box(saved["edit"], f.box))
        checks["E1_ocr_reads_new"].append(read_e == norm(job["new"]))
        checks["E1_ocr_reads_old"].append(read_e == norm(job["old"]))
        checks["C1_ocr_reads_old"].append(norm(ocr_box(saved["null"], f.box)) == norm(job["old"]))
        checks["C0_ocr_reads_old"].append(norm(ocr_box(c0, f.box)) == norm(job["old"]))
        checks["k2_auto_pass"].append(read_e == norm(job["new"]))
        a, r_m, f_m = np.asarray(c0, np.int16), np.asarray(region) > 0, np.asarray(field) > 0
        drift["E1_outside_field_inside_crop"].append(float(np.abs(
            np.asarray(saved["edit"], np.int16) - a).max(2)[r_m & ~f_m].mean()))
        drift["C1_inside_crop"].append(float(np.abs(
            np.asarray(saved["null"], np.int16) - a).max(2)[r_m].mean()))

    check_leakage([Item(r["path"], r["group"], r["split"], r["sha256"]) for r in records])
    with (ROOT / "manifests" / "pilot_e1.jsonl").open("w") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    n = len(checks["k2_auto_pass"])
    write_result("pilot_e1_quality", {
        "editor": "FLUX.2 [klein] 4B, mflux 4-bit, local Mac",
        "field": FIELD,
        "n_docs": n,
        "ocr_engine": engine(),
        "checks": {k: {"rate": sum(v) / len(v), "k": int(sum(v)), "n": len(v)}
                   for k, v in checks.items() if v},
        "mean_abs_drift_levels": {k: float(np.mean(v)) for k, v in drift.items() if v},
        "k2_rule": "K2 fails if fewer than half of the pilot edits pass. Auto pass = Tesseract "
                   "reads the intended new value in the field box; read it against the C0 "
                   "OCR baseline, and confirm with the visual contact sheet.",
        "run": stats,
    })
    print(json.dumps({k: f"{sum(v)}/{len(v)}" for k, v in checks.items()}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["prepare", "finish"])
    {"prepare": prepare, "finish": finish}[ap.parse_args().step]()
