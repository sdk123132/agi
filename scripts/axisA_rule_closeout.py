"""docs/704: assemble the closed-out evidence table for the sparse_8 rule from stored JSON.

No new runs.  Every number in the closeout document is pulled here from the result files
that produced it, so the document cites a JSON instead of transcribing values by hand.

output: results/axisA_rule_closeout_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
OUT = os.path.join(R, "axisA_rule_closeout_20261119.json")


def load(name):
    with open(os.path.join(R, name), encoding="utf-8") as f:
        return json.load(f)


def ci(s):
    c = s.get("ci95")
    return [c[0], c[1]] if c else [None, None]


def row(claim, source, s, extra=None):
    d = {"claim": claim, "source": source, "n_blocks": s.get("n"),
         "estimate": s.get("mean"), "ci95": ci(s), "mde": s.get("mde")}
    if extra:
        d.update(extra)
    lo, hi = d["ci95"]
    d["excludes_zero"] = bool(lo is not None and (lo > 0 or hi < 0))
    return d


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2

    bands = load("axisA_six_bands_20261119_b.json")
    dec = load("axisA_causal_decomp_20261119.json")
    pur = load("axisA_band_vs_pure_20261119.json")
    far = load("axisA_farthest_band_20261119.json")
    death = load("axisA_death_side_20261119_b.json")
    neigh = load("axisA_neighbors_20261119.json")

    rows = [
        row("rule reproduces across six bands (mean over bands)",
            "docs/693", {"n": len(bands["bands"]),
                         "mean": round(sum(b["mean"] for b in bands["bands"])
                                       / len(bands["bands"]), 4),
                         "ci95": None, "mde": None},
            {"bands": [{"band": b["band"], "blocks": b["blocks"], "mean": b["mean"]}
                       for b in bands["bands"]],
             "positive_bands": sum(1 for b in bands["bands"] if b["mean"] > 0),
             "decision": bands.get("outcome") or bands.get("decision")}),
        row("selector carries the effect (pick main, 2x2)", "docs/697",
            dec["cells"]["pick_main"]),
        row("horizon alone is null (horizon main, 2x2)", "docs/697",
            dec["cells"]["horizon_main"]),
        row("interaction not resolved", "docs/697", dec["cells"]["interaction"]),
        row("value floor is necessary (band minus pure nearest)", "docs/701",
            pur["band_minus_pure"]),
        row("plain nearest is not better than cells (pure minus base)", "docs/701",
            pur["pure_minus_base"]),
        row("shortness is necessary (near while far is in the same band)", "docs/703",
            far["near_minus_far"]),
        row("far end of the band is worse than no band (far minus base)", "docs/703",
            far["far_minus_base"]),
        row("deaths farther than 3 steps from food (share difference)", "docs/699",
            death["died_far_share"]["delta"],
            {"shares": {"base": death["died_far_share"]["base"],
                        "cand": death["died_far_share"]["cand"]}}),
        row("energy at death", "docs/699", death["energy_at_death"]["delta"]),
        row("walking per meal (block ratio)", "docs/699",
            death["dist_per_meal_block"]["delta"],
            {"ratios": {"base": death["dist_per_meal_block"]["base"],
                        "cand": death["dist_per_meal_block"]["cand"]}}),
    ]

    fams = neigh["families"]
    rows.append({"claim": "same rule on five neighbouring sparse families",
                 "source": "docs/695", "n_blocks": neigh["blocks"],
                 "estimate": round(sum(v["delta"]["mean"] for v in fams.values())
                                   / len(fams), 4),
                 "ci95": [None, None], "mde": None, "excludes_zero": False,
                 "per_family": {k: {"mean": v["delta"]["mean"],
                                    "ci95": v["delta"]["ci95"], "pass": v["pass"]}
                                for k, v in fams.items()},
                 "decision": neigh.get("decision") or neigh.get("outcome")})

    v17 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v17.json"),
                         encoding="utf-8"))
    entry = v17["per_family"]["sparse_8"]

    out = {"registry": "docs/704", "family": "sparse_8", "rows": rows,
           "config": {"file": "configs/policy_axisA_v17.json",
                      "keys": {k: entry.get(k) for k in
                               ("frontier_pick", "pick_margin", "frontier_horizon_mult")},
                      "combo_status": entry.get("combo_status")},
           "rule": "set a quality floor (vmax - margin*max(1,|vmax|)) then take the "
                   "fewest steps inside it"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        lo, hi = r["ci95"]
        band = ("[%+.4f,%+.4f]" % (lo, hi)) if lo is not None else "-"
        est = "%+.4f" % r["estimate"] if r["estimate"] is not None else "-"
        print("%-58s %-9s %s %s %s" % (r["claim"][:58], r["source"], est, band,
                                       "sig" if r["excludes_zero"] else ""))
    print("config keys", out["config"]["keys"])
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
