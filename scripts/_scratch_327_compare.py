"""docs/327 comparison: ac922 replication vs the local numbers, per segment, per summary,
and on a 100-row per-seed sample. Tolerance 1e-9 as registered.

output: results/ac922_replication_compare_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
TOL = 1e-9


def load(name):
    return json.loads((R / name).read_text(encoding="utf-8"))


def main() -> int:
    out_path = R / "ac922_replication_compare_20261108.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    rep = load("ac922_replication_20261108.json")
    refs = {"sparse_short6": load("segment_stats_20261108.json"),
            "sense_long": load("seg_stats_senselong_20261108.json")}
    ledgers = {"sparse_short6": load("segment_seed_ledger_20261108.json"),
               "sense_long": load("seg_stats_senselong_20261108.json")}

    per_family = {}
    for fam, ref in refs.items():
        got = rep["families"][fam]
        seg_mm = []
        for g, w in zip(got["segments"], ref["segments"]):
            for f in ("E1_pp", "E2"):
                if abs(g[f] - w[f]) > TOL:
                    seg_mm.append({"segment": g["segment"], "field": f,
                                   "ac922": g[f], "local": w[f]})
        sum_mm = []
        for f in ("E1_mean_pp", "E2_mean", "E1_sd_pp", "E2_sd"):
            if abs(got["summary"][f] - ref["summary"][f]) > TOL:
                sum_mm.append({"field": f, "ac922": got["summary"][f], "local": ref["summary"][f]})
        for f in ("E1_t7_ci", "E2_t7_ci"):
            if any(abs(a - b) > TOL for a, b in zip(got["summary"][f], ref["summary"][f])):
                sum_mm.append({"field": f, "ac922": got["summary"][f], "local": ref["summary"][f]})

        a = {(r["seed"], r["arm"]): (r["alive"], r["meals50"]) for r in got["seed_rows"]}
        b = {(r["seed"], r["arm"]): (r["alive"], r["meals50"]) for r in ledgers[fam]["seed_rows"]}
        common = sorted(set(a) & set(b))
        sample = common[::max(1, len(common) // 100)][:100]
        seed_mm = [{"seed": s, "arm": arm, "ac922": list(a[(s, arm)]), "local": list(b[(s, arm)])}
                   for (s, arm) in sample if a[(s, arm)] != b[(s, arm)]]
        per_family[fam] = {"segments_compared": len(got["segments"]),
                           "segment_mismatches": seg_mm,
                           "summary_mismatches": sum_mm,
                           "seed_sample": len(sample),
                           "seed_mismatches": seed_mm,
                           "rows_total": len(common)}

    ok = all(not v["segment_mismatches"] and not v["summary_mismatches"]
             and not v["seed_mismatches"] for v in per_family.values())
    out = {"registry": "docs/327", "tolerance": TOL, "per_family": per_family,
           "verdict": {"bit_identical": bool(ok)}}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for fam, v in per_family.items():
        print(fam, "seg_mm", len(v["segment_mismatches"]), "sum_mm", len(v["summary_mismatches"]),
              "seed_mm", len(v["seed_mismatches"]), "/", v["seed_sample"],
              "rows", v["rows_total"])
    print("bit_identical", ok)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
