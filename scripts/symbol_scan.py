"""docs/828: scan docs/ for symbols that are registered but whose definition is not declared.

Warn-only for one round (the rhythm of docs/809): it prints what it sees and exits 0.
The point is to catch the docs/827 failure mode - the same letter carrying two different
quantities - before it costs another round.
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, "configs", "symbol_registry.json")
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(ROOT, "results", "symbol_scan_20261120.json")

DECLARATION = re.compile(r"符号定义|symbol_definition|symbols:")


def docs_from(lo: int, hi: int) -> list[tuple[str, str]]:
    out = []
    for name in sorted(os.listdir(DOCS)):
        m = re.match(r"(\d+)_.*\.md$", name)
        if not m:
            continue
        n = int(m.group(1))
        if lo <= n <= hi:
            out.append((name, open(os.path.join(DOCS, name), encoding="utf-8", errors="replace").read()))
    return out


def main() -> int:
    reg = json.load(open(REG, encoding="utf-8"))["symbols"]
    corpus = docs_from(700, 899)

    report = {}
    conflicts = []
    for sym, spec in reg.items():
        pat = re.compile(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(sym)) if sym.isascii() \
            else re.compile(re.escape(sym))
        used, declared = [], []
        variant_hits = {v["value"]: [] for v in spec.get("variants", [])}
        for name, text in corpus:
            if not pat.search(text):
                continue
            used.append(name.split("_")[0])
            if DECLARATION.search(text):
                declared.append(name.split("_")[0])
            for v in spec.get("variants", []):
                if any(mk in text for mk in v["markers"]):
                    variant_hits[v["value"]].append(name.split("_")[0])
        hit_variants = {k2: v2 for k2, v2 in variant_hits.items() if v2}
        if len(hit_variants) >= 2:
            conflicts.append({"symbol": sym, "variants": hit_variants})
        report[sym] = {"docs_using": used, "docs_declaring": declared,
                       "variant_hits": hit_variants}

    res = {"registry": "docs/828", "mode": "warn", "range": [700, 899],
           "symbols": report, "conflicts": conflicts,
           "verdict": "symbol_scan_warn_only"}
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for sym, r in report.items():
        print("  %-6s used in %2d docs | declares definition in %d"
              % (sym, len(r["docs_using"]), len(r["docs_declaring"])))
        for v, docs in r["variant_hits"].items():
            print("         variant %-6s -> %s" % (v, ",".join(docs)))
    print("conflicts", len(conflicts))
    for c in conflicts:
        print("  CONFLICT", c["symbol"], c["variants"])
    print("verdict", res["verdict"], "(warn only, never gates)")
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
