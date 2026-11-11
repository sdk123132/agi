"""docs/779: does the counterfactual model choose better, or only predict better?

docs/764 and 776 established a per-life Brier advantage.  A lower Brier is not usefulness: the
question here is whether the fitted SCM, used to pick an arm per life, produces better realised
survival than always playing the control.  This device makes that observable rather than
counterfactual: every life was run under both arms with the same block and seed, so the chosen
arm's outcome exists.

Design from docs/779: fit on 2160000-2185000 (the pair where the Brier gain was largest), decide
on 2190000-2215000, tie goes to the control, block-paired gains with CR1 over bands, and a
within-block shuffle as the null.

output: results/causal_scm_policy_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_policy_run.py [--smoke]
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS, SPECS, fit_spec, stack  # noqa: E402
from scripts.causal_scm_brier_run import (SRC, TGT, design_arrays, run_jobs,  # noqa: E402
                                          sign_p)
from viability_agi.causal.gates import cluster_robust_mean  # noqa: E402

FIT = [2160000 + 5000 * i for i in range(6)]
TEST = [2190000 + 5000 * i for i in range(6)]
PERM_ITERS = 1000


def pick_arm(scm, keep) -> np.ndarray:
    """1 where the counterfactual prefers the candidate arm; ties fall to the control."""
    d = design_arrays(keep, SRC)
    p0 = scm.counterfactual(d, 0.0)["Y"]
    p1 = scm.counterfactual(d, 1.0)["Y"]
    return (p1 > p0).astype(int)


def block_stats(rows, scm) -> dict:
    per_block = {}
    picks = []
    for band in TEST:
        for blk in range(BLOCKS):
            keep = [r for r in rows if r["band"] == band and r["block"] == blk
                    and r["arms"][SRC]["last"]]
            if not keep:
                continue
            pick = pick_arm(scm, keep)
            y0 = np.asarray([float(r["arms"]["cells"]["alive"]) for r in keep])
            y1 = np.asarray([float(r["arms"]["cand"]["alive"]) for r in keep])
            chosen = np.where(pick == 1, y1, y0)
            per_block[(band, blk)] = {"gain": float((chosen - y0).mean()),
                                      "oracle": float((np.maximum(y0, y1) - y0).mean()),
                                      "pick_rate": float(pick.mean()),
                                      "y0": y0, "y1": y1, "pick": pick}
            picks.append(pick.mean())
    return {"blocks": per_block, "pick_rate": float(np.mean(picks)) if picks else None}


def summarise(per_block: dict, key: str) -> dict:
    clusters = {}
    for (band, blk), v in per_block.items():
        clusters.setdefault(band, []).append(v[key])
    cr = cluster_robust_mean(clusters)
    vals = [v[key] for v in per_block.values()]
    pos = sum(1 for x in vals if x > 0)
    return {"mean": cr["mean"], "ci95": cr["ci95"], "mde": cr["mde"], "g": cr["g"],
            "n": cr["n"], "blocks_positive": pos, "blocks": len(vals),
            "sign_p": round(sign_p(pos, len(vals)), 4)}


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    if smoke:
        BLOCKS = 4
        out_path = os.path.join(ROOT, "logs", "smoke_scm_policy.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_policy_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, b, s) for band in FIT + TEST
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    d_fit = stack([r for r in rows if r["band"] in FIT], None)

    res = {"registry": "docs/779", "fit_bands": FIT, "test_bands": TEST,
           "blocks": BLOCKS, "seeds": SEEDS, "tie_rule": "control",
           "policies": {}, "seconds_data": round(time.time() - t0, 1)}

    stats = {}
    for name in ("plain", "inter"):
        scm, _ = fit_spec(d_fit, SPECS[name])
        st = block_stats(rows, scm)
        stats[name] = st
        res["policies"][name] = {"pick_rate": round(st["pick_rate"], 4),
                                 "gain": summarise(st["blocks"], "gain"),
                                 "oracle": summarise(st["blocks"], "oracle")}

    # head to head on the same lives
    diff_clusters = {}
    diff_vals = []
    for (band, blk), v in stats["inter"]["blocks"].items():
        other = stats["plain"]["blocks"].get((band, blk))
        if other is None:
            continue
        d = v["gain"] - other["gain"]
        diff_clusters.setdefault(band, []).append(d)
        diff_vals.append(d)
    cr = cluster_robust_mean(diff_clusters)
    pos = sum(1 for x in diff_vals if x > 0)
    head = {"mean": cr["mean"], "ci95": cr["ci95"], "mde": cr["mde"], "g": cr["g"],
            "n": cr["n"], "blocks_positive": pos, "blocks": len(diff_vals),
            "sign_p": round(sign_p(pos, len(diff_vals)), 4)}
    res["head_to_head"] = head

    # null: shuffle the candidate-arm outcome within each block, keep the choices fixed
    rng = np.random.default_rng(0)
    null = []
    for _ in range(PERM_ITERS):
        acc = []
        for (band, blk), v in stats["inter"]["blocks"].items():
            y1 = rng.permutation(v["y1"])
            chosen = np.where(v["pick"] == 1, y1, v["y0"])
            acc.append(float((chosen - v["y0"]).mean()))
        null.append(float(np.mean(acc)))
    null = np.asarray(null)
    gain_mean = res["policies"]["inter"]["gain"]["mean"]
    res["perm"] = {"p": round(float((np.abs(null) >= abs(gain_mean)).mean()), 4),
                   "p95_abs": round(float(np.percentile(np.abs(null), 95)), 6)}

    def clears(d: dict) -> bool:
        return bool(d["mean"] is not None and d["mde"] is not None and d["mean"] >= d["mde"]
                    and d["ci95"][0] is not None and d["ci95"][0] > 0
                    and d["sign_p"] < 0.05 and d["blocks_positive"] * 2 > d["blocks"])

    d1, d2 = clears(res["policies"]["inter"]["gain"]), clears(head)
    if d1 and d2:
        word = "decision_value_confirmed"
    elif d1:
        word = "decision_value_over_baseline_only"
    elif res["policies"]["inter"]["gain"]["mde"] is not None and \
            abs(res["policies"]["inter"]["gain"]["mean"]) < \
            res["policies"]["inter"]["gain"]["mde"]:
        word = "no_decision_value"
    else:
        word = "decision_undecidable"
    res["verdict"] = {"word": word, "D1_vs_baseline": d1, "D2_inter_beats_plain": d2,
                      "predicted": "D1 true, D2 false -> decision_value_over_baseline_only",
                      "prediction_holds": bool(word == "decision_value_over_baseline_only"
                                               and 0.005 <= (gain_mean or 0) <= 0.05)}
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    g = res["policies"]["inter"]["gain"]
    o = res["policies"]["inter"]["oracle"]
    print("lives %d | blocks %d" % (len(rows) * 2, BLOCKS))
    print("inter  gain %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d sign p %.4f | pick rate %.3f"
          % (g["mean"], g["ci95"][0], g["ci95"][1], g["mde"], g["blocks_positive"],
             g["blocks"], g["sign_p"], res["policies"]["inter"]["pick_rate"]))
    print("plain  gain %+.6f | head-to-head %+.6f [%+.6f,%+.6f] mde %.6f"
          % (res["policies"]["plain"]["gain"]["mean"], head["mean"], head["ci95"][0],
             head["ci95"][1], head["mde"]))
    print("oracle gain %+.6f | perm p %.3f" % (o["mean"], res["perm"]["p"]))
    print("verdict", word, "| D1", d1, "D2", d2)
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
