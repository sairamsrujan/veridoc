# VeriDoc: does a forgery detector see the edit, or just the AI editor?

**Status: research in progress.** Every number below is read from a file in `results/` and
checked in CI by `scripts/check_metrics.py`. Anything without an artifact says
`NOT YET MEASURED`.

## The question

AI image editors can now change one date on an ID card so that the text looks real.
Detectors trained on such edits score well. But an AI editor also leaves its own fingerprint
on every pixel it touches, **even when it is asked to change nothing**. So a high score can
mean "this detector sees the forged date" or only "this detector sees that an AI model
touched the image". The two are very different in practice: the second kind of detector will
flag harmless AI-processed photos and miss a forger who uses a different editor.

VeriDoc measures this with a **null-edit control**. Every AI edit is paired with the same
editor, crop and settings asked to change nothing:

- **Editor Reliance Index (ERI)** = AUC(edit vs original) − AUC(edit vs null edit).
  Near 0: the detector sees the change. Large: it mostly sees the editor.
- **Null-edit false-alarm rate**: how often a harmless null edit is flagged, at a threshold
  fixed on validation originals.

## What is in the corpus

- MIDV-2020 identity document templates (10 countries, synthetic identities, CC BY-SA 2.5).
- One field changed per document: the birth date.
- Two attackers:
  - **Naive:** changes the printed date only.
  - **Careful:** also rewrites the passport machine-readable zone (MRZ) with valid ICAO 9303
    check digits, copying glyphs from the document itself.
- Editors: classical cover-and-retype (E0), FLUX.2 [klein] 4B (E1), Qwen-Image-2.1-Turbo (E2).
- Controls:
  - C0: original.
  - C3: classical re-render of the same value.
  - C1: AI null edit.
- Simulated re-photographing of every validation and test image (print or screen, then phone).
- Splits are by source document (sha256 hash buckets). Leakage checks fail the build.

## Detectors

| ID | Detector | Needs training? |
|---|---|---|
| D0 | Error-level analysis, noise residual | no |
| D1 | TruFor (CVPR 2023) | no (official weights) |
| D3 | B-Free (CVPR 2025) | no (official weights) |
| D4 | DINOv2-base + logistic probe: standard and **null-aware** training | yes, train split |
| D5 | Qwen3-VL-4B asked "was this date altered?" | no |
| D6 | MRZ consistency: check digits + MRZ date = printed date (VLM reads both) | no |

## Measured so far

<!-- gate:start -->
| What | Value | Artifact |
|---|---|---|
| Template documents indexed | <!--m:results/midv_inventory.json#n_docs-->1000<!--/m--> | `midv_inventory.json` |
| Passports with an MRZ in their labels | <!--m:results/midv_inventory.json#n_with_mrz_label-->400<!--/m--> | `midv_inventory.json` |
| Stock Tesseract reads MRZ line exactly (pilot originals) | <!--m:results/pilot_e0_quality.json#checks.C0_mrz_ocr_exact.rate-->10%<!--/m--> | `pilot_e0_quality.json` |
| Qwen3-VL reads MRZ line exactly, after filler repair (pilot originals) | <!--m:results/smoke_vlm_mrz.json#reading.C0_mrz_exact_after_filler_repair.rate-->100%<!--/m--> | `smoke_vlm_mrz.json` |
| Qwen3-VL reads the printed birth date exactly (pilot originals) | <!--m:results/smoke_vlm.json#reading.C0_date_exact.rate-->100%<!--/m--> | `smoke_vlm.json` |
| Qwen3-VL peak memory on the Mac (GB) | <!--m:results/smoke_vlm.json#mlx_peak_memory_gb-->4.2<!--/m--> | `smoke_vlm.json` |
<!-- gate:end -->

Main results (ERI, null-edit false alarms, editor transfer, re-photographing):
`NOT YET MEASURED`. The AI-edited corpus is being generated.

## Reproduce

Everything runs on one Apple-silicon Mac with 16 GB (MLX for the VLM and the editors,
MPS for DINOv2). No paid services.

```bash
make test                       # unit tests, no data needed
python -I scripts/build_index.py
python -I scripts/corpus.py select && python -I scripts/corpus.py classical
python -I scripts/corpus.py ai-prepare --editor E1   # then scripts/flux_run.py --dir ...
python -I scripts/corpus.py ai-finish --editor E1
python -I scripts/corpus.py launder
python -I scripts/score.py d0 && python -I scripts/score.py d4 && python -I scripts/score.py vlm
python -I scripts/score.py evaluate && make gate
```

Data and model weights are not in git (licences and size). See `VERIDOC.md` §13 for each
licence. FLUX.2 [klein] 4B is Apache 2.0. Qwen-Image-2.1 and TruFor/B-Free weights are for
non-commercial research use only.

## Responsible use

The corpus uses synthetic template identities only. Forged images are not published.
The code that makes edits exists to measure detectors, and the careful-attacker MRZ logic
follows the public ICAO 9303 standard.
