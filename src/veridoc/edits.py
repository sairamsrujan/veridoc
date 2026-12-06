"""E0 classical edits and the C3 classical re-render control (VERIDOC.md §6).

A classical forger covers the old text and types a new value in a similar font:
  1. find the ink inside the field box (Otsu threshold, polarity from the box border),
  2. inpaint the ink away (OpenCV Telea),
  3. render the new text at the old ink's height, width and colour.
C3 runs the same steps with the *same* value, so any detector signal on C3 comes from the
re-rendering process, not from a changed value.

MRZ lines are monospace, so the careful attacker replaces only the characters that change.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from veridoc.midv import Box

_SANS = ("/System/Library/Fonts/Supplemental/Arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
_SANS_BOLD = ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
_MONO = ("/System/Library/Fonts/Supplemental/Courier New.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")


def _font(candidates: tuple[str, ...], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


@dataclass(frozen=True)
class Ink:
    mask: np.ndarray          # bool, crop-sized: pixels that belong to the text
    color: tuple[int, int, int]
    bbox: tuple[int, int, int, int] | None   # x0, y0, x1, y1 (exclusive) inside the crop


def find_ink(crop: np.ndarray) -> Ink:
    """Text pixels inside an RGB crop. Text is the Otsu class away from the border colour."""
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    thr, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    border = np.concatenate([gray[0], gray[-1], gray[:, 0], gray[:, -1]])
    mask = gray < thr if np.median(border) >= thr else gray > thr
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return Ink(mask, (0, 0, 0), None)
    core = cv2.erode(mask.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool)
    pix = crop[core] if core.sum() >= 10 else crop[mask]
    color = tuple(int(c) for c in np.median(pix, axis=0))
    return Ink(mask, color, (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def _erase(crop: np.ndarray, mask: np.ndarray, dilate: int = 2) -> np.ndarray:
    m = cv2.dilate(mask.astype(np.uint8) * 255, np.ones((2 * dilate + 1,) * 2, np.uint8))
    return cv2.inpaint(crop, m, 3, cv2.INPAINT_TELEA)


def _text_layer(text: str, height: int, width: int, fonts: tuple[str, ...]) -> np.ndarray:
    """Anti-aliased text as a float alpha layer of exactly (height, width)."""
    big = 96
    font = _font(fonts, big)
    x0, y0, x1, y1 = font.getbbox(text)
    layer = Image.new("L", (x1 - x0 + 4, y1 - y0 + 4), 0)
    ImageDraw.Draw(layer).text((2 - x0, 2 - y0), text, fill=255, font=font)
    arr = np.asarray(layer)
    ys, xs = np.nonzero(arr > 8)
    arr = arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    out = Image.fromarray(arr).resize((max(1, width), max(1, height)), Image.LANCZOS)
    return np.asarray(out, dtype=np.float32) / 255.0


def _composite(crop: np.ndarray, alpha: np.ndarray, x: int, y: int, color) -> np.ndarray:
    out = crop.astype(np.float32).copy()
    h = min(alpha.shape[0], out.shape[0] - y)
    w = min(alpha.shape[1], out.shape[1] - x)
    if h <= 0 or w <= 0:
        return crop
    a = alpha[:h, :w, None]
    region = out[y:y + h, x:x + w]
    out[y:y + h, x:x + w] = region * (1 - a) + np.asarray(color, np.float32) * a
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def retype_field(img: Image.Image, box: Box, old: str, new: str) -> tuple[Image.Image, Image.Image]:
    """Cover-and-retype a printed field. Returns (edited image, ground-truth box mask)."""
    arr = np.asarray(img.convert("RGB")).copy()
    box = box.expand(2, *img.size)
    crop = arr[box.y:box.y + box.h, box.x:box.x + box.w]
    ink = find_ink(crop)
    if ink.bbox is None:
        raise ValueError("no ink found in field box")
    x0, y0, x1, y1 = ink.bbox
    clean = _erase(crop, ink.mask)
    width = round((x1 - x0) * len(new) / max(1, len(old)))
    width = min(width, crop.shape[1] - x0)
    # Pick the weight whose stroke width is closest to the original's (bold vs regular).
    target = stroke_width(ink.mask[y0:y1, x0:x1])
    alpha = min((_text_layer(new, y1 - y0, width, fonts) for fonts in (_SANS, _SANS_BOLD)),
                key=lambda a: abs(stroke_width(a > 0.5) - target))
    arr[box.y:box.y + box.h, box.x:box.x + box.w] = _composite(clean, alpha, x0, y0, ink.color)
    return Image.fromarray(arr), _box_mask(img.size, box)


def _mrz_cells(img: Image.Image, box: Box, n: int):
    arr = np.asarray(img.convert("RGB"))
    box = box.expand(2, *img.size)
    crop = arr[box.y:box.y + box.h, box.x:box.x + box.w].copy()
    ink = find_ink(crop)
    if ink.bbox is None:
        raise ValueError("no ink found in MRZ box")
    x0, _, x1, _ = ink.bbox
    pitch = (x1 - x0) / n
    cells = [(round(x0 + i * pitch), round(x0 + (i + 1) * pitch)) for i in range(n)]
    return arr, box, crop, ink, cells, pitch


def mrz_glyphs(img: Image.Image, box: Box, line: str,
               skip: set[int] = frozenset()) -> dict[str, np.ndarray]:
    """One ink-coverage glyph per character of an MRZ line, cut to the ink rows."""
    _, _, crop, ink, cells, _ = _mrz_cells(img, box, len(line))
    _, y0, _, y1 = ink.bbox
    out: dict[str, np.ndarray] = {}
    for i, c in enumerate(line):
        if c not in out and i not in skip:
            sx0, sx1 = cells[i]
            alpha = _soft_alpha(crop[:, sx0:sx1], ink.mask[:, sx0:sx1], ink.color)[y0:y1]
            out[c] = _isolate(alpha)
    return out


def _isolate(alpha: np.ndarray) -> np.ndarray:
    """Keep only the run of inked columns nearest the cell centre (drops neighbour slivers)."""
    cols = alpha.max(axis=0) > 0
    if not cols.any():
        return alpha
    runs, start = [], None
    for x, on in enumerate([*cols, False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            runs.append((start, x))
            start = None
    c = alpha.shape[1] / 2
    keep = min(runs, key=lambda r: 0 if r[0] <= c < r[1] else min(abs(r[0] - c), abs(r[1] - c)))
    out = np.zeros_like(alpha)
    out[:, keep[0]:keep[1]] = alpha[:, keep[0]:keep[1]]
    return out


def replace_mrz_chars(img: Image.Image, box: Box, old_line: str, new_line: str,
                      bank: dict[str, np.ndarray] | None = None,
                      ) -> tuple[Image.Image, Image.Image, int]:
    """Careful attacker: replace only changed MRZ characters, one monospace cell at a time.

    Glyphs come from unchanged cells of the same line first, then from `bank` (glyphs cut
    from other documents of the same type), and only then from a fallback font.
    Returns (image, edit mask, number of font-fallback glyphs).
    """
    if len(old_line) != len(new_line):
        raise ValueError("MRZ lines must have equal length")
    orig_box = box
    arr, box, crop, ink, cells, pitch = _mrz_cells(img, box, len(old_line))
    arr = arr.copy()
    _, y0, _, y1 = ink.bbox
    changed = {i for i, (a, b) in enumerate(zip(old_line, new_line, strict=True)) if a != b}
    own = mrz_glyphs(img, orig_box, old_line, skip=changed) if changed else {}
    mask = np.zeros(arr.shape[:2], np.uint8)
    fallback = 0
    # Erase whole glyphs (connected components centred in the cell), not a hard cell cut,
    # so no sliver of the old character survives at the cell edge.
    n_comp, labels, stats, cents = cv2.connectedComponentsWithStats(
        ink.mask.astype(np.uint8), connectivity=8)
    for i in sorted(changed):
        b = new_line[i]
        cx0, cx1 = cells[i]
        comps = [k for k in range(1, n_comp) if cx0 <= cents[k][0] < cx1]
        ex0 = min([cx0, *(int(stats[k][0]) for k in comps)])
        ex1 = max([cx1, *(int(stats[k][0] + stats[k][2]) for k in comps)])
        erase = np.isin(labels, comps) if comps else ink.mask & False
        crop = _erase(crop, erase, dilate=1)
        cell = crop[:, cx0:cx1]
        glyph = own.get(b)
        if glyph is None and bank:
            glyph = bank.get(b)
        if glyph is not None:
            alpha = cv2.resize(glyph, (cx1 - cx0, y1 - y0), interpolation=cv2.INTER_LINEAR)
            crop[:, cx0:cx1] = _composite(cell, alpha, 0, y0, ink.color)
        else:
            fallback += 1
            cw = max(1, round(pitch * 0.72))
            alpha = _text_layer(b, y1 - y0, cw, _MONO) if b != "<" else _chevron(y1 - y0, cw)
            crop[:, cx0:cx1] = _composite(cell, alpha, (cx1 - cx0 - cw) // 2, y0, ink.color)
        mask[box.y:box.y + box.h, max(0, box.x + ex0 - 1):box.x + ex1 + 1] = 255
    arr[box.y:box.y + box.h, box.x:box.x + box.w] = crop
    return Image.fromarray(arr), Image.fromarray(mask), fallback


def stroke_width(mask: np.ndarray) -> float:
    """Mean stroke width of a binary text mask: 2 * area / boundary length.
    Unlike ink density, this does not depend on letter spacing."""
    m = mask.astype(np.uint8)
    area = int(m.sum())
    if area == 0:
        return 0.0
    edge = m - cv2.erode(m, np.ones((3, 3), np.uint8))
    return 2.0 * area / max(1, int(edge.sum()))


def _soft_alpha(cell: np.ndarray, mask: np.ndarray, ink_color) -> np.ndarray:
    """Ink coverage of a donor cell in [0, 1], measured against its own background."""
    gray = cv2.cvtColor(cell, cv2.COLOR_RGB2GRAY).astype(np.float32)
    bg_pix = gray[~mask]
    bg = float(np.median(bg_pix)) if bg_pix.size else 255.0
    ink_gray = float(np.dot(ink_color, (0.299, 0.587, 0.114)))
    alpha = (bg - gray) / max(1.0, bg - ink_gray)
    alpha[alpha < 0.15] = 0.0
    return np.clip(alpha, 0.0, 1.0)


def _fit_width(alpha: np.ndarray, width: int) -> np.ndarray:
    if alpha.shape[1] == width:
        return alpha
    if alpha.shape[1] > width:
        return alpha[:, :width]
    return np.pad(alpha, ((0, 0), (0, width - alpha.shape[1])))


def _chevron(h: int, w: int) -> np.ndarray:
    layer = Image.new("L", (w * 4, h * 4), 0)
    d = ImageDraw.Draw(layer)
    d.line([(w * 4 - 2, h * 0.6), (2, h * 2), (w * 4 - 2, h * 3.4)], fill=255, width=max(2, h // 3))
    return np.asarray(layer.resize((w, h), Image.LANCZOS), np.float32) / 255.0


def _box_mask(size: tuple[int, int], box: Box) -> Image.Image:
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rectangle([box.x, box.y, box.x + box.w - 1, box.y + box.h - 1], fill=255)
    return m


def shifted_date(printed: str, rng: random.Random) -> str:
    """Same format, different year: the year is the last number in the string."""
    tokens = list(re.finditer(r"\d+", printed))
    if not tokens:
        raise ValueError(f"no digits in {printed!r}")
    year = tokens[-1]
    k = rng.choice([d for d in range(-9, 10) if d != 0])
    y = int(year.group())
    if len(year.group()) == 4:
        new = y + k if 1940 <= y + k <= 2008 else y - k
        new_s = f"{new:04d}"
    else:
        new_s = f"{(y + k) % 100:02d}"
    return printed[:year.start()] + new_s + printed[year.end():]


def rng_for(doc_id: str, salt: str = "e0") -> random.Random:
    return random.Random(f"veridoc-v3:{salt}:{doc_id}")
