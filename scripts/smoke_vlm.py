#!/usr/bin/env python3
"""Phase 1c smoke test: Qwen3-VL-4B (MLX 4-bit) on the Mac.

Measures load time, peak memory and seconds per call, and tests the VLM as the *reader*
for the D6 MRZ check (stock Tesseract read MIDV MRZ lines poorly in Phase 1a).
  A. read MRZ line 2 from crops of C0 and E0_careful (20 + 20)
  B. read the printed birth date from crops of C0 and E0_naive (50 + 50)
  C. timing of one full-page judge prompt on 6 documents (no accuracy claim: n is tiny)
Writes results/smoke_vlm.json.
"""

from __future__ import annotations

import argparse
import json
import re
import resource
import time
from collections import defaultdict

import mlx.core as mx
from mlx_vlm import generate, load
from mlx_vlm.prompt_utils import apply_chat_template
from PIL import Image

from veridoc.artifacts import ROOT, write_result
from veridoc.midv import load_templates
from veridoc.mrz import parse_td3_line2, repair_filler, validate_td3_line2

MODEL = "mlx-community/Qwen3-VL-4B-Instruct-4bit"
SCRATCH = ROOT / "data" / "pilot" / "_crops"
MRZ_PROMPT = ("Read the machine-readable zone line in this image exactly. It has 44 characters "
              "from A-Z, 0-9 and '<'. Reply with the 44 characters only.")
DATE_PROMPT = "Read the date in this image exactly as printed. Reply with the date only."
JUDGE_PROMPT = ("This is an identity document. Has the birth date been digitally altered? "
                "Reply with one word: yes or no.")


def norm(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def mrz_from(text: str) -> str:
    tokens = re.findall(r"[A-Z0-9<]+", text.upper().replace(" ", ""))
    return max(tokens, key=len) if tokens else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-mrz", action="store_true",
                    help="rerun task A only; writes results/smoke_vlm_mrz.json")
    only_mrz = ap.parse_args().only_mrz
    docs = {d.doc_id: d for d in load_templates(ROOT / "data" / "raw" / "midv2020")}
    recs = [json.loads(line) for line in (ROOT / "manifests" / "pilot_e0.jsonl").open()]
    by = defaultdict(dict)
    for r in recs:
        by[r["group"]][r["kind"]] = r
    SCRATCH.mkdir(parents=True, exist_ok=True)

    t = time.perf_counter()
    model, processor = load(MODEL)
    load_s = time.perf_counter() - t
    peak_after_load = mx.get_peak_memory()

    def ask(prompt: str, image_path, max_tokens: int = 64) -> tuple[str, float]:
        p = apply_chat_template(processor, model.config, prompt, num_images=1)
        t0 = time.perf_counter()
        out = generate(model, processor, p, image=[str(image_path)], max_tokens=max_tokens,
                       temperature=0.0, verbose=False)
        return out.text.strip(), time.perf_counter() - t0

    def crop(rec, field: str):
        doc = docs[rec["group"]]
        img = Image.open(ROOT / rec["path"])
        b = doc.fields[field].box.expand(8, *img.size)
        path = SCRATCH / f"{rec['kind']}_{doc.doc_type}_{doc.index:02d}_{field}.png"
        img.crop((b.x, b.y, b.x + b.w, b.y + b.h)).save(path)
        return path

    stats = defaultdict(list)
    secs = defaultdict(list)
    examples = []
    for g, kinds in by.items():
        doc = docs[g]
        if "E0_careful" in kinds:
            for kind, truth in (("C0", doc.mrz_lines[1]), ("E0_careful", kinds["E0_careful"]["mrz_new"])):
                text, s = ask(MRZ_PROMPT, crop(kinds[kind], "mrz_line1"))
                secs["mrz_crop"].append(s)
                read = mrz_from(text)
                fixed = repair_filler(read)
                v = validate_td3_line2(fixed)
                stats[f"{kind}_mrz_exact"].append(read == truth)
                stats[f"{kind}_mrz_exact_after_filler_repair"].append(fixed == truth)
                stats[f"{kind}_mrz_check_digits_valid_after_repair"].append(v.all_valid is True)
                # What D6 needs: a valid line whose birth date is the one really printed.
                stats[f"{kind}_mrz_usable_birth_date"].append(
                    v.all_valid is True
                    and parse_td3_line2(fixed).birth_date == parse_td3_line2(truth).birth_date)
                examples.append({"doc_id": g, "kind": kind, "truth": truth, "read": read,
                                 "repaired": fixed})
        if only_mrz:
            continue
        for kind in ("C0", "E0_naive"):
            text, s = ask(DATE_PROMPT, crop(kinds[kind], "birth_date"), max_tokens=24)
            secs["date_crop"].append(s)
            stats[f"{kind}_date_exact"].append(norm(text) == norm(kinds[kind]["new"]))

    judge = []
    for g in ([] if only_mrz else list(by)[:3]):
        for kind in ("C0", "E0_naive"):
            text, s = ask(JUDGE_PROMPT, ROOT / by[g][kind]["path"], max_tokens=8)
            secs["judge_full_page"].append(s)
            judge.append({"doc_id": g, "kind": kind, "answer": text[:20]})

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
    write_result("smoke_vlm_mrz" if only_mrz else "smoke_vlm", {
        "model": MODEL,
        "load_seconds": load_s,
        "mlx_peak_memory_gb_after_load": peak_after_load / 1e9,
        "mlx_peak_memory_gb": mx.get_peak_memory() / 1e9,
        "process_max_rss_gb": rss / 1e9,
        "seconds_per_call_mean": {k: sum(v) / len(v) for k, v in secs.items()},
        "n_calls": {k: len(v) for k, v in secs.items()},
        "reading": {k: {"rate": sum(v) / len(v), "k": int(sum(v)), "n": len(v)}
                    for k, v in stats.items()},
        "mrz_reads": examples,
        "judge_answers_smoke_only": judge,
        "note": "Reading rates are against the intended value. Judge answers are a timing "
                "smoke test (n=6), not an accuracy result.",
    })
    print(json.dumps({k: {"rate": sum(v) / len(v), "n": len(v)} for k, v in stats.items()},
                     indent=1))


if __name__ == "__main__":
    main()
