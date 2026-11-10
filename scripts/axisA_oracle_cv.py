"""docs/678: de-bias the oracle gap with a split-half cross.

Half the blocks choose the arm, the other half evaluates it, then the halves swap.  The
average is a selection gain that does not pay the winner's curse, so it sits below the
hindsight oracle and above what any fixed arm can claim.

output: results/axisA_oracle_cv_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "selfloop_selectors_20261118.json")
ADOPTED = {"sparse_mid6": "cells", "sparse_short6": "cells", "sparse_8": "cells",
           "sparse_short": "cells", "sparse_mid": "nearest:0.1"}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_oracle_cv_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    data = json.load(open(SRC, encoding="utf-8"))
    rows = data["seed_rows"]
    fams = [f for f in ADOPTED if any(r["family"] == f for r in rows)]
    out = {"registry": "docs/678", "source": os.path.basename(SRC), "families": {}}
    fam_gaps = []
    for fam in fams:
        fr = [r for r in rows if r["family"] == fam]
        bands = sorted({r["band"] for r in fr})
        per_band, gaps = {}, []
        for band in bands:
            br = [r for r in fr if r["band"] == band]
            blocks = sorted({r["block"] for r in br})
            arms = [k[6:] for k in br[0] if k.startswith("alive_")]
            mean = {}
            for arm in arms:
                per_block = {}
                for r in br:
                    per_block.setdefault(r["block"], []).append(float(r["alive_" + arm]))
                mean[arm] = {b: sum(v) / len(v) for b, v in per_block.items()}
            half_a, half_b = blocks[:len(blocks) // 2], blocks[len(blocks) // 2:]

            def sel_gap(sel_half, eval_half):
                tot = {a: sum(mean[a][b] for b in sel_half) / len(sel_half) for a in arms}
                pick = max(tot, key=tot.get)
                ev = sum(mean[pick][b] for b in eval_half) / len(eval_half)
                base = sum(mean[ADOPTED[fam]][b] for b in eval_half) / len(eval_half)
                return ev - base, pick

            g_ab, p_ab = sel_gap(half_a, half_b)
            g_ba, p_ba = sel_gap(half_b, half_a)
            g = (g_ab + g_ba) / 2
            gaps.append(g)
            per_band[band] = {"gap_cv": round(g, 4), "pick_ab": p_ab, "pick_ba": p_ba,
                              "gap_ab": round(g_ab, 4), "gap_ba": round(g_ba, 4)}
        fg = sum(gaps) / len(gaps)
        fam_gaps.append(fg)
        out["families"][fam] = {"adopted_arm": ADOPTED[fam], "per_band": per_band,
                                "mean_gap_cv": round(fg, 4)}
    out["mean_gap_cv"] = round(sum(fam_gaps) / len(fam_gaps), 4)
    hi = [f for f in fams if out["families"][f]["mean_gap_cv"] >= 0.10]
    lo = [f for f in fams if out["families"][f]["mean_gap_cv"] <= 0.05]
    out["families_ge_010"] = hi
    out["families_le_005"] = lo
    out["decision"] = ("headroom" if len(hi) >= 3 else "world_ceiling" if len(lo) >= 3
                       else "unjudgeable")
    out["rule"] = ">=3 of 5 families with mean gap_cv >= 0.10 -> headroom; <= 0.05 -> ceiling"
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        bands = " ".join("%d: %+.3f" % (b, v["gap_cv"]) for b, v in e["per_band"].items())
        print("%-14s %-11s | %s | mean %+.3f" % (fam, e["adopted_arm"], bands, e["mean_gap_cv"]))
    print("overall %+.3f | >=0.10: %d | <=0.05: %d -> %s"
          % (out["mean_gap_cv"], len(hi), len(lo), out["decision"]))
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
