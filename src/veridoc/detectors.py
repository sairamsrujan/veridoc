"""Detectors that need no downloaded weights (VERIDOC.md §7).

D0_ela    error-level analysis: re-save at the corpus JPEG quality, measure the residual in the
          field window relative to the whole page (classic, training-free baseline)
D0_noise  local noise residual (image minus 3x3 median) energy in the field window relative
          to the page
D6        MRZ consistency: the MRZ must have valid check digits AND carry the printed birth date.
          Editor-independent by construction; a careful forger defeats it on purpose.

All detectors look at a *field window*: the field box plus a margin. The evaluation question
is field-level ("was this field edited?"), the same for every detector.
"""

from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image

from veridoc.imageio import JPEG_QUALITY, JPEG_SUBSAMPLING
from veridoc.midv import Box
from veridoc.mrz import date_to_yymmdd, parse_td3_line2, repair_filler, validate_td3_line2

WINDOW_PAD = 32


def field_window(box: Box, size: tuple[int, int], pad: int = WINDOW_PAD) -> Box:
    return box.expand(pad, *size)


def _crop(arr: np.ndarray, b: Box) -> np.ndarray:
    return arr[b.y:b.y + b.h, b.x:b.x + b.w]


def ela_map(img: Image.Image, quality: int = JPEG_QUALITY) -> np.ndarray:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality, subsampling=JPEG_SUBSAMPLING)
    re = np.asarray(Image.open(buf).convert("RGB"), np.float32)
    return np.abs(np.asarray(img.convert("RGB"), np.float32) - re).mean(axis=2)


def noise_map(img: Image.Image) -> np.ndarray:
    gray = np.asarray(img.convert("L"))
    return np.abs(gray.astype(np.float32) - cv2.medianBlur(gray, 3).astype(np.float32))


def window_ratio(m: np.ndarray, win: Box, eps: float = 1e-3) -> float:
    """Mean of the map inside the window divided by its mean over the page."""
    return float(_crop(m, win).mean() / (m.mean() + eps))


def score_d0(img: Image.Image, box: Box) -> dict[str, float]:
    win = field_window(box, img.size)
    return {"D0_ela": window_ratio(ela_map(img), win),
            "D0_noise": window_ratio(noise_map(img), win)}


def d6_score(mrz_read: str, printed_read: str) -> tuple[float, str]:
    """1 = inconsistent (flag), 0 = consistent, 0.5 = could not check (reader failed)."""
    line = repair_filler(mrz_read.strip().replace(" ", ""))
    check = validate_td3_line2(line)
    if check.all_valid is None:
        return 0.5, "mrz_unreadable"
    if check.all_valid is False:
        return 1.0, "check_digit_failed"
    try:
        printed = date_to_yymmdd(printed_read)
    except ValueError:
        return 0.5, "printed_unreadable"
    if parse_td3_line2(line).birth_date != printed:
        return 1.0, "mrz_printed_mismatch"
    return 0.0, "consistent"
