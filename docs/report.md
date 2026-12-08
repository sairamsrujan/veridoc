# Does a document-forgery detector see the edit, or just the editor?

*Technical report, draft. Every number is read from a file in `results/` and checked in CI by
`scripts/check_metrics.py`. Sections marked NOT YET MEASURED are waiting for their runs.*

## 1. Question

AI image editors can change one printed date on an identity document and make it look real.
A detector trained on such forgeries may learn the **forgery** (the changed date) or only the
**editor** (the traces any pass through that model leaves). The second kind of detector
raises false alarms on harmless AI-processed photos and misses forgers who use another tool.

We test this with a **null-edit control**: every AI edit is paired with the same editor,
crop, seed and settings, asked to change nothing. Two measures follow:

- **Editor Reliance Index (ERI)** = AUC(edit vs original) − AUC(edit vs null edit).
  Near zero: the detector responds to the change. Large: it responds to the editor.
- **Null-edit false-alarm rate** at a threshold fixed on validation originals.

## 2. Setup

**Documents.** MIDV-2020 templates: <!--m:results/midv_inventory.json#n_docs-->1000<!--/m-->
synthetic identity documents of 10 types, of which
<!--m:results/midv_inventory.json#n_with_mrz_label-->400<!--/m--> are passports with a
machine-readable zone (MRZ). The study corpus uses
<!--m:results/pilot_feasibility.json#corpus_docs_chosen-->200<!--/m--> of them (8 train,
6 validation, 6 test per type), split by source document with hash buckets; a leakage check
fails the build if a document appears in two splits.

**Edits (one field: the birth date).**

| Kind | What it is |
|---|---|
| E0 naive / careful | Classical: cover the field, retype it in the matched font. *Careful* also rewrites the MRZ with valid ICAO 9303 check digits, using glyphs copied from other documents of the same type. |
| E1 | FLUX.2 [klein] 4B (Apache 2.0), 4-bit, run locally with MLX. |
| E2 | Qwen-Image-2.1-Turbo (research licence), 4-bit, MLX. |

**Controls.** C0 original. C3 classical re-render of the *same* value (control for E0).
C1 null edit of the same editor (control for E1 and E2). AI edits work on a crop around the
field, scaled so the text is about 48 px high, edited at 512×512 and pasted back; the null
edit goes through the identical crop, scale and paste.

**Did the editor really edit?** AI editors sometimes return the field unchanged or write a
different value. Counting those as forgeries would mix null edits into the positives, so a
reader (Qwen3-VL-4B) reads the printed date in every AI edit and only edits that show the
intended new value enter the results (`scripts/check_edits.py`).

**Re-photographing.** Every validation and test image is also passed through a simulated
phone capture (small perspective error, resampling, blur, uneven light, noise, phone JPEG).

**Detectors.**

| ID | Detector | Training |
|---|---|---|
| D0 | Error-level analysis; noise residual (field window vs page) | none |
| D4 | DINOv2-base features + logistic probe; *standard* (negatives: originals) and *null-aware* (negatives: originals + null edits) | train split |
| D5 | Qwen3-VL-4B asked whether the date was altered (log-odds of yes) | none |
| D6 | MRZ consistency: check digits and MRZ birth date = printed date | none |

**Protocol.** Test split only. AUCs are paired by source document; 95% intervals come from a
bootstrap over documents. Thresholds are fixed at a 5% false-positive rate on validation
originals and applied unchanged to test.

<!-- gate:start -->

## 3. Pilot findings (50 documents)

**The open editor often fails silently.** FLUX.2 [klein] wrote the intended new date in
<!--m:results/edit_check_pilot_e1.json#counts.applied-->38<!--/m--> of
<!--m:results/edit_check_pilot_e1.json#n_edits-->50<!--/m--> pilot edits
(<!--m:results/edit_check_pilot_e1.json#applied_rate-->76%<!--/m-->). It returned the field
unchanged in <!--m:results/edit_check_pilot_e1.json#counts.unchanged-->7<!--/m--> and wrote a
different value in <!--m:results/edit_check_pilot_e1.json#counts.other-->5<!--/m--> (a wrong
year, "Jug" for "Aug", an extra digit; each checked by eye). Stock Tesseract reads the new
value in <!--m:results/pilot_e1_quality.json#checks.k2_auto_pass.rate-->66%<!--/m--> of edits,
but it also reads the date correctly in only
<!--m:results/pilot_e1_quality.json#checks.C0_ocr_reads_old.k-->41<!--/m--> of 50 untouched
originals, so OCR alone is not a reliable success check.

**Reading the MRZ.** Stock Tesseract reads the pilot MRZ line exactly on
<!--m:results/pilot_e0_quality.json#checks.C0_mrz_ocr_exact.rate-->10%<!--/m--> of originals;
Qwen3-VL-4B, after a filler repair that only adjusts runs of '<', reads
<!--m:results/smoke_vlm_mrz.json#reading.C0_mrz_exact_after_filler_repair.rate-->100%<!--/m-->.

**Cost on one 16 GB Mac.** FLUX.2 [klein] 4-bit:
<!--m:results/pilot_feasibility.json#E1_flux_klein_mac.seconds_per_image_mean-->99<!--/m--> s
per image on average, peak memory
<!--m:results/pilot_feasibility.json#E1_flux_klein_mac.mlx_peak_memory_gb-->5.07<!--/m--> GB.
The first plan of 600 documents would take about
<!--m:results/pilot_feasibility.json#E1_flux_klein_mac.mac_hours_per_editor.600_docs-->33<!--/m-->
Mac-hours per editor; the corpus was reduced to 200 documents (about
<!--m:results/pilot_feasibility.json#E1_flux_klein_mac.mac_hours_per_editor.200_docs-->11<!--/m-->
hours per editor) without changing the protocol. Qwen3-VL-4B peaks at
<!--m:results/smoke_vlm.json#mlx_peak_memory_gb-->4.2<!--/m--> GB.

## 4. Results

### Classical edits, training-free baseline (D0)

Error-level analysis scores the classical forgeries **lower** than the originals: AUC
<!--m:results/eval_D0_ela.json#edits.E0_naive.auc_vs_original-->0.47<!--/m--> (naive) and
<!--m:results/eval_D0_ela.json#edits.E0_careful.auc_vs_original-->0.40<!--/m--> (careful),
where chance is one half. Covering and retyping smooths the field, so it carries less compression
residual than the untouched page. The noise residual behaves the same way
(<!--m:results/eval_D0_noise.json#edits.E0_naive.auc_vs_original-->0.44<!--/m--> naive).
This is a negative result: a classical training-free check does not catch a careful classical
forgery here. See `figures/eri_clean.png` and `figures/eri_laundered.png`.

### AI edits: does the detector see the edit or the editor?

NOT YET MEASURED. The AI-edited corpora (E1, E2) are being generated.

### Transfer to an unseen editor, and re-photographing

NOT YET MEASURED.

<!-- gate:end -->

## 5. Limitations

- Template images, not real captures; re-photographing is simulated.
- One field (birth date) and 10 document types; 6 test documents per type.
- Two open editors that fit a 16 GB Mac; closed commercial editors are not tested.
- The success check relies on one VLM reader; it was exact on all pilot originals, but a
  misread would drop a real edit (it can never add a failed one).

## 6. Responsible use

Only synthetic template identities are used. Forged images are not published. The MRZ logic
follows the public ICAO 9303 standard.
