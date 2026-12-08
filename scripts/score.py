#!/usr/bin/env python3
"""Phase 3: score every corpus image with every detector, then evaluate (VERIDOC.md §7-8).

  d0                      D0_ela, D0_noise                (CPU, training-free)
  d4 --train-editor E1    DINOv2-base + logistic probe, two training recipes:
                            std   positives E{k}_edit, negatives C0
                            null  positives E{k}_edit, negatives C0 + C1_E{k} (null edits)
  vlm                     D5 Qwen3-VL "altered?" P(yes) on the field crop
                          D6 MRZ consistency (VLM reads MRZ + printed date), MRZ passports
  evaluate                results/eval_<detector>.json for every results/scores/*.jsonl

Scores go to results/scores/<detector>.jsonl as {path, group, split, kind, score}.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.detectors import d6_score, field_window, score_d0
from veridoc.evaluation import drop_failed_edits, edit_editor, evaluate, strip_prefix
from veridoc.midv import load_templates

SCORES = ROOT / "results" / "scores"
MANIFESTS = ("corpus_classical.jsonl", "corpus_E1.jsonl", "corpus_E2.jsonl",
             "corpus_laundered.jsonl")


def corpus_rows(splits: tuple[str, ...] = ("train", "val", "test")) -> list[dict]:
    rows = []
    for name in MANIFESTS:
        p = ROOT / "manifests" / name
        if p.exists():
            rows += [json.loads(x) for x in p.read_text().splitlines()]
    return [r for r in rows if r["split"] in splits]


def edit_status(rows: list[dict]) -> dict[str, dict[str, str]]:
    """Per-editor edit labels from scripts/check_edits.py. Refuses to go on without them."""
    status = {}
    for ed in sorted({e for r in rows if (e := edit_editor(r["kind"]))}):
        p = ROOT / "manifests" / f"edit_check_{ed}.jsonl"
        if not p.exists():
            raise SystemExit(f"{p.name} missing: run scripts/check_edits.py --editor {ed} "
                             "before scoring D4 or evaluating")
        status[ed] = {o["group"]: o["status"]
                      for o in map(json.loads, p.read_text().splitlines())}
    return status


def write_scores(name: str, rows: list[dict], scores: list, extra: list | None = None) -> None:
    SCORES.mkdir(parents=True, exist_ok=True)
    with (SCORES / f"{name}.jsonl").open("w") as fh:
        for i, (r, s) in enumerate(zip(rows, scores, strict=True)):
            rec = {k: r[k] for k in ("path", "group", "split", "kind")}
            rec["score"] = None if s is None else float(s)
            if extra:
                rec.update(extra[i])
            fh.write(json.dumps(rec) + "\n")
    print(f"{name}: {len(rows)} scores")


def _docs():
    return {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}


def cmd_d0(args) -> None:
    rows, docs = corpus_rows(), _docs()
    out = {"D0_ela": [], "D0_noise": []}
    for r in rows:
        img = Image.open(ROOT / r["path"]).convert("RGB")
        for k, v in score_d0(img, docs[r["group"]].fields[r["field"]].box).items():
            out[k].append(v)
    for k, v in out.items():
        write_scores(k, rows, v)


def _features(rows: list[dict], docs, model_name: str = "facebook/dinov2-base") -> np.ndarray:
    import torch
    from transformers import AutoImageProcessor, AutoModel

    cache = ROOT / "data" / "features" / "corpus_dinov2_base.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        have = dict(zip(z["paths"].tolist(), z["feats"], strict=True))
    else:
        have = {}
    todo = [r for r in rows if r["path"] not in have]
    if todo:
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        proc = AutoImageProcessor.from_pretrained(model_name)
        model = AutoModel.from_pretrained(model_name).to(device).eval()
        with torch.inference_mode():
            for i in range(0, len(todo), 16):
                batch = todo[i:i + 16]
                imgs = []
                for r in batch:
                    img = Image.open(ROOT / r["path"]).convert("RGB")
                    b = field_window(docs[r["group"]].fields[r["field"]].box, img.size)
                    imgs.append(img.crop((b.x, b.y, b.x + b.w, b.y + b.h)))
                x = proc(images=imgs, return_tensors="pt")["pixel_values"].to(device)
                h = model(pixel_values=x).last_hidden_state
                f = torch.cat([h[:, 0], h[:, 1:].mean(1)], 1).float().cpu().numpy()
                have.update({r["path"]: v for r, v in zip(batch, f, strict=True)})
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, paths=np.array(list(have)), feats=np.stack(list(have.values())))
    return np.stack([have[r["path"]] for r in rows])


def cmd_d4(args) -> None:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    ed = args.train_editor
    rows, docs = corpus_rows(), _docs()
    rows, dropped = drop_failed_edits(rows, edit_status(rows))
    X = _features(rows, docs)
    kind = np.asarray([r["kind"] for r in rows])
    split = np.asarray([r["split"] for r in rows])
    recipes = {"std": ("C0",), "null": ("C0", f"C1_{ed}")}
    report = {}
    for recipe, negs in recipes.items():
        def mask(s, negs=negs):
            return (split == s) & np.isin(kind, (f"{ed}_edit", *negs))
        best = None
        for c in (0.001, 0.01, 0.1, 1.0):
            clf = make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=5000))
            m = mask("train")
            clf.fit(X[m], kind[m] == f"{ed}_edit")
            mv = mask("val")
            val_auc = roc_auc_score(kind[mv] == f"{ed}_edit", clf.decision_function(X[mv]))
            if best is None or val_auc > best[0]:
                best = (val_auc, c, clf)
        val_auc, c, clf = best
        report[recipe] = {"C": c, "val_auc_train_task": val_auc,
                          "n_train": int(mask("train").sum()),
                          "n_train_edits": int((mask("train") & (kind == f"{ed}_edit")).sum()),
                          "negatives": list(negs)}
        keep = split != "train"
        name = f"D4_{recipe}_{ed}"
        sel = [r for r, k in zip(rows, keep, strict=True) if k]
        write_scores(name, sel, clf.decision_function(X[keep]).tolist())
    write_result(f"d4_training_{ed}", {"features": "dinov2-base CLS+mean, field window",
                                       "recipes": report,
                                       "failed_edits_dropped": dropped})


def cmd_vlm(args) -> None:
    import mlx.core as mx

    from veridoc.ocr import norm
    from veridoc.vlm import JUDGE, READ_DATE, READ_MRZ, VLM

    rows, docs = corpus_rows(("val", "test")), _docs()
    vlm = VLM.load()
    tok = vlm.tokenizer
    yes_ids = {tok.encode(w, add_special_tokens=False)[0] for w in ("yes", "Yes", " yes", " Yes")}
    no_ids = {tok.encode(w, add_special_tokens=False)[0] for w in ("no", "No", " no", " No")}
    tmp = ROOT / "data" / "vlm_crops"
    tmp.mkdir(parents=True, exist_ok=True)

    def crop(r, field, pad=8):
        img = Image.open(ROOT / r["path"])
        b = docs[r["group"]].fields[field].box.expand(pad, *img.size)
        p = tmp / f"{Path(r['path']).stem}_{r['kind']}_{field}.png"
        img.crop((b.x, b.y, b.x + b.w, b.y + b.h)).save(p)
        return str(p)

    ask = vlm.ask
    judge, read_mrz, read_date = JUDGE, READ_MRZ, READ_DATE
    d5, d6, d6_extra = [], [], []
    t0 = time.perf_counter()
    for i, r in enumerate(rows):
        _, res = ask(judge, crop(r, r["field"], pad=24), 1)
        lp = np.asarray(res.logprobs.tolist() if hasattr(res.logprobs, "tolist")
                        else res.logprobs, dtype=np.float64).ravel()
        d5.append(float(np.logaddexp.reduce(lp[list(yes_ids)])
                        - np.logaddexp.reduce(lp[list(no_ids)])))
        doc = docs[r["group"]]
        if doc.mrz_lines:
            mrz_text, _ = ask(read_mrz, crop(r, "mrz_line1"), 64)
            date_text, _ = ask(read_date, crop(r, r["field"]), 24)
            tokens = [t for t in mrz_text.upper().replace(" ", "").split() if t]
            mrz_line = max(tokens, key=len) if tokens else ""
            s, why = d6_score(mrz_line, date_text)
            d6.append(s)
            d6_extra.append({"reason": why, "printed_read_ok": norm(date_text) == norm(r["new"])})
        else:
            d6.append(None)
            d6_extra.append({"reason": "no_mrz"})
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(rows)} {time.perf_counter() - t0:.0f}s", flush=True)
        mx.clear_cache()
    write_scores("D5_vlm_judge", rows, d5)
    write_scores("D6_mrz", rows, d6, d6_extra)


def cmd_evaluate(args) -> None:
    summary = {}
    for p in sorted(SCORES.glob("*.jsonl")):
        all_rows = [json.loads(x) for x in p.read_text().splitlines()]
        all_rows, dropped = drop_failed_edits(all_rows, edit_status(all_rows))
        rows = [r for r in all_rows if not r["kind"].startswith("R_")]
        res = evaluate(rows, target_fpr=args.fpr, n_boot=args.boot)
        res["failed_edits_dropped"] = dropped
        write_result(f"eval_{p.stem}", res)
        laundered = strip_prefix(all_rows, "R_")
        if any(r["split"] == "test" for r in laundered):
            res_l = evaluate(laundered, target_fpr=args.fpr, n_boot=args.boot)
            write_result(f"eval_{p.stem}_laundered", res_l)
            summary[f"{p.stem}_laundered"] = {
                "edits": {k: {m: v.get(m) for m in ("auc_vs_original", "auc_vs_null", "eri")}
                          for k, v in res_l["edits"].items()}}
        summary[p.stem] = {
            "threshold_fpr_on_val_originals": args.fpr,
            "failed_edits_dropped": dropped,
            "edits": {k: {m: v.get(m) for m in ("auc_vs_original", "auc_vs_null", "eri",
                                                 "flag_rate")}
                      for k, v in res["edits"].items()},
            "controls_flag_rate": {k: v.get("flag_rate") for k, v in res["controls"].items()},
        }
    write_result("eval_summary", summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("d0")
    s = sub.add_parser("d4")
    s.add_argument("--train-editor", default="E1", choices=["E1", "E2"])
    sub.add_parser("vlm")
    s = sub.add_parser("evaluate")
    s.add_argument("--fpr", type=float, default=0.05)
    s.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    {"d0": cmd_d0, "d4": cmd_d4, "vlm": cmd_vlm, "evaluate": cmd_evaluate}[a.cmd](a)
