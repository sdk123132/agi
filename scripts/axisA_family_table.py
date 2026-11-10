"""docs/735: audit the family table - which of the quoted gains rest on one band?

Walks the stored axis-A result files, pulls every per-family per-band delta that carries an
interval, deduplicates by (family, band), pools within a family with DerSimonian-Laird, and
marks families with a single band as single-band.  Files that cannot be parsed for this
purpose are listed rather than silently skipped.

output: results/axisA_family_table_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.causal.gates import random_effects  # noqa: E402

OUT = os.path.join(ROOT, "results", "axisA_family_table_20261119.json")
FAM_HINT = ("sparse", "sense", "clean")
Z = 2.069


def collect(path: str) -> list[dict]:
    d = json.load(open(path, encoding="utf-8"))
    rows: list[dict] = []

    def push(fam, node):
        ci = node.get("ci95")
        if not ci or ci[0] is None or node.get("mean") is None:
            return
        if fam is None:
            return
        rows.append({"family": fam, "band": node.get("band") or node.get("band_a"),
                     "mean": float(node["mean"]), "ci95": [float(ci[0]), float(ci[1])]})

    def rec(node, fam):
        if isinstance(node, dict):
            f = node.get("family") if isinstance(node.get("family"), str) else fam
            push(f, node)
            for k, v in node.items():
                sub = k if any(h in str(k) for h in FAM_HINT) else f
                rec(v, sub)
        elif isinstance(node, list):
            for v in node:
                rec(v, fam)

    rec(d, d.get("family") if isinstance(d.get("family"), str) else None)
    return rows


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    files = sorted(glob.glob(os.path.join(ROOT, "results", "axisA_*.json")))
    seen = {}
    skipped = []
    for p in files:
        try:
            rows = collect(p)
        except Exception as exc:                      # noqa: BLE001 - audit must not die
            skipped.append({"file": os.path.basename(p), "reason": f"parse: {exc}"})
            continue
        if not rows:
            skipped.append({"file": os.path.basename(p), "reason": "no per-band delta"})
            continue
        for r in rows:
            key = (r["family"], r["band"], round(r["mean"], 4))
            if key in seen:
                continue
            seen[key] = dict(r, source=os.path.basename(p))

    by_family: dict[str, list[dict]] = {}
    for (fam, _b, _m), r in seen.items():
        by_family.setdefault(fam, []).append(r)

    table = {}
    for fam, rs in sorted(by_family.items()):
        ds = [r["mean"] for r in rs]
        ses = [(r["ci95"][1] - r["ci95"][0]) / (2 * Z) for r in rs]
        if len(rs) >= 2:
            ro = random_effects(ds, ses)
            table[fam] = {"k": len(rs), "pooled": ro["pooled"], "ci95": ro["ci95"],
                          "tau": ro["tau"], "status": "pooled",
                          "bands": sorted({str(r["band"]) for r in rs}),
                          "sources": sorted({r["source"] for r in rs})}
        else:
            r = rs[0]
            table[fam] = {"k": 1, "pooled": round(r["mean"], 4), "ci95": r["ci95"],
                          "tau": None, "status": "single_band", "band": r["band"],
                          "sources": [r["source"]]}

    out = {"registry": "docs/735", "files_scanned": len(files),
           "families": table,
           "single_band": sorted([f for f, v in table.items() if v["status"] == "single_band"]),
           "pooled_families": sorted([f for f, v in table.items() if v["status"] == "pooled"]),
           "skipped": skipped,
           "rule": "a family quoted with one band is labelled single_band and must not be "
                   "read as a replicated effect"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("files scanned: %d | families found: %d" % (len(files), len(table)))
    for fam, v in table.items():
        if v["status"] == "pooled":
            print("%-16s k=%d pooled %+.4f [%+.4f,%+.4f] tau %.4f  bands=%s"
                  % (fam, v["k"], v["pooled"], v["ci95"][0], v["ci95"][1], v["tau"],
                     ",".join(str(b) for b in v["bands"][:4])))
        else:
            print("%-16s SINGLE-BAND %+.4f [%+.4f,%+.4f]  band=%s"
                  % (fam, v["pooled"], v["ci95"][0], v["ci95"][1], v["band"]))
    print("skipped files:", len(skipped))
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
