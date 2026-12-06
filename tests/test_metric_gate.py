import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "check_metrics", Path(__file__).resolve().parents[1] / "scripts" / "check_metrics.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)


def _root(tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "r.json").write_text(json.dumps({"a": {"auc": 0.73512, "rate": 0.299}}))
    return tmp_path


def test_matching_marker_passes(tmp_path):
    text = "AUC <!--m:results/r.json#a.auc-->0.7351<!--/m-->"
    assert gate.check_text(text, _root(tmp_path)) == []


def test_percentage_marker_passes(tmp_path):
    text = "catch <!--m:results/r.json#a.rate-->29.9%<!--/m-->"
    assert gate.check_text(text, _root(tmp_path)) == []


def test_wrong_value_fails(tmp_path):
    text = "AUC <!--m:results/r.json#a.auc-->0.9478<!--/m-->"  # the retracted v1 number
    assert gate.check_text(text, _root(tmp_path))


def test_missing_artifact_fails(tmp_path):
    text = "AUC <!--m:results/nope.json#a.auc-->0.7351<!--/m-->"
    assert gate.check_text(text, _root(tmp_path))


def test_bare_number_in_gate_region_fails(tmp_path):
    text = "<!-- gate:start -->Our detector reaches 0.95 AUC<!-- gate:end -->"
    assert gate.check_text(text, _root(tmp_path))


def test_numbers_outside_gate_regions_are_allowed(tmp_path):
    # Literature numbers are quoted with sources outside gate regions.
    assert gate.check_text("AIForge-Doc reports 0.751 for TruFor.", _root(tmp_path)) == []
