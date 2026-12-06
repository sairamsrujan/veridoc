#!/usr/bin/env python3
"""Collect the Phase 1 measurements into results/pilot_feasibility.json (K2 and K3 inputs).

Every number here is copied from another results/*.json artifact or computed from one with
a formula written next to it. Missing artifacts stay "NOT YET MEASURED".
"""

from __future__ import annotations

import json

from veridoc.artifacts import RESULTS, write_result

TARGET_DOCS = 600            # VERIDOC.md §6.6 target
AI_IMAGES_PER_DOC = 3        # per editor: naive edit, careful edit, null edit (§6.2-6.3)
MAC_RAM_GB = 16
NYM = "NOT YET MEASURED"


def load(name: str) -> dict | None:
    p = RESULTS / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def main() -> None:
    inv, e0, e1 = load("midv_inventory"), load("pilot_e0_quality"), load("pilot_e1_quality")
    vlm, dino = load("smoke_vlm"), load("smoke_dino")
    out: dict = {"sources": [n for n, d in (("midv_inventory", inv), ("pilot_e0_quality", e0),
                                            ("pilot_e1_quality", e1), ("smoke_vlm", vlm),
                                            ("smoke_dino", dino)) if d]}
    out["data"] = {"n_docs": inv["n_docs"], "n_mrz_passports": inv["n_with_mrz_label"],
                   "n_mrz_printed_conflicts": len(inv["mrz_printed_conflicts"])} if inv else NYM
    out["E0_classical"] = {
        "ocr_reads_new": e0["checks"]["E0_naive_ocr_reads_new"],
        "ocr_baseline_on_originals": e0["checks"]["C0_ocr_reads_value"],
        "seconds_per_edit": e0["seconds_per_edit_mean"],
    } if e0 else NYM
    if e1:
        s = e1["run"]["seconds_per_image_mean_excl_first"]
        n_img = TARGET_DOCS * AI_IMAGES_PER_DOC
        k2 = e1["checks"]["k2_auto_pass"]
        out["E1_flux_klein_mac"] = {
            "k2_auto_pass": k2,
            "k2_auto_verdict": "pass" if k2["rate"] >= 0.5 else "fail",
            "seconds_per_image": s,
            "mlx_peak_memory_gb": e1["run"]["mlx_peak_memory_gb"],
            "fits_16gb_mac": e1["run"]["mlx_peak_memory_gb"] < MAC_RAM_GB * 0.8,
            "target_images": n_img,
            "target_mac_hours": n_img * s / 3600,
            "formula": f"{TARGET_DOCS} docs x {AI_IMAGES_PER_DOC} AI images x seconds/image",
        }
    else:
        out["E1_flux_klein_mac"] = NYM
    out["D5_vlm_qwen3vl4b"] = {
        "mlx_peak_memory_gb": vlm["mlx_peak_memory_gb"],
        "seconds_per_call": vlm["seconds_per_call_mean"],
        "reading": vlm["reading"],
    } if vlm else NYM
    out["D4_dinov2"] = {m: {"seconds_per_image_page": v["page"]["seconds_per_image"],
                            "seconds_per_image_crop": v["crop"]["seconds_per_image"]}
                        for m, v in dino["models"].items()} if dino else NYM
    write_result("pilot_feasibility", out)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
