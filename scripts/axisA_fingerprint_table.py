"""docs/625: build a fingerprint -> rule table on four families, hold one out.

The fingerprint is five quantities the agent can observe at step 20 (density estimate,
visible resources, visible hazards, energy fraction, observed cells), measured under the
value policy so it describes the world rather than the rule.  The table is nearest
neighbour over the four table families; the held-out family gets the neighbour's best
arm.  A shuffled-mapping control asks whether the mapping does any work.

output: results/axisA_fingerprint_table_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import random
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

TRAIN_BAND, TRAIN_BLOCKS = 1343200, 12
TEST_BAND, TEST_BLOCKS = 1345600, 24
SEEDS = 8
TABLE_FAMILIES = ["sparse_mid6", "sparse_short6", "sparse_8", "sparse_short"]
HOLDOUT = "sparse_mid"
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest:0.1": ("nearest", 0.10), "nearest:0.25": ("nearest", 0.25),
        "farthest:0.1": ("farthest", 0.10), "safe": ("safe", 0.0),
        "rate": ("rate", 0.0), "rate_rt": ("rate_rt", 0.0)}
FP_AT = 20
SHUFFLES = 8
T23 = 2.069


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
    fp, steps, meals = None, 0, 0
    while steps < HORIZON and obs.alive:
        if steps == FP_AT:
            fp = [agent.rho_hat(), float(len(obs.visible_resources)),
                  float(len(obs.visible_hazards)),
                  float(obs.energy) / cfg.max_energy, float(len(agent.obs_cells))]
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "meals": meals, "steps": steps, "fp": fp}


def cell(args):
    family, band, b, s = args
    out = {}
    for name, (pick, margin) in ARMS.items():
        out[name] = run(family, band + 100 * b + s, pick, margin)
    return {"family": family, "band": band, "block": b, "seed": s, "arms": out}


def block_means(rows, arm):
    per = {}
    for r in rows:
        per.setdefault(r["block"], []).append(float(r["arms"][arm]["alive"]))
    return {b: sum(v) / len(v) for b, v in per.items()}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    t = T23 if n - 1 == 23 else 2.201
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - t * se, 4), round(m + t * se, 4)],
            "mde": round(t * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_fingerprint_table_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(f, TRAIN_BAND, b, s) for f in TABLE_FAMILIES
             for b in range(TRAIN_BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        train_rows = pool.map(cell, tasks, chunksize=4)
        test_rows = pool.map(cell, [(HOLDOUT, TEST_BAND, b, s)
                                    for b in range(TEST_BLOCKS) for s in range(SEEDS)],
                            chunksize=4)

    fam_fp, fam_best, fam_surv = {}, {}, {}
    for fam in TABLE_FAMILIES:
        rows = [r for r in train_rows if r["family"] == fam]
        fps = [r["arms"]["value"]["fp"] for r in rows if r["arms"]["value"]["fp"]]
        fam_fp[fam] = [sum(c) / len(fps) for c in zip(*fps)] if fps else None
        surv = {a: sum(block_means(rows, a).values()) / len(block_means(rows, a)) for a in ARMS}
        fam_surv[fam] = {a: round(v, 4) for a, v in surv.items()}
        fam_best[fam] = sorted(ARMS, key=lambda a: (-surv[a], list(ARMS).index(a)))[0]

    hold = [r for r in test_rows if r["family"] == HOLDOUT]
    hfps = [r["arms"]["value"]["fp"] for r in hold if r["arms"]["value"]["fp"]]
    hold_fp = [sum(c) / len(hfps) for c in zip(*hfps)] if hfps else None

    feats = list(zip(*([fam_fp[f] for f in TABLE_FAMILIES] + [hold_fp])))
    mu = [sum(c) / len(c) for c in feats]
    sd = [max(1e-9, (sum((x - m) ** 2 for x in c) / (len(c) - 1)) ** 0.5)
          for c, m in zip(feats, mu)]

    def z(v):
        return [(v[i] - mu[i]) / sd[i] for i in range(len(v))]

    zhold = z(hold_fp)
    dist = {f: sum((a - b) ** 2 for a, b in zip(zhold, z(fam_fp[f]))) ** 0.5
            for f in TABLE_FAMILIES}
    nearest = min(dist, key=dist.get)
    pred = fam_best[nearest]

    test_surv = {a: sum(block_means(hold, a).values()) / len(block_means(hold, a)) for a in ARMS}
    best_arm = sorted(ARMS, key=lambda a: (-test_surv[a], list(ARMS).index(a)))[0]
    d_pred_best = stat([block_means(hold, pred)[b] - block_means(hold, best_arm)[b]
                        for b in sorted(block_means(hold, pred))])
    d_pred_value = stat([block_means(hold, pred)[b] - block_means(hold, "value")[b]
                         for b in sorted(block_means(hold, pred))])

    rng = random.Random(625)
    names = list(ARMS)
    shuf = []
    for _ in range(SHUFFLES):
        perm = names[:]
        rng.shuffle(perm)
        mapping = dict(zip(TABLE_FAMILIES, perm))
        p = mapping[nearest]
        d = [block_means(hold, p)[b] - block_means(hold, best_arm)[b]
             for b in sorted(block_means(hold, p))]
        st = stat(d)
        ok = bool(st["ci95"][0] >= -st["mde"])
        shuf.append({"arm": p, "mean": st["mean"], "ci95": st["ci95"],
                     "mde": st["mde"], "pass": ok})
    real_ok = bool(d_pred_best["ci95"][0] >= -d_pred_best["mde"])
    shuf_pass = sum(1 for s in shuf if s["pass"])
    decision = "table_works" if (real_ok and shuf_pass <= 2) else "table_fails"

    out = {"registry": "docs/625", "train_band": TRAIN_BAND, "test_band": TEST_BAND,
           "train_blocks": TRAIN_BLOCKS, "test_blocks": TEST_BLOCKS, "seeds": SEEDS,
           "fingerprint": ["rho_hat", "visible_resources", "visible_hazards",
                           "energy_frac", "obs_cells"],
           "families": {"table": {f: {"fp": [round(x, 4) for x in fam_fp[f]],
                                      "best_arm": fam_best[f], "survival": fam_surv[f]}
                                  for f in TABLE_FAMILIES},
                        "holdout": {"family": HOLDOUT,
                                    "fp": [round(x, 4) for x in hold_fp],
                                    "survival": {a: round(v, 4) for a, v in test_surv.items()},
                                    "best_arm": best_arm}},
           "distances": {f: round(dist[f], 4) for f in TABLE_FAMILIES},
           "nearest": nearest, "predicted_arm": pred,
           "pred_vs_best": d_pred_best, "pred_vs_value": d_pred_value,
           "real_table_pass": real_ok,
           "shuffle": {"draws": shuf, "pass_count": shuf_pass, "of": SHUFFLES},
           "decision": decision,
           "rule": "real pass = CI lower >= -MDE on predicted-minus-best; table works only "
                   "if real passes and shuffled mappings pass <= 2 of 8",
           "seconds": round(time.time() - t0, 1),
           "seed_rows": [{"family": r["family"], "band": r["band"], "block": r["block"],
                          "seed": r["seed"],
                          **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS}}
                         for r in train_rows + test_rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("holdout", HOLDOUT, "fp", [round(x, 3) for x in hold_fp])
    print("distances", {k: round(v, 3) for k, v in dist.items()}, "-> nearest", nearest)
    print("table:", {f: fam_best[f] for f in TABLE_FAMILIES})
    print("predicted", pred, "| best on test band", best_arm)
    print("pred-best %+.4f [%+.4f,%+.4f] mde=%.4f pass=%s"
          % (d_pred_best["mean"], d_pred_best["ci95"][0], d_pred_best["ci95"][1],
             d_pred_best["mde"], real_ok))
    print("pred-value %+.4f [%+.4f,%+.4f]" % (d_pred_value["mean"],
                                              d_pred_value["ci95"][0], d_pred_value["ci95"][1]))
    print("shuffle pass %d/%d" % (shuf_pass, SHUFFLES))
    print("decision:", decision, "| seconds", out["seconds"])
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
