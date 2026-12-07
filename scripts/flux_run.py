#!/usr/bin/env python3
"""Run FLUX.2 [klein] 4B edits for data/pilot/flux/jobs.json. Runs in the mflux tool env:

  .cache/uv-tools/mflux/bin/python -I scripts/flux_run.py --model-path models/flux2-klein-4b-q4

Depends only on mflux, mlx and Pillow (not on the veridoc package). Loads the model once,
runs the edit and the null edit per job, and writes data/pilot/flux/run_stats.json with
seconds per image and MLX peak memory, so the numbers come from this run.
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
from mflux.models.common.config.model_config import AVAILABLE_MODELS
from mflux.models.common.resolution.config_resolution import ConfigResolution
from mflux.models.flux2.variants import Flux2KleinEdit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = "flux2-klein-4b"


def write_stats(flux: Path, extra: dict) -> dict:
    """Summarise every timing ever logged in <dir>/timings.jsonl (survives interruptions)."""
    rows = [json.loads(x) for x in (flux / "timings.jsonl").read_text().splitlines()]
    secs = [r["seconds"] for r in rows]
    stats = {**extra, "n_images_timed": len(secs),
             "seconds_per_image_mean": sum(secs) / len(secs),
             "seconds_per_image_median": sorted(secs)[len(secs) // 2],
             "seconds_per_image_max": max(secs),
             "mlx_peak_memory_gb_max": max(r["peak_gb"] for r in rows)}
    (flux / "run_stats.json").write_text(json.dumps(stats, indent=1))
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", required=True)
    ap.add_argument("--dir", type=Path, default=ROOT / "data" / "pilot" / "flux",
                    help="folder with jobs.json and in/; outputs go to out/")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--skip-existing", action="store_true",
                    help="resume an interrupted run; timings then cover only the new jobs")
    args = ap.parse_args()
    FLUX = args.dir

    jobs = json.loads((FLUX / "jobs.json").read_text())
    if args.limit:
        jobs = jobs[:args.limit]
    n_total = len(jobs)
    if args.skip_existing:
        jobs = [j for j in jobs if not all(
            (FLUX / "out" / k / f"{j['name']}.png").exists() for k in ("edit", "null"))]
    family = tuple(k for k in AVAILABLE_MODELS if k.startswith("flux2-") and k != DEFAULT)
    config = ConfigResolution.resolve_restricted(DEFAULT, DEFAULT, model_path=args.model_path,
                                                 extra_keys=family, base_model=None)
    t = time.perf_counter()
    model = Flux2KleinEdit(model_config=config, quantize=None, model_path=args.model_path)
    load_s = time.perf_counter() - t

    secs: dict[str, list[float]] = {"edit": [], "null": []}
    for i, job in enumerate(jobs):
        src = FLUX / "in" / f"{job['name']}.png"
        w, h = job["edit_size"]
        for kind in ("edit", "null"):
            out = FLUX / "out" / kind / f"{job['name']}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            t0 = time.perf_counter()
            image = model.generate_image(seed=job["seed"], prompt=job["prompts"][kind],
                                         width=w, height=h, guidance=1.0, image_paths=[src],
                                         num_inference_steps=args.steps,
                                         scheduler="flow_match_euler_discrete")
            image.save(path=str(out), export_json_metadata=False)
            secs[kind].append(time.perf_counter() - t0)
            with (FLUX / "timings.jsonl").open("a") as fh:
                fh.write(json.dumps({"name": job["name"], "kind": kind,
                                     "seconds": secs[kind][-1],
                                     "peak_gb": mx.get_peak_memory() / 1e9,
                                     "edit_size": job["edit_size"]}) + "\n")
        print(f"{i + 1}/{len(jobs)} {job['name']} edit {secs['edit'][-1]:.1f}s "
              f"null {secs['null'][-1]:.1f}s peak {mx.get_peak_memory() / 1e9:.2f} GB", flush=True)

    stats = write_stats(FLUX, {
        "mflux": version("mflux"), "mlx": version("mlx"), "machine": platform.machine(),
        "steps": args.steps, "n_jobs": n_total, "load_seconds_last_run": load_s,
        "process_max_rss_gb_last_run": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9,
    })
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
