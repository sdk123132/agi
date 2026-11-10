"""docs/732: turn the pooled estimate into a reporting rule, with the numbers behind it.

Reads the stored band results for the sparse_8 rule, redoes the DerSimonian-Laird pooling,
adds the heterogeneity statistics that a reader needs (Q, I^2, tau), and back-solves how many
more bands of typical size would be needed before a smaller effect could be resolved.

output: results/axisA_report_spec_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.causal.gates import random_effects  # noqa: E402

SRC = os.path.join(ROOT, "results", "axisA_six_bands_20261119_b.json")
OUT = os.path.join(ROOT, "results", "axisA_report_spec_20261119.json")


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    rows = []
    for b in d["bands"]:
        ci = b.get("ci95")
        se = None if not ci or ci[0] is None else (ci[1] - ci[0]) / (2 * 2.069)
        rows.append({"band": b["band"], "blocks": b["blocks"], "mean": b["mean"],
                     "ci95": ci, "se": None if se is None else round(se, 6)})

    used = [r for r in rows if r["se"] is not None]
    ro = random_effects([r["mean"] for r in used], [r["se"] for r in used])
    q = ro["q"]
    i2 = max(0.0, (q - (len(used) - 1)) / q) if q > 0 else 0.0
    typical_se = sum(r["se"] for r in used) / len(used)
    typical_blocks = sum(r["blocks"] for r in used) / len(used)

    # how many bands of typical size (tau carried as estimated) are needed for a target
    # half-width, solving 1/sqrt(k * 1/(se^2+tau2)) = target
    def bands_needed(target_half_width: float) -> int:
        t2 = ro["tau2"] or 0.0
        per = 1.0 / (typical_se ** 2 + t2)
        return int(math.ceil(1.0 / (per * (target_half_width / 1.96) ** 2)))

    out = {"registry": "docs/732", "source": os.path.basename(SRC),
           "bands": rows,
           "bands_used": len(used),
           "bands_dropped_no_interval": [r["band"] for r in rows if r["se"] is None],
           "pooled": {"estimate": ro["pooled"], "ci95": ro["ci95"], "se": ro["se"],
                      "tau": ro["tau"], "tau2": ro["tau2"], "q": q, "i2": round(i2, 4),
                      "k": ro["k"]},
           "typical_band": {"se": round(typical_se, 6),
                            "blocks": round(typical_blocks, 1)},
           "bands_needed_for_half_width": {
               "0.05": bands_needed(0.05), "0.03": bands_needed(0.03),
               "0.02": bands_needed(0.02)},
           "naive_mean_of_six": round(sum(r["mean"] for r in rows) / len(rows), 4),
           "spread": round(max(r["mean"] for r in rows) - min(r["mean"] for r in rows), 4),
           "rule": ["report the pooled estimate with its interval",
                    "report tau and k next to it",
                    "a band without an interval cannot enter the pool and must be listed",
                    "never quote a mean of band points without an interval"]}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("band %d (%2d blocks) %+.4f se %s" % (r["band"], r["blocks"], r["mean"],
                                                    r["se"]))
    p = out["pooled"]
    print("pooled over k=%d: %+.4f [%+.4f,%+.4f]  tau %.4f  I2 %.3f  Q %.3f"
          % (p["k"], p["estimate"], p["ci95"][0], p["ci95"][1], p["tau"], p["i2"], p["q"]))
    print("naive mean of six %+.4f | spread %+.4f | typical band se %.4f"
          % (out["naive_mean_of_six"], out["spread"], out["typical_band"]["se"]))
    print("bands needed for half-width 0.05/0.03/0.02:",
          out["bands_needed_for_half_width"])
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
