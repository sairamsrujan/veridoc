#!/usr/bin/env python3
"""Report figures, drawn only from results/eval_*.json (no number is typed in here).

  python -I scripts/figures.py            -> figures/eri_<condition>.png (+ .svg)

One panel per detector, one row per edit kind. Each row has two dots with 95% bootstrap
intervals (over source documents): AUC of the edit against originals (C0) and against its
matched null-process control (C1 null edit, or C3 re-render for classical edits). The
horizontal gap between the two dots is the Editor Reliance Index (ERI). 0.5 = chance.
"""

from __future__ import annotations

import json

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt

from veridoc.artifacts import RESULTS, ROOT

OUT = ROOT / "figures"
BLUE, ORANGE = "#257de0", "#f47230"        # reference categorical slots 1 and 2
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = (("auc_vs_original", "vs original (C0)", BLUE, "o"),
          ("auc_vs_null", "vs matched null control", ORANGE, "s"))
EDIT_ORDER = ("E0_naive", "E0_careful", "E1_edit", "E1_careful", "E2_edit", "E2_careful")
LABELS = {"E0_naive": "Classical, naive", "E0_careful": "Classical, careful",
          "E1_edit": "FLUX.2 klein, naive", "E1_careful": "FLUX.2 klein, careful",
          "E2_edit": "Qwen-Image-2.1, naive", "E2_careful": "Qwen-Image-2.1, careful"}


def detectors(condition: str) -> dict[str, dict]:
    suffix = "_laundered" if condition == "laundered" else ""
    out = {}
    for p in sorted(RESULTS.glob("eval_*.json")):
        name = p.stem.removeprefix("eval_")
        if name == "summary" or name.endswith("_laundered") != bool(suffix):
            continue
        out[name.removesuffix(suffix)] = json.loads(p.read_text())
    return out


def panel(ax, res: dict, title: str) -> None:
    kinds = [k for k in EDIT_ORDER if k in res["edits"]]
    for i, kind in enumerate(kinds):
        e = res["edits"][kind]
        for j, (key, _, color, marker) in enumerate(SERIES):
            if e.get(key) is None:
                continue
            ci = e[f"{key}_ci"]
            y = i + (j - 0.5) * 0.28
            ax.plot([ci["ci_low"], ci["ci_high"]], [y, y], color=color, lw=2,
                    solid_capstyle="round", zorder=2)
            ax.plot(e[key], y, marker=marker, ms=7, color=color, mec="white", mew=2, zorder=3)
        if e.get("eri") is not None:
            ax.text(1.02, i, f"ERI {e['eri']:+.2f}", va="center", ha="left", fontsize=8,
                    color=INK2, transform=ax.get_yaxis_transform())
    ax.axvline(0.5, color=INK2, lw=1, ls=(0, (3, 3)), zorder=1)
    ticks = [f"{LABELS.get(k, k)}\nn = {res['edits'][k].get('n_pairs_vs_original', 0)} documents"
             for k in kinds]
    ax.set_yticks(range(len(kinds)), ticks, fontsize=9, color=INK)
    ax.set_ylim(len(kinds) - 0.5, -0.5)
    ax.set_xlim(0, 1)
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.grid(axis="x", color=GRID, lw=1)
    ax.tick_params(axis="x", colors=INK2, labelsize=8)
    ax.tick_params(axis="y", length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.set_axisbelow(True)


def figure(condition: str) -> str | None:
    dets = detectors(condition)
    dets = {k: v for k, v in dets.items() if v.get("edits")}
    if not dets:
        return None
    rows = max(len([k for k in EDIT_ORDER if k in v["edits"]]) for v in dets.values())
    fig, axes = plt.subplots(len(dets), 1, figsize=(7.2, 0.9 + len(dets) * (0.45 * rows + 0.6)),
                             sharex=True, squeeze=False)
    for ax, (name, res) in zip(axes[:, 0], dets.items(), strict=True):
        panel(ax, res, name)
    axes[-1, 0].set_xlabel("AUC (0.5 = chance)", fontsize=9, color=INK2)
    handles = [plt.Line2D([], [], color=c, marker=m, lw=2, ms=7, mec="white", mew=2, label=lab)
               for _, lab, c, m in SERIES]
    fig.legend(handles=handles, loc="upper left", ncol=2, frameon=False, fontsize=9,
               bbox_to_anchor=(0.01, 1.0))
    head = "after simulated re-photographing" if condition == "laundered" else "clean images"
    fig.suptitle(f"Edit detection vs. editor detection ({head})", x=0.01, y=1.02,
                 ha="left", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0, 0.9, 0.98))
    OUT.mkdir(exist_ok=True)
    stem = OUT / f"eri_{condition}"
    for ext in ("png", "svg"):
        fig.savefig(f"{stem}.{ext}", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return f"{stem.relative_to(ROOT)}.png"


def main() -> None:
    for condition in ("clean", "laundered"):
        print(condition, figure(condition))


if __name__ == "__main__":
    main()
