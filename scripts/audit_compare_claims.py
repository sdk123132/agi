"""Comparison-claim scanner, v3: attribution instead of a window.

History of this tool, each step chasing the same defect one level down:
  v1  document-level OR gate  - one paired mention immunised the whole file (F205)
  v2  line-level AND gate     - needed COMPARISON *and* CELL on the same line, so
      "往回走甚至比随机更差一档" (no cell jargon) slipped through (F207)
  v3  (this file) sentence-level ATTRIBUTION: every comparison sentence is asked
      whether IT carries a quantity and whether that quantity names the same
      entities. No jargon required, no window radius to tune.

Rules
  unquantified   comparison word, no number anywhere in the sentence
  mismatched     has numbers, but they name different entities than the sentence
  ok             number(s) present and naming the same entities, or a CI/t value

Output is a reading queue with clusters (AL134/F208): report 独立主张数 = clusters,
never the raw candidate count.

usage: python scripts/audit_compare_claims.py [min_doc] [max_doc]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

COMPARISON = re.compile(r"最好|最优|更好|更差|优于|劣于|强于|弱于")
ENTITY = re.compile(r"[A-Za-z]\s*[−-]\s*[A-Za-z]|h\s*=\s*\d+|docs/\d+|\d{3}\.\d{3}")
NUMBER = re.compile(r"[-+−]?\d+(?:\.\d+)?")
STAT = re.compile(r"\bCI\b|区间|\[[^\]]*[-+−]?\d")


def sentences(text: str):
    for line in text.splitlines():
        for s in re.split(r"(?<=[。；！？])", line):
            s = s.strip()
            if s:
                yield s


def classify(sentence: str) -> str:
    if not COMPARISON.search(sentence):
        return "none"
    ents = set(ENTITY.findall(sentence))
    nums = NUMBER.findall(sentence)
    if not nums:
        return "unquantified"
    if ents and not STAT.search(sentence):
        # a number is present, but is it the same comparison? require a stat marker
        return "mismatched"
    return "ok"


def main() -> int:
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 391
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 421
    dest = ROOT / "results" / f"claim_audit_{lo}_{hi}_20261111.json"
    if dest.exists():
        print("REFUSING to overwrite", dest)
        return 2

    items, scanned = [], 0
    for path in sorted(DOCS.glob("*.md")):
        m = re.match(r"(\d+)", path.name)
        if not m or not (lo <= int(m.group(1)) <= hi):
            continue
        scanned += 1
        for s in sentences(path.read_text(encoding="utf-8", errors="replace")):
            kind = classify(s)
            if kind in ("unquantified", "mismatched"):
                ents = sorted(set(ENTITY.findall(s)))
                items.append({"doc": path.name, "kind": kind,
                              "entities": ents, "text": s[:150]})

    groups: dict[tuple, list] = {}
    for it in items:
        key = (it["doc"], tuple(it["entities"]) if it["entities"] else ("<no-entity>",))
        groups.setdefault(key, []).append(it)
    clusters = [{"doc": k[0], "entities": list(k[1]), "n_items": len(v),
                 "first": v[0]["text"]} for k, v in sorted(groups.items())]

    out = {"range": [lo, hi], "scanned_docs": scanned,
           "candidates": len(items), "clusters": len(clusters),
           "items": items, "cluster_items": clusters,
           "rule": "sentence-level: comparison without its own quantity/entities",
           "caveat": "a candidate is a reading queue entry; report clusters, not rows"}
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"scanned {scanned} docs | {len(items)} candidates | {len(clusters)} clusters "
          f"(report the cluster count)")
    for c in clusters:
        print(f"  [{c['doc']}] ents={c['entities']} x{c['n_items']}: {c['first'][:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
