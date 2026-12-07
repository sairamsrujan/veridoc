"""Corpus building blocks shared by scripts/corpus.py (VERIDOC.md §6).

Kinds of image per source document (field: birth_date):
  C0            original, re-saved through the canonical pipeline
  C3            classical re-render of the same value          (process control)
  E0_naive      classical retype of a new year, MRZ left stale
  E0_careful    E0_naive + MRZ rewritten with valid check digits (MRZ passports only)
  E{k}_edit     AI editor k changes the year inside a crop, crop pasted back
  E{k}_careful  E{k}_edit + classical MRZ rewrite (MRZ passports only)
  C1_E{k}       AI editor k asked to change nothing, same crop / resize / paste (null edit)
Editors: E1 = FLUX.2 [klein] 4B, E2 = Qwen-Image-2.1-Turbo.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable

import numpy as np
from PIL import Image

from veridoc.edits import (
    mrz_glyphs,
    replace_mrz_chars,
    retype_field,
    rng_for,
    shifted_date,
)
from veridoc.imageio import load_rgb
from veridoc.midv import DOC_TYPES, Box, Document
from veridoc.mrz import date_to_yymmdd, replace_fields
from veridoc.splits import bucket

FIELD = "birth_date"
EDITORS = {"E1": "flux2-klein-4b", "E2": "qwen-image-2.1-turbo"}
MRZ_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"
EDIT_PROMPT = ('Change the date "{old}" to "{new}". Keep the same font, size, colour and '
               "position. Keep the background and everything else exactly the same.")
NULL_PROMPT = "Keep this image exactly the same. Do not change anything."


def select_corpus(split_of: dict[str, str], pilot: Iterable[str],
                  per_split: dict[str, int], seed: str = "veridoc-v3-corpus") -> dict[str, str]:
    """Pick documents per type and split. Pilot documents are kept (they are all train)."""
    pilot = set(pilot)
    chosen: dict[str, str] = {}
    for t in DOC_TYPES:
        ids = sorted((d for d in split_of if d.startswith(t + "/")),
                     key=lambda d: (d not in pilot, bucket(d, seed=seed)))
        for split, n in per_split.items():
            picked = [d for d in ids if split_of[d] == split][:n]
            if len(picked) < n:
                raise ValueError(f"{t}: only {len(picked)} {split} documents, need {n}")
            chosen.update({d: split for d in picked})
    return chosen


def new_value(doc: Document) -> tuple[str, str]:
    old = doc.fields[FIELD].value
    return old, shifted_date(old, rng_for(doc.doc_id))


def plan_crop(box: Box, size: tuple[int, int], text_px: int = 48,
              side: int = 512) -> tuple[Box, int, int]:
    """Crop rectangle (page pixels) and editor input size (multiple of 16) for one field.
    The crop is upscaled so the text is about `text_px` tall, as a careful forger would."""
    scale = min(3.0, max(1.0, text_px / box.h))
    ew = min(1024, max(side, math.ceil((box.w * scale + 96) / 16) * 16))
    eh = side
    scale = min(scale, (ew - 32) / box.w)
    cw, ch = min(round(ew / scale), size[0]), min(round(eh / scale), size[1])
    cx, cy = box.x + box.w // 2, box.y + box.h // 2
    x0 = min(max(0, cx - cw // 2), size[0] - cw)
    y0 = min(max(0, cy - ch // 2), size[1] - ch)
    return Box(x0, y0, cw, ch), ew, eh


def paste_back(page: Image.Image, edited: Image.Image, rect: Box) -> Image.Image:
    out = page.copy()
    out.paste(edited.convert("RGB").resize((rect.w, rect.h), Image.LANCZOS), (rect.x, rect.y))
    return out


def glyph_banks(docs: dict[str, Document], split_of: dict[str, str],
                exclude: set[str]) -> dict[str, dict]:
    """Per MRZ type: glyphs cut from train-split documents outside the corpus.
    A careful forger can study other genuine specimens of the same document type."""
    banks: dict[str, dict] = defaultdict(dict)
    for doc_id, doc in sorted(docs.items()):
        if doc.mrz_lines is None or doc_id in exclude or split_of.get(doc_id) != "train":
            continue
        bank = banks[doc.doc_type]
        if len(bank) >= len(MRZ_CHARS):
            continue
        for c, g in mrz_glyphs(load_rgb(doc.image_path), doc.fields["mrz_line1"].box,
                               doc.mrz_lines[1]).items():
            bank.setdefault(c, g)
    return banks


def careful_mrz(img: Image.Image, doc: Document, new_printed: str,
                bank: dict | None) -> tuple[Image.Image, Image.Image, dict]:
    """Rewrite the MRZ birth date and check digits to match the new printed date."""
    l1 = doc.mrz_lines[1]
    new_l1 = replace_fields(l1, birth_date=date_to_yymmdd(new_printed))
    out, mask, n_fallback = replace_mrz_chars(img, doc.fields["mrz_line1"].box, l1, new_l1,
                                              bank=bank)
    return out, mask, {"mrz_old": l1, "mrz_new": new_l1, "font_fallback_glyphs": n_fallback}


def classical_variants(doc: Document, img: Image.Image, bank: dict | None):
    """Yield (kind, image, mask or None, extra) for C0, C3, E0_naive and E0_careful."""
    old, new = new_value(doc)
    box = doc.fields[FIELD].box
    yield "C0", img, None, {"old": old, "new": old, "attacker": "none"}
    c3, m3 = retype_field(img, box, old, old)
    yield "C3", c3, m3, {"old": old, "new": old, "attacker": "none"}
    en, mn = retype_field(img, box, old, new)
    yield "E0_naive", en, mn, {"old": old, "new": new, "attacker": "naive"}
    if doc.mrz_lines:
        ec, mc, extra = careful_mrz(en, doc, new, bank)
        mask = Image.fromarray(np.maximum(np.asarray(mn), np.asarray(mc)))
        yield "E0_careful", ec, mask, {"old": old, "new": new, "attacker": "careful", **extra}
