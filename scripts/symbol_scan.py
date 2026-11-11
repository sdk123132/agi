"""docs/828, promoted by docs/846: scan docs/ for registered symbols used as variables
without a declared definition.

Warn-only until 845; docs/846 turns it into a gate for documents numbered 846 and later:
a formula that uses a registered symbol must carry `symbols: key=definition,...`, and a `z`
entry must say which quantile factor it means (1.96 or 2.571), because two live in this repo.
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import design_check as dc  # noqa: E402

REG = os.path.join(ROOT, "configs", "symbol_registry.json")
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(ROOT, "results", "symbol_scan_20261120.json")

DECLARATION = re.compile(r"符号定义|symbol_definition|symbols:")
CUTOFF = 846
Z_VALUES = ("1.96", "2.571")


def docs_from(lo: int, hi: int) -> list[tuple[int, str, str]]:
    out = []
    for name in sorted(os.listdir(DOCS)):
        m = re.match(r"(\d+)_.*\.md$", name)
        if not m:
            continue
        n = int(m.group(1))
        if lo <= n <= hi:
            out.append((n, name, open(os.path.join(DOCS, name), encoding="utf-8",
                                       errors="replace").read()))
    return out


def scan_violations(corpus: list[tuple[int, str, str]], cutoff: int = CUTOFF) -> list[dict]:
    """docs/846 gate: from `cutoff` on, a formula needs a declared definition."""
    violations = []
    for n, name, text in corpus:
        if n < cutoff:
            continue
        if not dc._uses_symbols_as_variables(text):
            continue
        found, ok, keys = dc._symbols_line(text)
        if not found:
            violations.append({"doc": name, "why": "no symbols: line"})
            continue
        if not ok:
            violations.append({"doc": name, "why": "malformed symbols: line"})
            continue
        bad = [k for k in keys if dc.SYMBOL_ALIASES.get(k, k) not in dc.SYMBOLS]
        if bad:
            violations.append({"doc": name, "why": "unknown key(s): " + ",".join(bad)})
            continue
        if any(dc.SYMBOL_ALIASES.get(k, k) == "z" for k in keys):
            hit = re.search(r"^symbols:\s*(.+)$", text, re.M)
            head = hit.group(1) if hit else ""
            parts = [p.strip() for p in re.split(r"[,，]", head)
                     if p.strip().startswith("z=")]
            if not parts or not any(v in parts[0] for v in Z_VALUES):
                violations.append({"doc": name, "why": "z declared without 1.96 or 2.571"})
    return violations


def main() -> int:
    strict = "--strict" in sys.argv
    reg = json.load(open(REG, encoding="utf-8"))["symbols"]
    corpus = docs_from(700, 899)

    report, conflicts, violations = {}, [], []
    for sym, spec in reg.items():
        pat = re.compile(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(sym)) if sym.isascii() \
            else re.compile(re.escape(sym))
        used, declared = [], []
        variant_hits = {v["value"]: [] for v in spec.get("variants", [])}
        for n, name, text in corpus:
            if not pat.search(text):
                continue
            used.append(str(n))
            if DECLARATION.search(text):
                declared.append(str(n))
            for v in spec.get("variants", []):
                if any(mk in text for mk in v["markers"]):
                    variant_hits[v["value"]].append(str(n))
        hit_variants = {k2: v2 for k2, v2 in variant_hits.items() if v2}
        if len(hit_variants) >= 2:
            conflicts.append({"symbol": sym, "variants": hit_variants})
        report[sym] = {"docs_using": used, "docs_declaring": declared,
                       "variant_hits": hit_variants}

    # docs/846 gate: from CUTOFF on, a formula needs a declared definition.
    violations = scan_violations(corpus, CUTOFF)

    res = {"registry": "docs/846", "mode": "strict" if strict else "warn",
           "range": [700, 899], "cutoff": CUTOFF,
           "symbols": report, "conflicts": conflicts, "violations": violations,
           "verdict": "symbol_gate_online" if (strict and not violations) else
                      ("symbol_gate_red" if strict else "symbol_scan_warn_only")}
    if "--no-write" not in sys.argv:
        json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for sym, r in report.items():
        print("  %-6s used in %2d docs | declares definition in %d"
              % (sym, len(r["docs_using"]), len(r["docs_declaring"])))
    print("conflicts", len(conflicts), "| violations", len(violations), "| cutoff", CUTOFF)
    for v in violations:
        print("  VIOLATION", v["doc"], "-", v["why"])
    print("verdict", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT) if "--no-write" not in sys.argv else "(not written)")
    return 1 if (strict and violations) else 0


if __name__ == "__main__":
    raise SystemExit(main())
