"""docs/644: three selectors, same arms, same two bands - mean, multi-value, tail risk.

On band A each selector picks one arm (S1 best mean survival, S2 best coverage inside the
indifference band around the best mean, S3 best worst-block survival).  On band B the
picked arm is compared, block by block, with band B's own best.  The pre-registered
question is whether S2 or S3 loses less than S1.

output: results/selfloop_selectors_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = [1404400, 1409600, 1410900, 1412200, 1416300, 1417600,
         1418900, 1420200, 1423000, 1430700, 1434000, 1438500]
BLOCKS, SEEDS = 12, 8
FAMILIES = ["sparse_mid6", "sparse_short6", "sparse_8", "sparse_short",
            "sparse_mid", "sense_long"]
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest:0.1": ("nearest", 0.10), "nearest:0.25": ("nearest", 0.25),
        "farthest:0.1": ("farthest", 0.10), "safe": ("safe", 0.0),
        "rate": ("rate", 0.0), "rate_rt": ("rate_rt", 0.0)}
T11 = 2.201


def run(family, seed, pick, margin):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), len(agent.obs_cells)


def cell(args):
    fam, band, b, s = args
    out = {}
    for k, (p, m) in ARMS.items():
        out[k] = run(fam, band + 100 * b + s, p, m)
    return {"family": fam, "band": band, "block": b, "seed": s, "arms": out}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T11 * se, 4), round(m + T11 * se, 4)],
            "mde": round(T11 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_selectors_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = []
    for i, fam in enumerate(FAMILIES):
        for band in (BANDS[2 * i], BANDS[2 * i + 1]):
            for b in range(BLOCKS):
                for s in range(SEEDS):
                    tasks.append((fam, band, b, s))
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=4)

    out = {"registry": "docs/644", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": list(ARMS), "lives": len(rows) * len(ARMS), "families": {}, "seconds": None}
    wins = {"S2": 0, "S3": 0, "S2_bad": 0, "S3_bad": 0}
    for i, fam in enumerate(FAMILIES):
        a_band, b_band = BANDS[2 * i], BANDS[2 * i + 1]
        frows = [r for r in rows if r["family"] == fam]

        def bm(band, arm, key=0):
            per = {}
            for r in frows:
                if r["band"] == band:
                    per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
            return {b: sum(v) / len(v) for b, v in per.items()}

        surv_a = {a: bm(a_band, a, 0) for a in ARMS}
        cov_a = {a: bm(a_band, a, 1) for a in ARMS}
        surv_b = {a: bm(b_band, a, 0) for a in ARMS}
        mean_a = {a: sum(surv_a[a].values()) / len(surv_a[a]) for a in ARMS}
        mean_b = {a: sum(surv_b[a].values()) / len(surv_b[a]) for a in ARMS}
        vals = [x for a in ARMS for x in surv_a[a].values()]
        sd_pool = (sum((x - sum(vals) / len(vals)) ** 2 for x in vals) / (len(vals) - 1)) ** 0.5
        mde_a = T11 * sd_pool / BLOCKS ** 0.5

        best_a = max(ARMS, key=lambda a: (mean_a[a], -list(ARMS).index(a)))
        band_arms = [a for a in ARMS if mean_a[a] >= mean_a[best_a] - mde_a]
        s2 = max(band_arms, key=lambda a: (sum(cov_a[a].values()) / len(cov_a[a]),
                                           -list(ARMS).index(a)))
        s3 = max(ARMS, key=lambda a: (min(surv_a[a].values()), mean_a[a]))
        best_b = max(ARMS, key=lambda a: mean_b[a])
        s1 = best_a
        blocks = sorted(surv_b[best_b])
        reg = {"S1": [surv_b[s1][k] - surv_b[best_b][k] for k in blocks],
               "S2": [surv_b[s2][k] - surv_b[best_b][k] for k in blocks],
               "S3": [surv_b[s3][k] - surv_b[best_b][k] for k in blocks]}
        d_s2 = stat([x - y for x, y in zip(reg["S2"], reg["S1"])])
        d_s3 = stat([x - y for x, y in zip(reg["S3"], reg["S1"])])
        entry = {"bands": [a_band, b_band], "best_a": s1, "best_b": best_b,
                 "s2_pick": s2, "s3_pick": s3, "mde_a": round(mde_a, 4),
                 "regret": {k: round(sum(v) / len(v), 4) for k, v in reg.items()},
                 "dS2": d_s2, "dS3": d_s3,
                 "S2_better": bool(d_s2["mean"] >= d_s2["mde"] and d_s2["mean"] > 0),
                 "S3_better": bool(d_s3["mean"] >= d_s3["mde"] and d_s3["mean"] > 0),
                 "S2_worse": bool(d_s2["mean"] <= -d_s2["mde"]),
                 "S3_worse": bool(d_s3["mean"] <= -d_s3["mde"])}
        wins["S2"] += int(entry["S2_better"])
        wins["S3"] += int(entry["S3_better"])
        wins["S2_bad"] += int(entry["S2_worse"])
        wins["S3_bad"] += int(entry["S3_worse"])
        out["families"][fam] = entry
    out["wins"] = wins
    out["decision"] = ("multivalue_valuable" if wins["S2"] >= 4 else
                       "tail_valuable" if wins["S3"] >= 4 else
                       "indistinguishable" if not (wins["S2_bad"] >= 4 or wins["S3_bad"] >= 4)
                       else "one_selector_worse")
    out["rule"] = "a selector wins if regret(S1)-regret(X) >= MDE in >=4 of 6 families"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "band": r["band"], "block": r["block"],
                         "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a][0] for a in ARMS},
                         **{"cov_" + a: r["arms"][a][1] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s A=%-11s B=%-11s S2=%-11s S3=%-11s regret %s"
              % (fam, e["best_a"], e["best_b"], e["s2_pick"], e["s3_pick"], e["regret"]))
        print("   S2-S1 %+.4f [%+.4f,%+.4f] mde %.4f | S3-S1 %+.4f [%+.4f,%+.4f] mde %.4f"
              % (e["dS2"]["mean"], e["dS2"]["ci95"][0], e["dS2"]["ci95"][1], e["dS2"]["mde"],
                 e["dS3"]["mean"], e["dS3"]["ci95"][0], e["dS3"]["ci95"][1], e["dS3"]["mde"]))
    print("wins", wins, "->", out["decision"], "|", out["seconds"], "s")
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
