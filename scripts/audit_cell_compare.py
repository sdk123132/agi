"""docs/422: audit historical docs for "juxtaposition presented as comparison".

Heuristic, deliberately conservative:
  flag a document when it uses >= 2 verdict words, cites two or more cells/arms
  (h=, cell, 臂, or two different table blocks) and never mentions a paired test
  (配对, t=, paired).

It is a reading aid, not a verdict: every hit still needs a human look, which is
what docs/422 records.

output: results/cell_audit_20261111.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "results" / "cell_audit_20261111.json"

VERDICT = re.compile(r"显著优于|显著劣于|低于可判门|优于|劣于")
PAIRED = re.compile(r"配对|paired|\bt\s*=\s*[-+]?\d|\bt值")
CELLS = re.compile(r"h\s*=\s*\d+|cell|臂|分组|两组|三组")


def main() -> int:
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    hits, scanned = [], 0
    for path in sorted(DOCS.glob("*.md")):
        m = re.match(r"(\d+)", path.name)
        if not m:
            continue
        num = int(m.group(1))
        if num < 300 or num > 420:
            continue
        scanned += 1
        txt = path.read_text(encoding="utf-8", errors="replace")
        words = VERDICT.findall(txt)
        if len(words) < 2:
            continue
        if PAIRED.search(txt):
            continue
        cells = CELLS.findall(txt)
        if len(set(cells)) < 2 and len(cells) < 3:
            continue
        hits.append({"doc": path.name, "n_verdict_words": len(words),
                     "cell_markers": len(cells),
                     "sample": sorted(set(w for w in words))[:4]})

    out = {"scanned": scanned, "hits": len(hits), "items": hits,
           "rule": ">=2 verdict words, >=2 cell markers, no paired-test language",
           "note": "a hit is a reading queue entry, not a finding"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"scanned {scanned} docs, {len(hits)} hits")
    for h in hits:
        print(f"  {h['doc']}  words={h['n_verdict_words']} cells={h['cell_markers']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
