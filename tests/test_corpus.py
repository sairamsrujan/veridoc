import pytest

from veridoc.corpus import plan_crop, select_corpus
from veridoc.midv import DOC_TYPES, Box
from veridoc.splits import assign_split


def _split_of():
    return {f"{t}/{i:02d}": assign_split(f"{t}/{i:02d}") for t in DOC_TYPES for i in range(100)}


def test_select_corpus_respects_counts_splits_and_keeps_pilot():
    split_of = _split_of()
    pilot = [d for d in split_of if split_of[d] == "train"][:3]
    chosen = select_corpus(split_of, pilot, {"train": 8, "val": 6, "test": 6})
    assert len(chosen) == 200
    assert all(chosen[d] == split_of[d] for d in chosen)
    assert set(pilot) <= set(chosen)
    for t in DOC_TYPES:
        per = [chosen[d] for d in chosen if d.startswith(t + "/")]
        assert per.count("train") == 8 and per.count("val") == 6 and per.count("test") == 6


def test_select_corpus_fails_loudly_when_too_few():
    with pytest.raises(ValueError):
        select_corpus(_split_of(), [], {"test": 90})


@pytest.mark.parametrize("box,size", [
    (Box(500, 300, 101, 18), (1136, 803)),
    (Box(20, 20, 360, 52), (2167, 1360)),
    (Box(500, 680, 400, 30), (929, 730)),  # near the bottom-right corner
])
def test_plan_crop_stays_inside_page_and_contains_the_field(box, size):
    rect, ew, eh = plan_crop(box, size)
    assert ew % 16 == 0 and eh % 16 == 0
    assert 0 <= rect.x and rect.x + rect.w <= size[0]
    assert 0 <= rect.y and rect.y + rect.h <= size[1]
    assert rect.x <= box.x and box.x + box.w <= rect.x + rect.w
