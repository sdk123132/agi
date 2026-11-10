"""One-off: derive scripts/axisA_mining_707.py from the 705 mining script.

Kept as a file so the pipe characters in the pose names survive the shell untouched.
"""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "scripts", "axisA_mining_705.py")
DST = os.path.join(ROOT, "scripts", "axisA_mining_707.py")

PAIRS = [
    ('FAMILY = "sparse_8"', 'FAMILY = "sparse_mid6"'),
    ("B1, N1 = 1625000, 24", "B1, N1 = 1645000, 24"),
    ("B2, N2 = 1635000, 48", "B2, N2 = 1655000, 48"),
    ('CHAMP = "nearest|m0.20|h1.5"', 'CHAMP = "cells|h1.0"'),
    ('docs/705', 'docs/707'),
    ('axisA_mining_705_20261119', 'axisA_mining_707_20261119'),
    ('"""docs/705:', '"""docs/707:'),
]


def main() -> int:
    if os.path.exists(DST):
        print("REFUSING to overwrite", DST)
        return 2
    s = io.open(SRC, encoding="utf-8").read()
    for a, b in PAIRS:
        s = s.replace(a, b)
    io.open(DST, "w", encoding="utf-8", newline="\n").write(s)
    print("written", DST)
    for a, b in PAIRS:
        print("  %-32s -> %-28s %s" % (a, b, "ok" if b in s else "MISSING"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
