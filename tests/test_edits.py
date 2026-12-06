import numpy as np
from PIL import Image, ImageDraw, ImageFont

from veridoc.edits import (
    _MONO,
    _font,
    find_ink,
    replace_mrz_chars,
    retype_field,
    rng_for,
    shifted_date,
)
from veridoc.midv import Box
from veridoc.mrz import replace_fields, validate_td3_line2

SPECIMEN_L2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def _card(text: str, mono: bool = False) -> Image.Image:
    img = Image.new("RGB", (900, 120), (235, 228, 210))
    font = _font(_MONO, 22) if mono else ImageFont.load_default(size=40)
    ImageDraw.Draw(img).text((20, 40), text, fill=(30, 30, 40), font=font)
    return img


def test_find_ink_gets_dark_text_and_its_colour():
    crop = np.asarray(_card("14.08.1994"))[30:100, 10:320]
    ink = find_ink(crop)
    assert ink.bbox is not None and ink.mask.mean() < 0.3
    assert max(ink.color) < 90


def test_retype_changes_only_inside_the_box():
    img = _card("14.08.1994")
    box = Box(10, 30, 320, 70)
    out, mask = retype_field(img, box, "14.08.1994", "14.08.1991")
    a, b = np.asarray(img, int), np.asarray(out, int)
    m = np.asarray(mask) > 0
    assert np.abs(a - b)[m].sum() > 0
    assert np.abs(a - b)[~m].sum() == 0


def test_mrz_careful_attacker_touches_only_changed_cells():
    img = _card(SPECIMEN_L2, mono=True)
    new = replace_fields(SPECIMEN_L2, birth_date="740819")
    assert validate_td3_line2(new).all_valid
    out, mask, _ = replace_mrz_chars(img, Box(10, 30, 880, 50), SPECIMEN_L2, new)
    changed = sum(x != y for x, y in zip(SPECIMEN_L2, new, strict=True))
    m = np.asarray(mask) > 0
    assert 0 < m.mean() < 0.25 * changed / 44 + 0.05
    assert np.abs(np.asarray(img, int) - np.asarray(out, int))[~m].sum() == 0


def test_shifted_date_keeps_format_and_changes_year():
    for printed in ("14.08.1994", "28.09.1974.", "02 Jan 87", "17 Okt 01"):
        new = shifted_date(printed, rng_for("t/00"))
        assert new != printed
        assert len(new) == len(printed)
        assert [c.isdigit() for c in new] == [c.isdigit() for c in printed]


def test_rng_is_deterministic_per_document():
    assert shifted_date("14.08.1994", rng_for("a/01")) == shifted_date("14.08.1994", rng_for("a/01"))


def test_stroke_width_ignores_spacing_but_sees_weight():
    thin = np.zeros((40, 200), bool)
    thin[5:35, 10:13] = thin[5:35, 100:103] = True
    wide_spaced = np.zeros((40, 400), bool)
    wide_spaced[5:35, 10:13] = wide_spaced[5:35, 300:303] = True
    bold = np.zeros((40, 200), bool)
    bold[5:35, 10:17] = bold[5:35, 100:107] = True
    from veridoc.edits import stroke_width
    assert abs(stroke_width(thin) - stroke_width(wide_spaced)) < 1e-9
    assert stroke_width(bold) > 1.5 * stroke_width(thin)
