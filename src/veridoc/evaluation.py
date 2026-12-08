"""The evaluation protocol (VERIDOC.md §8), written once and used for every detector.

Input: rows {group, split, kind, score}. For every edit kind on the TEST split:
  auc_vs_original   edit vs C0 of the same documents
  auc_vs_null       edit vs its matched process control (null edit of the same editor;
                    C3 classical re-render for classical edits)
  eri               auc_vs_original - auc_vs_null  (Editor Reliance Index)
Thresholds: fitted on VALIDATION originals (C0) at a target false-positive rate, then applied
unchanged to test. Reported: recall per edit kind and false-alarm rate per control.
Confidence intervals: bootstrap over source documents (groups).
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from veridoc.metrics import auc, paired_bootstrap, threshold_at_fpr

CONTROL_OF = {"E0_naive": "C3", "E0_careful": "C3"}
CONTROLS = ("C0", "C3", "C1_E1", "C1_E2")


def control_for(kind: str) -> str:
    """Matched null-process control for an edit kind."""
    if kind in CONTROL_OF:
        return CONTROL_OF[kind]
    editor = kind.split("_")[0]          # E1_edit -> E1
    return f"C1_{editor}"


def _paired(rows: list[dict], pos_kind: str, neg_kind: str):
    """Scores for documents that have both kinds (paired by group)."""
    by = defaultdict(dict)
    for r in rows:
        if r["kind"] in (pos_kind, neg_kind) and r["score"] is not None:
            by[r["group"]][r["kind"]] = r["score"]
    groups = [g for g, d in by.items() if pos_kind in d and neg_kind in d]
    y = np.r_[np.ones(len(groups)), np.zeros(len(groups))]
    s = np.r_[[by[g][pos_kind] for g in groups], [by[g][neg_kind] for g in groups]]
    grp = np.r_[groups, groups]
    return y, s, grp


def evaluate(rows: list[dict], target_fpr: float = 0.05, n_boot: int = 1000,
             seed: int = 0) -> dict:
    test = [r for r in rows if r["split"] == "test"]
    val_c0 = [r["score"] for r in rows
              if r["split"] == "val" and r["kind"] == "C0" and r["score"] is not None]
    out: dict = {"target_fpr": target_fpr, "n_val_originals": len(val_c0), "edits": {},
                 "controls": {}}
    thr = threshold_at_fpr(np.asarray(val_c0), target_fpr) if val_c0 else None
    out["threshold"] = thr
    kinds = sorted({r["kind"] for r in test})
    for kind in kinds:
        scores = np.asarray([r["score"] for r in test if r["kind"] == kind
                             and r["score"] is not None], float)
        entry = {"n": int(scores.size)}
        if thr is not None and scores.size:
            entry["flag_rate"] = float((scores > thr).mean())
        if kind in CONTROLS:
            out["controls"][kind] = entry
            continue
        ctrl = control_for(kind)
        for name, neg in (("vs_original", "C0"), ("vs_null", ctrl)):
            y, s, grp = _paired(test, kind, neg)
            if len(set(y)) < 2:
                entry[f"auc_{name}"] = None
                continue
            entry[f"auc_{name}"] = auc(y, s)
            entry[f"auc_{name}_ci"] = paired_bootstrap(lambda i, y=y, s=s: auc(y[i], s[i]),
                                                       grp, n_resamples=n_boot, seed=seed)
            entry[f"n_pairs_{name}"] = int(y.size // 2)
        entry["matched_control"] = ctrl
        if entry.get("auc_vs_original") is not None and entry.get("auc_vs_null") is not None:
            entry["eri"] = entry["auc_vs_original"] - entry["auc_vs_null"]
            entry["eri_ci"] = _eri_ci(test, kind, ctrl, n_boot, seed)
        out["edits"][kind] = entry
    return out


def _eri_ci(test: list[dict], kind: str, ctrl: str, n_boot: int, seed: int) -> dict:
    """Bootstrap the ERI itself over documents that have edit, C0 and control."""
    by = defaultdict(dict)
    for r in test:
        if r["kind"] in (kind, "C0", ctrl) and r["score"] is not None:
            by[r["group"]][r["kind"]] = r["score"]
    groups = np.asarray([g for g, d in by.items() if len(d) == 3])
    e = np.asarray([by[g][kind] for g in groups])
    o = np.asarray([by[g]["C0"] for g in groups])
    n = np.asarray([by[g][ctrl] for g in groups])

    def stat(i):
        ones = np.ones(i.size)
        a1 = auc(np.r_[ones, 0 * ones], np.r_[e[i], o[i]])
        a2 = auc(np.r_[ones, 0 * ones], np.r_[e[i], n[i]])
        return a1 - a2

    return paired_bootstrap(stat, groups, n_resamples=n_boot, seed=seed)


def strip_prefix(rows: list[dict], prefix: str) -> list[dict]:
    """Keep rows whose kind starts with `prefix` and drop it (e.g. laundered 'R_E1_edit')."""
    return [dict(r, kind=r["kind"][len(prefix):]) for r in rows if r["kind"].startswith(prefix)]


def edit_editor(kind: str) -> str | None:
    """'E1_edit', 'R_E1_careful' -> 'E1'; controls and classical edits -> None."""
    k = kind.removeprefix("R_")
    head = k.split("_")[0]
    if head.startswith("E") and head[1:].isdigit() and head != "E0":
        return head
    return None


def drop_failed_edits(rows: list[dict], status: dict[str, dict[str, str]]
                      ) -> tuple[list[dict], dict[str, int]]:
    """Remove AI-edit rows whose edit did not happen (scripts/check_edits.py).

    status[editor][group] is 'applied', 'unchanged' or 'other'. An AI-edit row is kept only
    if its document is 'applied'; a row with no label is dropped and counted, never kept.
    Controls (C0, C1, C3) and classical edits pass through.
    """
    kept, dropped = [], defaultdict(int)
    for r in rows:
        ed = edit_editor(r["kind"])
        if ed is None:
            kept.append(r)
            continue
        st = status.get(ed, {}).get(r["group"], "unlabelled")
        if st == "applied":
            kept.append(r)
        else:
            dropped[f"{r['kind']}:{st}"] += 1
    return kept, dict(dropped)
