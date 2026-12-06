#!/usr/bin/env python3
"""Phase 1c smoke test: DINOv2 small/base feature extraction on Apple MPS (detector D4 input).

Measures seconds per image and memory on the 170 pilot images (C0, C3, E0_naive, E0_careful),
for whole pages (224 px) and field crops (224 px), checks that features are deterministic,
and caches them under data/features/ for the later probe. No accuracy is computed here:
the pilot is train-split only, and D4 is trained on train and scored on test (§8).
Writes results/smoke_dino.json.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModel

from veridoc.artifacts import ROOT, write_result
from veridoc.midv import load_templates

MODELS = ("facebook/dinov2-small", "facebook/dinov2-base")
OUT = ROOT / "data" / "features"


def images(recs, docs, mode: str):
    for r in recs:
        img = Image.open(ROOT / r["path"]).convert("RGB")
        if mode == "crop":
            b = docs[r["group"]].fields[r["field"]].box.expand(24, *img.size)
            img = img.crop((b.x, b.y, b.x + b.w, b.y + b.h))
        yield img


@torch.inference_mode()
def embed(model, proc, imgs, device, batch: int = 16) -> tuple[np.ndarray, float]:
    feats, t0 = [], time.perf_counter()
    buf = []
    for img in [*imgs, None]:
        if img is not None:
            buf.append(img)
        if buf and (img is None or len(buf) == batch):
            x = proc(images=buf, return_tensors="pt")["pixel_values"].to(device)
            h = model(pixel_values=x).last_hidden_state
            feats.append(torch.cat([h[:, 0], h[:, 1:].mean(1)], dim=1).float().cpu().numpy())
            buf = []
    if device == "mps":
        torch.mps.synchronize()
    return np.concatenate(feats), time.perf_counter() - t0


def main() -> None:
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    recs = [json.loads(line) for line in (ROOT / "manifests" / "pilot_e0.jsonl").open()]
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"device": device, "torch": torch.__version__, "n_images": len(recs), "models": {}}
    for name in MODELS:
        t = time.perf_counter()
        proc = AutoImageProcessor.from_pretrained(name)
        model = AutoModel.from_pretrained(name).to(device).eval()
        load_s = time.perf_counter() - t
        entry = {"load_seconds": load_s,
                 "params_m": sum(p.numel() for p in model.parameters()) / 1e6}
        for mode in ("page", "crop"):
            embed(model, proc, list(images(recs[:8], docs, mode)), device)  # warm-up
            f1, s1 = embed(model, proc, list(images(recs, docs, mode)), device)
            f2, _ = embed(model, proc, list(images(recs[:16], docs, mode)), device)
            entry[mode] = {
                "seconds_per_image": s1 / len(recs),
                "feature_dim": int(f1.shape[1]),
                "max_abs_diff_rerun": float(np.abs(f1[:16] - f2).max()),
            }
            np.savez_compressed(OUT / f"{Path(name).name}_{mode}_pilot.npz", feats=f1,
                                paths=np.array([r["path"] for r in recs]),
                                kinds=np.array([r["kind"] for r in recs]),
                                groups=np.array([r["group"] for r in recs]))
        if device == "mps":
            entry["mps_driver_allocated_gb"] = torch.mps.driver_allocated_memory() / 1e9
        report["models"][name] = entry
        del model
        if device == "mps":
            torch.mps.empty_cache()
    write_result("smoke_dino", report)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
