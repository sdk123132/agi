"""docs/676: is the ceiling the world's or the policy class's?

Reads the eight-arm, twelve-block data already on disk (docs/644-645) and compares the arm
each family actually adopted with the per-block oracle (the best of the eight arms in
hindsight).  A small gap means the world is exhausted at this action space; a large one
means the deficit sits in what the engine can express.

output: results/axisA_oracle_gap_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "selfloop_selectors_20261118.json")
ADOPTED = {"sparse_mid6": "cells", "sparse_short6": "cells", "sparse_8": "cells",
           "sparse_short": "cells", "sparse_mid": "nearest:0.1"}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_oracle_gap_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    data = json.load(open(SRC, encoding="utf-8"))
    rows = data["seed_rows"]
    fams = [f for f in ADOPTED if any(r["family"] == f for r in rows)]
    out = {"registry": "docs/676", "source": os.path.basename(SRC), "families": {}}
    gaps = []
    for fam in fams:
        fr = [r for r in rows if r["family"] == fam]
        bands = sorted({r["band"] for r in fr})
        per_band = {}
        for band in bands:
            br = [r for r in fr if r["band"] == band]
            blocks = sorted({r["block"] for r in br})
            adopted_vals, oracle_vals, best_other = [], [], []
            for b in blocks:
                cells = [r for r in br if r["block"] == b]
                arms = [k[6:] for k in cells[0] if k.startswith("alive_")]
                means = {arm: sum(float(r["alive_" + arm]) for r in cells) / len(cells)
                         for arm in arms}
                adopted_vals.append(means[ADOPTED[fam]])
                oracle_vals.append(max(means.values()))
                others = {k: v for k, v in means.items() if k != ADOPTED[fam]}
                top_other = max(others, key=others.get)
                best_other.append((top_other, others[top_other]))
            n = len(blocks)
            per_band[band] = {
                "adopted": round(sum(adopted_vals) / n, 4),
                "oracle": round(sum(oracle_vals) / n, 4),
                "gap": round(sum(o - a for o, a in zip(oracle_vals, adopted_vals)) / n, 4)}
        g = sum(v["gap"] for v in per_band.values()) / len(per_band)
        gaps.append(g)
        out["families"][fam] = {"adopted_arm": ADOPTED[fam], "per_band": per_band,
                                "mean_gap": round(g, 4)}
    out["mean_gap_over_families"] = round(sum(gaps) / len(gaps), 4)
    out["decision"] = ("world_ceiling" if out["mean_gap_over_families"] <= 0.05 else
                       "policy_class_ceiling" if out["mean_gap_over_families"] >= 0.15 else
                       "unjudgeable")
    out["rule"] = "mean oracle-minus-adopted gap across families: <=0.05 world ceiling, "
    out["rule"] = out["rule"] + ">=0.15 policy-class ceiling, else unjudgeable"
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        bands = " ".join("%d: a%.3f o%.3f g%+.3f" % (b, v["adopted"], v["oracle"], v["gap"])
                         for b, v in e["per_band"].items())
        print("%-14s %-11s | %s | mean gap %+.3f"
              % (fam, e["adopted_arm"], bands, e["mean_gap"]))
    print("mean gap across families %+.3f -> %s"
          % (out["mean_gap_over_families"], out["decision"]))
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
