"""Tesseract helpers used as an automatic legibility check (not as a detector)."""

from __future__ import annotations

import re

import pytesseract
from PIL import Image

from veridoc.midv import Box

MRZ_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"


def norm(s: str) -> str:
    """Compare text on letters and digits only (separators and case are OCR noise)."""
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def ocr_box(img: Image.Image, box: Box, mrz: bool = False) -> str:
    b = box.expand(4, *img.size)
    crop = img.crop((b.x, b.y, b.x + b.w, b.y + b.h)).convert("L")
    crop = crop.resize((crop.width * 3, crop.height * 3), Image.LANCZOS)
    cfg = "--psm 7" + (f" -c tessedit_char_whitelist={MRZ_CHARS}" if mrz else "")
    return pytesseract.image_to_string(crop, config=cfg).strip().replace(" ", "")


def engine() -> str:
    return f"tesseract {pytesseract.get_tesseract_version()}"
