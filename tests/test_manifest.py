"""Checks on the committed manifest. Runs without the images (CI-safe)."""

import json
from collections import defaultdict
from pathlib import Path

import pytest

from veridoc.splits import Item, assign_split, check_leakage

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifests" / "midv_templates.jsonl"
PILOT = ROOT / "manifests" / "pilot50.json"

pytestmark = pytest.mark.skipif(not MANIFEST.exists(), reason="run scripts/build_index.py")


def _rows():
    return [json.loads(line) for line in MANIFEST.read_text().splitlines()]


def test_one_row_per_document_and_type_in_key():
    rows = _rows()
    assert len(rows) == 1000
    assert len({r["doc_id"] for r in rows}) == 1000
    assert all(r["doc_id"].startswith(r["doc_type"] + "/") for r in rows)


def test_split_is_a_pure_function_of_doc_id():
    for r in _rows():
        assert r["split"] == assign_split(r["doc_id"])


def test_manifest_has_no_leakage():
    check_leakage([Item(r["path"], r["doc_id"], r["split"], r["sha256"]) for r in _rows()])


def test_pilot_is_train_only_and_balanced():
    pilot = json.loads(PILOT.read_text())["doc_ids"]
    split = {r["doc_id"]: r["split"] for r in _rows()}
    assert len(pilot) == 50 and len(set(pilot)) == 50
    assert all(split[d] == "train" for d in pilot)
    per_type = defaultdict(int)
    for d in pilot:
        per_type[d.split("/")[0]] += 1
    assert set(per_type.values()) == {5}
