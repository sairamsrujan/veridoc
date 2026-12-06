"""Metrics used in VERIDOC.md §5 and §8: AUC, recall at a fixed FPR, ERI, bootstrap CIs.

Thresholds are always fitted on validation scores and applied unchanged to test scores.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from sklearn.metrics import roc_auc_score


def auc(y_true: np.ndarray, scores: np.ndarray) -> float:
    return float(roc_auc_score(np.asarray(y_true), np.asarray(scores)))


def threshold_at_fpr(neg_scores_val: np.ndarray, target_fpr: float) -> float:
    """Smallest threshold whose false-positive rate on validation negatives is <= target.

    A sample is flagged when score > threshold.
    """
    neg = np.sort(np.asarray(neg_scores_val, dtype=float))
    if neg.size == 0:
        raise ValueError("need validation negatives")
    k = int(np.floor(target_fpr * neg.size))  # number of negatives allowed above threshold
    return float(neg[neg.size - k - 1]) if k < neg.size else float(neg[0]) - 1e-12


def rates_at_threshold(y_true: np.ndarray, scores: np.ndarray, thr: float) -> dict:
    y, s = np.asarray(y_true).astype(bool), np.asarray(scores, dtype=float)
    flagged = s > thr
    tp, fp = int((flagged & y).sum()), int((flagged & ~y).sum())
    pos, neg = int(y.sum()), int((~y).sum())
    return {
        "threshold": float(thr),
        "recall": tp / pos if pos else None,
        "fpr": fp / neg if neg else None,
        "tp": tp, "fp": fp, "n_pos": pos, "n_neg": neg,
    }


def editor_reliance_index(
    edit_scores: np.ndarray, original_scores: np.ndarray, null_edit_scores: np.ndarray
) -> dict:
    """ERI = AUC(edits vs originals) - AUC(edits vs null edits). See VERIDOC.md §5."""
    e, o, n = (np.asarray(a, dtype=float) for a in (edit_scores, original_scores, null_edit_scores))
    auc_orig = auc(np.r_[np.ones_like(e), np.zeros_like(o)], np.r_[e, o])
    auc_null = auc(np.r_[np.ones_like(e), np.zeros_like(n)], np.r_[e, n])
    return {"auc_vs_original": auc_orig, "auc_vs_null_edit": auc_null, "eri": auc_orig - auc_null}


def paired_bootstrap(
    stat: Callable[[np.ndarray], float],
    groups: np.ndarray,
    n_resamples: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict:
    """Bootstrap over *source documents* (groups), not over images.

    `stat` receives a boolean-free index array of resampled row positions and returns a float.
    Resampling whole groups keeps an original and its edits together, as the split does.
    """
    rng = np.random.default_rng(seed)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    rows_by_group = {g: np.flatnonzero(groups == g) for g in uniq}
    point = stat(np.arange(groups.size))
    values = []
    for _ in range(n_resamples):
        pick = rng.choice(uniq, size=uniq.size, replace=True)
        idx = np.concatenate([rows_by_group[g] for g in pick])
        try:
            values.append(stat(idx))
        except ValueError:  # a resample with one class only
            continue
    lo, hi = np.quantile(values, [alpha / 2, 1 - alpha / 2])
    return {"point": float(point), "ci_low": float(lo), "ci_high": float(hi),
            "n_resamples_used": len(values), "n_groups": int(uniq.size)}
