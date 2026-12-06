import numpy as np
from PIL import Image

from veridoc import imageio
from veridoc.metrics import (
    auc,
    editor_reliance_index,
    paired_bootstrap,
    rates_at_threshold,
    threshold_at_fpr,
)


def test_cmyk_input_becomes_rgb_and_canonical(tmp_path):
    src = tmp_path / "cmyk.jpg"
    Image.new("CMYK", (64, 48), (10, 20, 30, 0)).save(src, quality=75)
    img = imageio.load_rgb(src)
    assert img.mode == "RGB"
    out = tmp_path / "out.jpg"
    h1 = imageio.canonical_save(img, out)
    h2 = imageio.canonical_save(img, tmp_path / "out2.jpg")
    assert h1 == h2, "the save pipeline must be deterministic"
    sig = imageio.container_signature(out)
    assert sig == {"format": "JPEG", "mode": "RGB", "has_exif": False, "has_icc": False,
                   "n_qtables": 2}


def test_png_and_jpeg_sources_end_with_identical_container(tmp_path):
    arr = np.random.default_rng(0).integers(0, 255, (40, 40, 3), dtype=np.uint8)
    Image.fromarray(arr).save(tmp_path / "a.png")
    Image.fromarray(arr).save(tmp_path / "b.jpg", quality=50)
    sigs = []
    for name in ("a.png", "b.jpg"):
        p = tmp_path / f"canon_{name}.jpg"
        imageio.canonical_save(imageio.load_rgb(tmp_path / name), p)
        sigs.append(imageio.container_signature(p))
    assert sigs[0] == sigs[1]


def test_sanity_probe_random_scores_are_chance():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 4000)
    assert abs(auc(y, rng.random(4000)) - 0.5) < 0.04


def test_threshold_from_validation_controls_fpr():
    rng = np.random.default_rng(2)
    neg_val = rng.normal(0, 1, 10000)
    thr = threshold_at_fpr(neg_val, 0.01)
    assert abs((neg_val > thr).mean() - 0.01) < 0.002
    neg_test, pos_test = rng.normal(0, 1, 5000), rng.normal(3, 1, 5000)
    r = rates_at_threshold(np.r_[np.ones(5000), np.zeros(5000)], np.r_[pos_test, neg_test], thr)
    assert r["fpr"] < 0.02 and r["recall"] > 0.7


def test_eri_zero_when_null_edits_look_like_originals():
    rng = np.random.default_rng(3)
    e, o, n = rng.normal(2, 1, 500), rng.normal(0, 1, 500), rng.normal(0, 1, 500)
    assert abs(editor_reliance_index(e, o, n)["eri"]) < 0.05


def test_eri_large_when_detector_sees_the_editor():
    rng = np.random.default_rng(4)
    e, o, n = rng.normal(2, 1, 500), rng.normal(0, 1, 500), rng.normal(2, 1, 500)
    res = editor_reliance_index(e, o, n)
    assert res["auc_vs_original"] > 0.85 and abs(res["auc_vs_null_edit"] - 0.5) < 0.06
    assert res["eri"] > 0.3


def test_bootstrap_ci_contains_point_and_resamples_groups():
    rng = np.random.default_rng(5)
    groups = np.repeat(np.arange(100), 2)
    y = np.tile([1, 0], 100)
    s = y * 1.0 + rng.normal(0, 1, 200)
    res = paired_bootstrap(lambda idx: auc(y[idx], s[idx]), groups, n_resamples=300)
    assert res["ci_low"] <= res["point"] <= res["ci_high"]
    assert res["n_groups"] == 100
