"""docs/526: backfill seed_rows for the P3 line from the per-pair row files.

guard_check's `field` guard wants a results file to carry `seed_rows` (F97: every
block-level number must be re-derivable from the seeds). The P3 block files only store
`per_block`, so the guard reports `seed_rows anywhere=False`.

The per-pair rows do exist, so this derives seed rows (one per block x seed, averaged over
the four scales), checks that the seed-level means reproduce the stored per-block deltas,
and writes a single machine-readable ledger.

output: results/p3_seed_rows_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
TOL = 6e-4          # four scales averaged, both sides rounded to 4 dp


def rows_for(blocks_name: str):
    cand = blocks_name.replace("_blocks_", "_rows_")
    path = os.path.join(R, cand)
    return path if os.path.exists(path) else None


def main() -> int:
    out_path = os.path.join(R, "p3_seed_rows_20261115_v3.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    blocks_files = sorted(f for f in os.listdir(R)
                          if "blocks_" in f and f.endswith(".json") and f != os.path.basename(out_path))
    experiments, seed_rows = [], []
    for bf in blocks_files:
        rf = rows_for(bf)
        if rf is None:
            experiments.append({"blocks_file": bf, "rows_file": None, "status": "no rows file"})
            continue
        blocks = json.load(open(os.path.join(R, bf), encoding="utf-8"))
        rows = json.load(open(rf, encoding="utf-8")).get("rows") or []
        if not rows or "base_alive" not in rows[0]:
            experiments.append({"blocks_file": bf, "rows_file": os.path.basename(rf),
                                "status": "rows carry no two-arm fields"})
            continue
        arm_keys = [k for k in rows[0] if k.endswith("_alive") and k != "base_alive"]
        if len(arm_keys) != 1:
            experiments.append({"blocks_file": bf, "rows_file": os.path.basename(rf),
                                "status": "arms: %s" % (arm_keys or "none")})
            continue
        arm = arm_keys[0]
        fam = rows[0].get("family")
        per = {}
        for r in rows:
            key = (r.get("family", fam), r["block"], r["seed"])
            cell = per.setdefault(key, {"base": [], "p3": []})
            cell["base"].append(r["base_alive"])
            cell["p3"].append(r[arm])
        block_mean = {}
        for (f, blk, seed), v in per.items():
            b = sum(v["base"]) / len(v["base"])
            p = sum(v["p3"]) / len(v["p3"])
            seed_rows.append({"experiment": bf, "family": f, "block": blk, "seed": seed,
                              "n_scales": len(v["base"]),
                              "base_rate": round(b, 4), "p3_rate": round(p, 4),
                              "delta": round(p - b, 4)})
            block_mean.setdefault((f, blk), []).append(p - b)
        # verify: seed-level mean per block must reproduce the stored per-block delta
        has_fam = any("family" in b for b in blocks.get("per_block", []))
        if "variants" in blocks and "per_block" not in blocks:
            devs = []
            for vname, v in blocks["variants"].items():
                stored = {b["block"]: b["delta"] for b in v.get("per_block", [])}
                agg = {}
                for (f, blk), vals in block_mean.items():
                    if f == vname:
                        agg.setdefault(blk, []).extend(vals)
                devs += [abs(sum(x) / len(x) - stored[k]) for k, x in agg.items() if k in stored]
        elif has_fam:
            stored = {(b.get("family") or fam, b["block"]): b["delta"]
                      for b in blocks.get("per_block", [])}
            devs = [abs(sum(v) / len(v) - stored[k]) for k, v in block_mean.items() if k in stored]
        else:
            stored = {b["block"]: b["delta"] for b in blocks.get("per_block", [])}
            merged = {}
            for (f, blk), v in block_mean.items():
                merged.setdefault(blk, []).extend(v)
            devs = [abs(sum(v) / len(v) - stored[k]) for k, v in merged.items() if k in stored]
        experiments.append({"blocks_file": bf, "rows_file": os.path.basename(rf),
                            "family": fam, "arm": arm, "blocks": len(block_mean),
                            "seeds": len(per), "checked_blocks": len(devs),
                            "max_dev": round(max(devs), 6) if devs else None,
                            "status": "ok" if devs and max(devs) <= TOL else "MISMATCH"})
    ok = [e for e in experiments if e.get("status") == "ok"]
    out = {"registry": "docs/526", "seed_rows": seed_rows,
           "experiments": experiments,
           "summary": {"files": len(experiments), "ok": len(ok),
                       "seed_rows": len(seed_rows),
                       "max_dev": max([e["max_dev"] for e in ok], default=None)}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for e in experiments:
        print("%-44s %-24s %s %s" % (e["blocks_file"], e.get("status"), e.get("seeds", ""),
                                     e.get("max_dev", "")))
    print("seed rows %d | ok %d/%d | max dev %s"
          % (len(seed_rows), len(ok), len(experiments), out["summary"]["max_dev"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
