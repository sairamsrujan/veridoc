"""Simulated re-photographing ("laundering", VERIDOC.md §6.4).

A forger can print a document and photograph it, or photograph a screen. That wipes most
pixel-level traces. This simulates a phone capture followed by a scanner app that
re-rectifies the page:
  small perspective error after rectification, phone-resolution resampling, lens blur,
  uneven light, sensor noise, phone JPEG.
The geometry error is small (a few pixels), so field boxes stay valid for field-level tests.
Each image gets its own deterministic random settings (seeded by name).
"""

from __future__ import annotations

import hashlib
import io

import cv2
import numpy as np
from PIL import Image


def _rng(name: str) -> np.random.Generator:
    return np.random.default_rng(int(hashlib.sha256(name.encode()).hexdigest()[:12], 16))


def recapture(img: Image.Image, name: str) -> tuple[Image.Image, dict]:
    rng = _rng(name)
    arr = np.asarray(img.convert("RGB"), np.float32)
    h, w = arr.shape[:2]
    p = {
        "corner_err_px": float(rng.uniform(0.5, 2.5)),
        "scale": float(rng.uniform(0.65, 0.85)),
        "blur_sigma": float(rng.uniform(0.5, 1.1)),
        "light_amp": float(rng.uniform(0.04, 0.12)),
        "noise_sigma": float(rng.uniform(1.5, 4.0)),
        "jpeg_q": int(rng.integers(70, 86)),
    }
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = src + rng.uniform(-p["corner_err_px"], p["corner_err_px"], (4, 2)).astype(np.float32)
    arr = cv2.warpPerspective(arr, cv2.getPerspectiveTransform(src, dst), (w, h),
                              flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    sw, sh = max(1, round(w * p["scale"])), max(1, round(h * p["scale"]))
    arr = cv2.resize(arr, (sw, sh), interpolation=cv2.INTER_AREA)
    arr = cv2.GaussianBlur(arr, (0, 0), p["blur_sigma"])
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    angle = rng.uniform(0, 2 * np.pi)
    ramp = (np.cos(angle) * xx / sw + np.sin(angle) * yy / sh)
    arr = arr * (1 + p["light_amp"] * (ramp - ramp.mean()))[..., None]
    arr = arr + rng.normal(0, p["noise_sigma"], arr.shape)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "JPEG", quality=p["jpeg_q"])
    phone = Image.open(buf).convert("RGB")
    return phone.resize((w, h), Image.BICUBIC), p
