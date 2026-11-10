"""One-off: derive scripts/causal_chain_run_v3.py from the v2 runner.

v3 changes bands, output names and the ledger path only; the measurement code is identical,
which is the point - the framework changed, not the instrument.
"""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "scripts", "causal_chain_run_v2.py")
DST = os.path.join(ROOT, "scripts", "causal_chain_run_v3.py")

PAIRS = [
    ('"""docs/718:', '"""docs/722:'),
    ('"sparse_8", 1725000', '"sparse_8", 1765000'),
    ('"sparse_short6", 1735000', '"sparse_short6", 1775000'),
    ('causal_chain_framework_v2_20261119', 'causal_chain_framework_v3_20261119'),
    ('causal_chain_ledger_v2_20261119', 'causal_chain_ledger_v3_20261119'),
    ('"registry": "docs/718"', '"registry": "docs/722"'),
    ('{"registry": "docs/718"', '{"registry": "docs/722"'),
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
