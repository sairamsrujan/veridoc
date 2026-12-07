#!/usr/bin/env python3
"""Run Qwen-Image-2.1-Turbo edits (editor E2) for <dir>/jobs.json in the mflux tool env:

  .cache/uv-tools/mflux/bin/python -I scripts/qwen21_run.py \
      --model-path models/qwen-image-2.1-turbo-q4 --dir data/corpus/ai/E2 --skip-existing

Same contract as flux_run.py: edit + null edit per job, outputs in <dir>/out/{edit,null}/,
one timing line per image in <dir>/timings.jsonl, summary in <dir>/run_stats.json.
Licence of the weights: Qwen Research License (non-commercial research use).
"""

from __future__ import annotations

import argparse
import json
import platform
import resource
import time
from importlib.metadata import version
from pathlib import Path

import mlx.core as mx
from mflux.models.common.resolution.config_resolution import ConfigResolution
from mflux.models.qwen21.variants.edit.qwen_image_21_edit import QwenImage21Edit

ROOT = Path(__file__).resolve().parents[1]
MODEL = "qwen-image-2.1-turbo"


def write_stats(root: Path, extra: dict) -> dict:
    rows = [json.loads(x) for x in (root / "timings.jsonl").read_text().splitlines()]
    secs = sorted(r["seconds"] for r in rows)
    stats = {**extra, "n_images_timed": len(secs),
             "seconds_per_image_mean": sum(secs) / len(secs),
             "seconds_per_image_median": secs[len(secs) // 2],
             "seconds_per_image_max": secs[-1],
             "mlx_peak_memory_gb_max": max(r["peak_gb"] for r in rows)}
    (root / "run_stats.json").write_text(json.dumps(stats, indent=1))
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", required=True)
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()
    root = args.dir

    jobs = json.loads((root / "jobs.json").read_text())
    if args.limit:
        jobs = jobs[:args.limit]
    n_total = len(jobs)
    if args.skip_existing:
        jobs = [j for j in jobs if not all(
            (root / "out" / k / f"{j['name']}.png").exists() for k in ("edit", "null"))]
    config = ConfigResolution.resolve_restricted(MODEL, "qwen-image-2.1",
                                                 model_path=args.model_path,
                                                 extra_keys=("qwen-image-2.1-turbo",),
                                                 base_model=None)
    t = time.perf_counter()
    model = QwenImage21Edit(quantize=None, model_path=args.model_path, model_config=config)
    load_s = time.perf_counter() - t

    for i, job in enumerate(jobs):
        src = root / "in" / f"{job['name']}.png"
        w, h = job["edit_size"]
        line = []
        for kind in ("edit", "null"):
            out = root / "out" / kind / f"{job['name']}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            t0 = time.perf_counter()
            image = model.generate_image(seed=job["seed"], prompt=job["prompts"][kind],
                                         width=w, height=h, guidance=1.0, image_paths=[src])
            image.save(out, export_json_metadata=False)
            s = time.perf_counter() - t0
            line.append(f"{kind} {s:.1f}s")
            with (root / "timings.jsonl").open("a") as fh:
                fh.write(json.dumps({"name": job["name"], "kind": kind, "seconds": s,
                                     "peak_gb": mx.get_peak_memory() / 1e9,
                                     "edit_size": job["edit_size"]}) + "\n")
        print(f"{i + 1}/{len(jobs)} {job['name']} {' '.join(line)} "
              f"peak {mx.get_peak_memory() / 1e9:.2f} GB", flush=True)

    stats = write_stats(root, {
        "editor": MODEL, "mflux": version("mflux"), "mlx": version("mlx"),
        "machine": platform.machine(), "n_jobs": n_total, "load_seconds_last_run": load_s,
        "process_max_rss_gb_last_run": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9,
    })
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
