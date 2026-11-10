"""docs/633: what does it cost to carry last world's best arm into the next world?

Six families, two fresh bands each, eight frozen arms.  The arm that wins on band A is
applied to band B and compared, per block, with the arm that wins on band B.  If the
loss stays inside the judgeable gate for at least five of six families, remembering a
single arm is a defensible minimum; if not, not even that survives a world change.

output: results/selfloop_transfer_cost_20261118.json  (refuses to overwrite)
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

BANDS = [1367800, 1369100, 1370400, 1371700, 1373000, 1374300,
         1375600, 1376900, 1379800, 1381500, 1383900, 1386300]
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
    return int(steps >= HORIZON)


def cell(args):
    family, band, b, s = args
    return {"family": family, "band": band, "block": b, "seed": s,
            "alive": {k: run(family, band + 100 * b + s, p, m)
                      for k, (p, m) in ARMS.items()}}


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
    out_path = os.path.join(ROOT, "results", "selfloop_transfer_cost_20261118.json")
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

    out = {"registry": "docs/633", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": list(ARMS), "lives": len(rows) * len(ARMS), "families": {},
           "seconds": None}
    ok = 0
    for i, fam in enumerate(FAMILIES):
        a_band, b_band = BANDS[2 * i], BANDS[2 * i + 1]
        frows = [r for r in rows if r["family"] == fam]

        def bm(band, arm):
            per = {}
            for r in frows:
                if r["band"] == band:
                    per.setdefault(r["block"], []).append(float(r["alive"][arm]))
            return {b: sum(v) / len(v) for b, v in per.items()}

        a = {arm: bm(a_band, arm) for arm in ARMS}
        b = {arm: bm(b_band, arm) for arm in ARMS}
        best_a = max(ARMS, key=lambda x: sum(a[x].values()) / len(a[x]))
        best_b = max(ARMS, key=lambda x: sum(b[x].values()) / len(b[x]))
        blocks = sorted(b[best_b])
        regret = [b[best_a][k] - b[best_b][k] for k in blocks]
        st = stat(regret)
        inside = abs(st["mean"]) <= st["mde"]
        ok += int(inside)
        out["families"][fam] = {
            "bands": [a_band, b_band], "best_a": best_a, "best_b": best_b,
            "surv_a": {x: round(sum(a[x].values()) / len(a[x]), 4) for x in ARMS},
            "surv_b": {x: round(sum(b[x].values()) / len(b[x]), 4) for x in ARMS},
            "regret": st, "inside_mde": bool(inside)}
    out["families_inside"] = ok
    out["decision"] = "transferable" if ok >= 5 else "refuted"
    out["rule"] = "|regret| <= MDE on band B for at least 5 of 6 families"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "band": r["band"], "block": r["block"],
                         "seed": r["seed"],
                         **{"alive_" + a: r["alive"][a] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s A=%-11s B=%-11s regret %+.4f [%+.4f,%+.4f] mde=%.4f inside=%s"
              % (fam, e["best_a"], e["best_b"], e["regret"]["mean"], e["regret"]["ci95"][0],
                 e["regret"]["ci95"][1], e["regret"]["mde"], e["inside_mde"]))
    print("inside %d/6 -> %s | seconds %s" % (ok, out["decision"], out["seconds"]))
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
