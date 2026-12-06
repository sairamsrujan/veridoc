"""Group-aware splits and leakage checks (VERIDOC.md §6.5).

Rules:
- every image derived from one source document (original, controls, edits, captures)
  carries the same group id and lands in the same split;
- splits come from sha256(seed:group) hash buckets, so they do not depend on order;
- leakage is asserted on group ids, file paths, content hashes and perceptual hashes.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

DEFAULT_FRACTIONS = (("train", 0.6), ("val", 0.2), ("test", 0.2))


def bucket(group_id: str, seed: str = "veridoc-v3") -> float:
    """Deterministic number in [0, 1) for a group id."""
    digest = hashlib.sha256(f"{seed}:{group_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def assign_split(
    group_id: str,
    fractions: Sequence[tuple[str, float]] = DEFAULT_FRACTIONS,
    seed: str = "veridoc-v3",
) -> str:
    total = sum(f for _, f in fractions)
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"fractions must sum to 1, got {total}")
    b, edge = bucket(group_id, seed), 0.0
    for name, frac in fractions:
        edge += frac
        if b < edge:
            return name
    return fractions[-1][0]


@dataclass(frozen=True)
class Item:
    """One image in a manifest."""

    path: str
    group: str
    split: str
    sha256: str
    phash: str | None = None  # hex perceptual hash, optional


class LeakageError(AssertionError):
    pass


def check_leakage(items: Iterable[Item], max_phash_distance: int = 0) -> None:
    """Raise LeakageError if any group, path, content hash or near-duplicate crosses splits.

    `max_phash_distance` > 0 also flags near-duplicates (Hamming distance on the
    perceptual hash) between different splits. Edits of the same document are
    near-duplicates by design, which is why they must share a group and a split.
    """
    items = list(items)
    problems: list[str] = []
    for key_name in ("group", "path", "sha256"):
        seen: dict[str, set[str]] = defaultdict(set)
        for it in items:
            seen[getattr(it, key_name)].add(it.split)
        for key, splits in seen.items():
            if len(splits) > 1:
                problems.append(f"{key_name} {key!r} appears in splits {sorted(splits)}")
    paths = [it.path for it in items]
    if len(paths) != len(set(paths)):
        problems.append("duplicate file paths in manifest (v1 bug: 200 files behind 2000 rows)")
    if max_phash_distance > 0:
        problems.extend(_phash_cross_split(items, max_phash_distance))
    if problems:
        raise LeakageError("; ".join(problems[:20]) + (" ..." if len(problems) > 20 else ""))


def _phash_cross_split(items: Sequence[Item], max_dist: int) -> list[str]:
    by_split: Mapping[str, list[Item]] = defaultdict(list)
    for it in items:
        if it.phash:
            by_split[it.split].append(it)
    names = sorted(by_split)
    out: list[str] = []
    for i, a_name in enumerate(names):
        for b_name in names[i + 1:]:
            for a in by_split[a_name]:
                ha = int(a.phash, 16)
                for b in by_split[b_name]:
                    if (ha ^ int(b.phash, 16)).bit_count() <= max_dist:
                        out.append(f"near-duplicate across {a_name}/{b_name}: {a.path} ~ {b.path}")
    return out


def shard_of(group_id: str, n_shards: int, seed: str = "veridoc-v3-shard") -> int:
    """Which of n_shards a document belongs to. Whole documents never straddle shards,
    so a Kaggle session that dies mid-run can be re-run for its shard alone."""
    if n_shards < 1:
        raise ValueError("n_shards must be >= 1")
    return min(int(bucket(group_id, seed=seed) * n_shards), n_shards - 1)


def parse_shard(spec: str) -> tuple[int, int]:
    """'3/20' -> (3, 20); shards are numbered from 0."""
    i, n = (int(x) for x in spec.split("/"))
    if not 0 <= i < n:
        raise ValueError(f"bad shard {spec!r}")
    return i, n
