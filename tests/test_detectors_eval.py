import numpy as np
from PIL import Image, ImageDraw

from veridoc.detectors import d6_score, score_d0
from veridoc.evaluation import control_for, evaluate
from veridoc.imageio import encode_canonical
from veridoc.midv import Box
from veridoc.mrz import replace_fields

SPECIMEN_L2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def test_d6_consistent_mismatch_and_unreadable():
    assert d6_score(SPECIMEN_L2, "12.08.1974") == (0.0, "consistent")
    assert d6_score(SPECIMEN_L2, "12.08.1979") == (1.0, "mrz_printed_mismatch")      # naive
    careful = replace_fields(SPECIMEN_L2, birth_date="790812")
    assert d6_score(careful, "12.08.1979") == (0.0, "consistent")                     # careful
    assert d6_score(SPECIMEN_L2[:20], "12.08.1974")[0] == 0.5                          # OCR fail
    assert d6_score(SPECIMEN_L2.replace("<<<<<10", "<<<<10"), "12.08.1974")[0] == 0.0  # repaired


def test_d0_flags_a_pasted_differently_compressed_patch():
    import io
    rng = np.random.default_rng(0)
    base = Image.fromarray(rng.integers(90, 160, (400, 600, 3), dtype=np.uint8))
    page = Image.open(io.BytesIO(encode_canonical(base))).convert("RGB")
    box = Box(250, 180, 100, 30)
    patch = Image.new("RGB", (100, 30), (120, 120, 120))
    ImageDraw.Draw(patch).text((5, 5), "1992", fill=(0, 0, 0))
    edited = page.copy()
    edited.paste(patch, (250, 180))
    edited = Image.open(io.BytesIO(encode_canonical(edited))).convert("RGB")
    assert score_d0(edited, box)["D0_noise"] != score_d0(page, box)["D0_noise"]


def test_control_mapping():
    assert control_for("E0_naive") == "C3"
    assert control_for("E1_edit") == "C1_E1"
    assert control_for("E2_careful") == "C1_E2"


def _rows(edit_shift, null_shift, n=60, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for split in ("val", "test"):
        for i in range(n):
            g = f"{split}/{i}"
            rows.append({"group": g, "split": split, "kind": "C0", "score": rng.normal()})
            rows.append({"group": g, "split": split, "kind": "E1_edit",
                         "score": rng.normal(edit_shift)})
            rows.append({"group": g, "split": split, "kind": "C1_E1",
                         "score": rng.normal(null_shift)})
    return rows


def test_evaluate_detects_editor_reliance():
    res = evaluate(_rows(edit_shift=2.0, null_shift=2.0), n_boot=200)
    e = res["edits"]["E1_edit"]
    assert e["auc_vs_original"] > 0.85
    assert abs(e["auc_vs_null"] - 0.5) < 0.15
    assert e["eri"] > 0.3 and e["eri_ci"]["ci_low"] > 0.1
    assert res["controls"]["C1_E1"]["flag_rate"] > 0.5       # null edits flagged as forged


def test_evaluate_semantic_detector_has_low_eri():
    res = evaluate(_rows(edit_shift=2.0, null_shift=0.0), n_boot=200)
    e = res["edits"]["E1_edit"]
    assert abs(e["eri"]) < 0.1
    assert res["controls"]["C1_E1"]["flag_rate"] < 0.2


def test_recapture_is_deterministic_same_size_and_changes_pixels():
    from veridoc.launder import recapture
    rng = np.random.default_rng(1)
    img = Image.fromarray(rng.integers(0, 255, (120, 200, 3), dtype=np.uint8))
    a, pa = recapture(img, "x/1")
    b, _ = recapture(img, "x/1")
    _, pc = recapture(img, "x/2")
    assert a.size == img.size
    assert np.array_equal(np.asarray(a), np.asarray(b))
    assert pa != pc
    assert np.abs(np.asarray(a, int) - np.asarray(img, int)).mean() > 5


def test_evaluate_handles_laundered_kinds_by_prefix():
    rows = [dict(r, kind="R_" + r["kind"]) for r in _rows(2.0, 0.0)]
    from veridoc.evaluation import strip_prefix
    res = evaluate(strip_prefix(rows, "R_"), n_boot=100)
    assert "E1_edit" in res["edits"]


def test_edit_editor():
    from veridoc.evaluation import edit_editor
    assert edit_editor("E1_edit") == "E1"
    assert edit_editor("R_E2_careful") == "E2"
    assert edit_editor("E0_naive") is None
    assert edit_editor("C1_E1") is None
    assert edit_editor("C0") is None


def test_drop_failed_edits():
    from veridoc.evaluation import drop_failed_edits
    rows = [{"kind": k, "group": g} for g in ("a", "b", "c")
            for k in ("C0", "C1_E1", "E1_edit", "E1_careful", "R_E1_edit", "E0_naive")]
    status = {"E1": {"a": "applied", "b": "unchanged"}}          # c has no label
    kept, dropped = drop_failed_edits(rows, status)
    ai = [r for r in kept if r["kind"] in ("E1_edit", "E1_careful", "R_E1_edit")]
    assert {r["group"] for r in ai} == {"a"}
    assert sum(r["kind"] in ("C0", "C1_E1", "E0_naive") for r in kept) == 9
    assert dropped["E1_edit:unchanged"] == 1
    assert dropped["E1_careful:unlabelled"] == 1
