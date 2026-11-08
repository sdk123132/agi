"""Candidate scanner for "comparison without a difference+CI" - LINE level.

AL133/F205: the first version skipped a whole document as soon as any paired-test
mention appeared anywhere in it (`if PAIRED.search(txt): continue`). docs/421 does
contain `t=1.07` and also says "最好", but that t does not support that sentence -
one合格 mention immunised the entire file. Same shape as F164: one dead branch
hiding the others.

Now the unit is the line: a line that makes a comparison must have its evidence on
itself or within +-2 lines. Output is a reading queue, never a violation count
(AL132/F203), and any引用 must carry precision/recall (AL133/F206).

usage: python scripts/audit_cell_compare.py [min_doc] [max_doc]
output: results/cell_audit_lines_YYYYMMDD.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "results" / "cell_audit_lines_20261111.json"


def out_path(lo: int, hi: int):
    return ROOT / "results" / f"cell_audit_lines_{lo}_{hi}_20261111.json"

COMPARISON = re.compile(r"最好|最优|更好|优于|劣于|显著优于|显著劣于|更差")
CELL = re.compile(r"h\s*=\s*\d+|cell|臂|组|批次|两档|三档")
EVIDENCE = re.compile(r"配对|两样本|Welch|独立样本|\bt\s*=\s*[-+]?\d|\bCI\b|区间|\[\s*[-+]?\d+\.\d+")
WINDOW = 2


def main() -> int:
    import sys
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 420
    dest = out_path(lo, hi)
    if dest.exists():
        print("REFUSING to overwrite", dest)
        return 2

    candidates, scanned = [], 0
    for path in sorted(DOCS.glob("*.md")):
        m = re.match(r"(\d+)", path.name)
        if not m or not (lo <= int(m.group(1)) <= hi):
            continue
        scanned += 1
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for i, line in enumerate(lines):
            if not COMPARISON.search(line) or not CELL.search(line):
                continue
            window = lines[max(0, i - WINDOW): i + WINDOW + 1]
            if any(EVIDENCE.search(w) for w in window):
                continue
            candidates.append({"doc": path.name, "line": i + 1,
                               "text": line.strip()[:140]})

    out = {"range": [lo, hi], "scanned_docs": scanned, "candidates": len(candidates),
           "items": candidates,
           "rule": "comparison word + cell marker on one line, no evidence within +-2 lines",
           "caveat": "a candidate is a reading queue entry; precision is low by design "
                     "(disclaimers and world descriptions look the same to a regex)"}
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"scanned {scanned} docs, {len(candidates)} line candidates")
    for c in candidates:
        print(f"  {c['doc']}:{c['line']}  {c['text'][:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
