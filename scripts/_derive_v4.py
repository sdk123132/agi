"""One-off: derive scripts/causal_chain_run_v4.py from the v3 runner (new bands, new names)."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "scripts", "causal_chain_run_v3.py")
DST = os.path.join(ROOT, "scripts", "causal_chain_run_v4.py")

PAIRS = [
    ('"""docs/722:', '"""docs/726:'),
    ('"sparse_8", 1765000', '"sparse_8", 1815000'),
    ('"sparse_short6", 1775000', '"sparse_short6", 1825000'),
    ('causal_chain_framework_v3_20261119', 'causal_chain_framework_v4_20261119'),
    ('causal_chain_ledger_v3_20261119', 'causal_chain_ledger_v4_20261119'),
    ('"registry": "docs/722"', '"registry": "docs/726"'),
    ('{"registry": "docs/722"', '{"registry": "docs/726"'),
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
