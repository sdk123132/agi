"""One-off: derive scripts/causal_chain_run_v7.py from v6 (fresh bands, fresh filenames).

Only the bands and the output names change: the replication has to be run by the same
instrument, otherwise a difference could be the instrument rather than the world.
"""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "scripts", "causal_chain_run_v6.py")
DST = os.path.join(ROOT, "scripts", "causal_chain_run_v7.py")

PAIRS = [
    ('"""docs/733:', '"""docs/736:'),
    ('"sparse_8", [1875000, 1880000, 1885000, 1890000, 1895000, 1905000]',
     '"sparse_8", [1955000, 1960000, 1965000, 1970000, 1975000, 1980000]'),
    ('"sparse_short6", [1920000, 1925000, 1930000, 1935000, 1940000, 1945000]',
     '"sparse_short6", [1985000, 1990000, 1995000, 2000000, 2005000, 2010000]'),
    ('causal_chain_framework_v6_20261119', 'causal_chain_framework_v7_20261120'),
    ('causal_chain_ledger_v6_b_20261119', 'causal_chain_ledger_v7_20261120'),
    ('"registry": "docs/733"', '"registry": "docs/736"'),
    ('{"registry": "docs/733"', '{"registry": "docs/736"'),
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
