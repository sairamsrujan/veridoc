#!/usr/bin/env python3
"""Metric-artifact gate (VERIDOC.md §10, habit 1). CI fails if a reported number has no artifact.

Two rules, applied to the files given on the command line (default: README.md, docs/report.md):

1. Every marker  <!--m:results/x.json#path.to.key-->VALUE<!--/m-->  must match the JSON value
   (compared at the number of decimals shown; percentages are compared as value*100).
2. Inside  <!-- gate:start --> ... <!-- gate:end -->  regions, any decimal number or percentage
   that is not inside a marker is an error. Put results tables inside such regions.

Exit code 0 = clean, 1 = problems found.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = re.compile(r"<!--m:(?P<file>[^#>]+)#(?P<key>[^>]+?)-->(?P<shown>.*?)<!--/m-->", re.DOTALL)
REGION = re.compile(r"<!--\s*gate:start\s*-->(?P<body>.*?)<!--\s*gate:end\s*-->", re.DOTALL)
BARE_NUMBER = re.compile(r"(?<![\w.])-?\d+\.\d+%?|(?<![\w.])\d+%")


def lookup(obj, dotted: str):
    for part in dotted.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def check_text(text: str, root: Path = ROOT) -> list[str]:
    problems: list[str] = []
    for m in MARKER.finditer(text):
        file, key, shown = m["file"].strip(), m["key"].strip(), m["shown"].strip()
        path = root / file
        if not path.exists():
            problems.append(f"marker points to missing artifact {file}")
            continue
        try:
            value = lookup(json.loads(path.read_text()), key)
        except (KeyError, IndexError, ValueError) as exc:
            problems.append(f"{file}#{key}: key not found ({exc})")
            continue
        if not _matches(shown, value):
            problems.append(f"{file}#{key}: text shows {shown!r} but artifact has {value!r}")
    for region in REGION.finditer(text):
        body = MARKER.sub("", region["body"])
        for n in BARE_NUMBER.finditer(body):
            problems.append(f"bare number {n.group(0)!r} inside a gate region has no artifact marker")
    return problems


def _matches(shown: str, value) -> bool:
    if isinstance(value, str):
        return shown == value
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return shown == str(value)
    pct = shown.endswith("%")
    num = shown.rstrip("%").replace(",", "")
    try:
        shown_val = float(num)
    except ValueError:
        return False
    decimals = len(num.split(".")[1]) if "." in num else 0
    target = value * 100 if pct else value
    return round(target, decimals) == round(shown_val, decimals)


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or [ROOT / "README.md", ROOT / "docs" / "report.md"]
    problems: list[str] = []
    for f in files:
        if f.exists():
            problems += [f"{f.name}: {p}" for p in check_text(f.read_text(encoding="utf-8"))]
    for p in problems:
        print(p)
    print("metric gate:", "FAIL" if problems else "ok", f"({len(problems)} problems)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
