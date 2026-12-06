"""The single save pipeline (VERIDOC.md §6.3, non-negotiable 5).

Every image in the corpus (originals, controls, edits, captures) is written through
`canonical_save`. Same colour mode, same JPEG settings, no metadata. A detector must
never be able to win by reading the file container.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
from PIL import Image

JPEG_QUALITY = 90
JPEG_SUBSAMPLING = 2  # 4:2:0


def load_rgb(path: Path | str) -> Image.Image:
    """Load any image as 8-bit RGB. MIDV-2020 contains CMYK JPEGs (aze, alb, esp...)."""
    with Image.open(path) as im:
        im.load()
        return im.convert("RGB")


def encode_canonical(img: Image.Image | np.ndarray) -> bytes:
    if isinstance(img, np.ndarray):
        img = Image.fromarray(img.astype(np.uint8), mode="RGB")
    img = img.convert("RGB")
    buf = io.BytesIO()
    # No exif, no icc_profile, no comment: Pillow writes none unless asked.
    img.save(buf, format="JPEG", quality=JPEG_QUALITY, subsampling=JPEG_SUBSAMPLING,
             optimize=False, progressive=False)
    return buf.getvalue()


def canonical_save(img: Image.Image | np.ndarray, path: Path | str) -> str:
    """Write `img` with the canonical settings and return the sha256 of the bytes."""
    data = encode_canonical(img)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def container_signature(path: Path | str) -> dict:
    """Facts a metadata-only probe could use. All classes must share them."""
    with Image.open(path) as im:
        return {
            "format": im.format,
            "mode": im.mode,
            "has_exif": bool(im.info.get("exif")),
            "has_icc": bool(im.info.get("icc_profile")),
            "n_qtables": len(getattr(im, "quantization", {}) or {}),
        }
