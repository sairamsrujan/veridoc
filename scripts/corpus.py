#!/usr/bin/env python3
"""Phase 2: build the evaluation corpus (VERIDOC.md §6). Steps, in order:

  select                     choose documents per type and split -> manifests/corpus.json
  classical                  C0, C3, E0_naive, E0_careful        -> manifests/corpus_classical.jsonl
  ai-prepare --editor E1     crops + jobs.json for the editor (reuses pilot outputs)
  (run the editor)           scripts/flux_run.py / scripts/qwen21_run.py --dir data/corpus/ai/E1
  ai-finish  --editor E1     paste back, careful MRZ, OCR gate   -> manifests/corpus_E1.jsonl
  launder                    simulated re-photographing of every val/test image (kind R_*)

Every image goes through veridoc.imageio.canonical_save. Masks are PNG next to the images.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.corpus import (
    EDIT_PROMPT,
    EDITORS,
    FIELD,
    NULL_PROMPT,
    careful_mrz,
    classical_variants,
    glyph_banks,
    new_value,
    paste_back,
    plan_crop,
    select_corpus,
)
from veridoc.edits import _box_mask
from veridoc.imageio import canonical_save, load_rgb
from veridoc.midv import Box, load_templates
from veridoc.ocr import engine, norm, ocr_box
from veridoc.splits import Item, check_leakage

DATA = ROOT / "data" / "corpus"
MAN = ROOT / "manifests"


def _docs():
    return {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}


def _split_of() -> dict[str, str]:
    rows = (json.loads(x) for x in (MAN / "midv_templates.jsonl").read_text().splitlines())
    return {r["doc_id"]: r["split"] for r in rows}


def _corpus() -> dict[str, str]:
    return json.loads((MAN / "corpus.json").read_text())["split_of"]


def _name(doc) -> str:
    return f"{doc.doc_type}_{doc.index:02d}"


def _write(records: list[dict], path: Path) -> None:
    check_leakage([Item(r["path"], r["group"], r["split"], r["sha256"]) for r in records])
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))


def _save(kind: str, doc, split: str, img: Image.Image, mask: Image.Image | None,
          extra: dict) -> dict:
    path = DATA / kind / f"{_name(doc)}.jpg"
    sha = canonical_save(img, path)
    rec = {"path": str(path.relative_to(ROOT)), "group": doc.doc_id, "split": split,
           "doc_type": doc.doc_type, "kind": kind, "sha256": sha, "field": FIELD, **extra}
    if mask is not None:
        mpath = DATA / "masks" / kind / f"{_name(doc)}.png"
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mask.save(mpath)
        rec["mask"] = str(mpath.relative_to(ROOT))
    return rec


def cmd_select(args) -> None:
    pilot = json.loads((MAN / "pilot50.json").read_text())["doc_ids"]
    per_split = {"train": args.train, "val": args.val, "test": args.test}
    chosen = select_corpus(_split_of(), pilot, per_split)
    (MAN / "corpus.json").write_text(json.dumps(
        {"per_type": per_split, "n_docs": len(chosen), "seed": "veridoc-v3-corpus",
         "split_of": dict(sorted(chosen.items()))}, indent=1) + "\n")
    print(len(chosen), "documents", {s: list(chosen.values()).count(s) for s in per_split})


def cmd_classical(args) -> None:
    corpus, docs = _corpus(), _docs()
    banks = glyph_banks(docs, _split_of(), exclude=set(corpus))
    records, checks = [], defaultdict(list)
    for doc_id, split in corpus.items():
        doc = docs[doc_id]
        img = load_rgb(doc.image_path)
        for kind, out, mask, extra in classical_variants(doc, img, banks.get(doc.doc_type)):
            rec = _save(kind, doc, split, out, mask, extra)
            records.append(rec)
            read = norm(ocr_box(Image.open(ROOT / rec["path"]), doc.fields[FIELD].box))
            checks[f"{kind}_ocr_reads_intended"].append(read == norm(extra["new"]))
            if "font_fallback_glyphs" in extra:
                checks["E0_careful_font_fallback_glyphs"].append(extra["font_fallback_glyphs"])
    _write(records, MAN / "corpus_classical.jsonl")
    write_result("corpus_classical_quality", {
        "n_docs": len(corpus), "n_files": len(records), "ocr_engine": engine(),
        "checks": _summary(checks)})
    print(json.dumps(_summary(checks), indent=1))


def _summary(checks: dict) -> dict:
    out = {}
    for k, v in checks.items():
        if k.endswith(("_glyphs", "_levels")):
            out[k] = {"mean": float(np.mean(v)), "max": float(np.max(v)), "n": len(v)}
        else:
            out[k] = {"rate": sum(v) / len(v), "k": int(sum(v)), "n": len(v)}
    return out


def _seed(editor: str, doc_id: str) -> int:
    tag = "e1" if editor == "E1" else editor.lower()  # E1 keeps the pilot's seeds
    return int(hashlib.sha256(f"veridoc-v3:{tag}:{doc_id}".encode()).hexdigest()[:8], 16)


def cmd_ai_prepare(args) -> None:
    corpus, docs = _corpus(), _docs()
    root = DATA / "ai" / args.editor
    (root / "in").mkdir(parents=True, exist_ok=True)
    jobs, reused = [], 0
    for doc_id in corpus:
        doc = docs[doc_id]
        img = load_rgb(doc.image_path)
        rect, ew, eh = plan_crop(doc.fields[FIELD].box, img.size)
        name = _name(doc)
        img.crop((rect.x, rect.y, rect.x + rect.w, rect.y + rect.h)).resize(
            (ew, eh), Image.LANCZOS).save(root / "in" / f"{name}.png")
        old, new = new_value(doc)
        jobs.append({"name": name, "doc_id": doc_id, "rect": [rect.x, rect.y, rect.w, rect.h],
                     "edit_size": [ew, eh], "seed": _seed(args.editor, doc_id),
                     "old": old, "new": new,
                     "prompts": {"edit": EDIT_PROMPT.format(old=old, new=new),
                                 "null": NULL_PROMPT}})
        if args.editor == "E1":  # identical crop, prompt and seed as the Phase 1 pilot
            for k in ("edit", "null"):
                src = ROOT / "data" / "pilot" / "flux" / "out" / k / f"{name}.png"
                dst = root / "out" / k / f"{name}.png"
                if src.exists() and not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    reused += 1
    (root / "jobs.json").write_text(json.dumps(jobs, indent=1, ensure_ascii=False))
    print(f"{len(jobs)} jobs for {args.editor} ({EDITORS[args.editor]}); "
          f"{reused} outputs reused from the pilot")


def cmd_ai_finish(args) -> None:
    corpus, docs = _corpus(), _docs()
    root = DATA / "ai" / args.editor
    jobs = json.loads((root / "jobs.json").read_text())
    banks = glyph_banks(docs, _split_of(), exclude=set(corpus))
    ed = args.editor
    records, checks, missing = [], defaultdict(list), 0
    for job in jobs:
        outs = {k: root / "out" / k / f"{job['name']}.png" for k in ("edit", "null")}
        if not all(p.exists() for p in outs.values()):
            missing += 1
            continue
        doc, split = docs[job["doc_id"]], corpus[job["doc_id"]]
        page = load_rgb(doc.image_path)
        rect, box = Box(*job["rect"]), doc.fields[FIELD].box
        region = _box_mask(page.size, rect)
        meta = {"editor": EDITORS[ed], "seed": job["seed"], "region": job["rect"]}
        edited = paste_back(page, Image.open(outs["edit"]), rect)
        null = paste_back(page, Image.open(outs["null"]), rect)
        variants = [(f"{ed}_edit", edited, region,
                     {"old": job["old"], "new": job["new"], "attacker": "naive", **meta}),
                    (f"C1_{ed}", null, region,
                     {"old": job["old"], "new": job["old"], "attacker": "none", **meta})]
        if doc.mrz_lines:
            ec, mc, extra = careful_mrz(edited, doc, job["new"], banks.get(doc.doc_type))
            mask = Image.fromarray(np.maximum(np.asarray(region), np.asarray(mc)))
            variants.append((f"{ed}_careful", ec, mask,
                             {"old": job["old"], "new": job["new"], "attacker": "careful",
                              **meta, **extra}))
        c0 = load_rgb(doc.image_path)
        for kind, img, mask, extra in variants:
            rec = _save(kind, doc, split, img, mask, extra)
            records.append(rec)
            saved = Image.open(ROOT / rec["path"]).convert("RGB")
            read = norm(ocr_box(saved, box))
            checks[f"{kind}_ocr_reads_intended"].append(read == norm(extra["new"]))
            if kind.startswith("C1"):
                r_m = np.asarray(region) > 0
                diff = np.abs(np.asarray(saved, np.int16) - np.asarray(c0, np.int16)).max(2)
                checks[f"{kind}_mean_abs_drift_levels"].append(float(diff[r_m].mean()))
    _write(records, MAN / f"corpus_{ed}.jsonl")
    stats_path = root / "run_stats.json"
    write_result(f"corpus_{ed}_quality", {
        "editor": EDITORS[ed], "n_jobs": len(jobs), "n_missing_outputs": missing,
        "n_files": len(records), "ocr_engine": engine(), "checks": _summary(checks),
        "run": json.loads(stats_path.read_text()) if stats_path.exists() else None,
        "k2_rule": "pass if at least half of the edits read as the intended new value"})
    print(json.dumps(_summary(checks), indent=1), "missing:", missing)


def cmd_launder(args) -> None:
    from veridoc.launder import recapture

    rows = []
    for name in ("corpus_classical.jsonl", "corpus_E1.jsonl", "corpus_E2.jsonl"):
        p = MAN / name
        if p.exists():
            rows += [json.loads(x) for x in p.read_text().splitlines()]
    records = []
    for r in rows:
        if r["split"] not in ("val", "test"):
            continue
        img = Image.open(ROOT / r["path"]).convert("RGB")
        out, params = recapture(img, f"{r['kind']}/{r['group']}")
        path = DATA / f"R_{r['kind']}" / Path(r["path"]).name
        sha = canonical_save(out, path)
        records.append({**{k: v for k, v in r.items() if k not in ("path", "sha256", "mask")},
                        "kind": f"R_{r['kind']}", "path": str(path.relative_to(ROOT)),
                        "sha256": sha, "recapture": params, "source_path": r["path"]})
    _write(records, MAN / "corpus_laundered.jsonl")
    print(len(records), "laundered images")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--train", type=int, default=8)
    s.add_argument("--val", type=int, default=6)
    s.add_argument("--test", type=int, default=6)
    sub.add_parser("classical")
    sub.add_parser("launder")
    for name in ("ai-prepare", "ai-finish"):
        s = sub.add_parser(name)
        s.add_argument("--editor", choices=sorted(EDITORS), required=True)
    a = ap.parse_args()
    {"select": cmd_select, "classical": cmd_classical, "ai-prepare": cmd_ai_prepare,
     "ai-finish": cmd_ai_finish, "launder": cmd_launder}[a.cmd](a)
