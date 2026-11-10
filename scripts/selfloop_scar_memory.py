"""docs/629: memory as scars - count the falls on band A, veto those arms on band B.

No averages are stored: for each family and arm the memory is the number of blocks on
band A where that arm's survival fell at least 0.10 below the best arm's survival in
the same block.  An arm with three or more such blocks is vetoed.  The test asks whether
the veto set predicts band B's bottom three arms better than the 3/8 base rate.

output: results/selfloop_scar_memory_20261118.json  (refuses to overwrite)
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

BAND_A, BAND_B = 1236000, 1238300
BLOCKS, SEEDS = 12, 8
FAMILIES = ["sparse_short6", "sparse_mid6", "sparse_8", "sparse_short",
            "sparse_mid", "sense_long"]
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest:0.1": ("nearest", 0.10), "nearest:0.25": ("nearest", 0.25),
        "farthest:0.1": ("farthest", 0.10), "safe": ("safe", 0.0),
        "rate": ("rate", 0.0), "rate_rt": ("rate_rt", 0.0)}
FALL = 0.10
VETO = 3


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
    steps = meals = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return int(steps >= HORIZON), meals, steps


def cell(args):
    family, band, b, s = args
    return {"family": family, "band": band, "block": b, "seed": s,
            "arms": {k: run(family, band + 100 * b + s, p, m)
                     for k, (p, m) in ARMS.items()}}


def block_mean(rows, band, arm):
    per = {}
    for r in rows:
        if r["band"] != band:
            continue
        per.setdefault(r["block"], []).append(float(r["arms"][arm][0]))
    return {b: sum(v) / len(v) for b, v in per.items()}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_scar_memory_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(f, band, b, s) for f in FAMILIES for band in (BAND_A, BAND_B)
             for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=4)

    out = {"registry": "docs/629", "band_a": BAND_A, "band_b": BAND_B,
           "blocks": BLOCKS, "seeds": SEEDS, "arms": list(ARMS),
           "fall_margin": FALL, "veto_at": VETO, "lives": len(rows) * len(ARMS),
           "families": {}, "seconds": None}
    num = den = 0
    nonempty = []
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        a = {arm: block_mean(frows, BAND_A, arm) for arm in ARMS}
        b = {arm: block_mean(frows, BAND_B, arm) for arm in ARMS}
        best_a = max(ARMS, key=lambda x: sum(a[x].values()) / len(a[x]))
        scar = {arm: sum(1 for k in a[arm] if a[arm][k] <= a[best_a][k] - FALL)
                for arm in ARMS}
        veto = [arm for arm in ARMS if scar[arm] >= VETO]
        bottom3 = sorted(ARMS, key=lambda x: sum(b[x].values()) / len(b[x]))[:3]
        hits = [arm for arm in veto if arm in bottom3]
        num += len(hits)
        den += len(veto)
        if veto:
            nonempty.append(fam)
        # secondary: pick the best acquisition among non-vetoed on band A
        def acq(arm):
            m = sum(r["arms"][arm][1] for r in frows if r["band"] == BAND_A)
            s = sum(r["arms"][arm][2] for r in frows if r["band"] == BAND_A)
            return 100.0 * m / max(1, s)
        pool_arms = [x for x in ARMS if x not in veto] or list(ARMS)
        pick = max(pool_arms, key=acq)
        best_b = min(ARMS, key=lambda x: sum(b[x].values()) / len(b[x]))
        surv = {arm: round(sum(b[arm].values()) / len(b[arm]), 4) for arm in ARMS}
        out["families"][fam] = {
            "best_a": best_a, "scar": scar, "veto": veto, "bottom3_b": bottom3,
            "hits": hits, "pick": pick,
            "pick_minus_best_b": round(surv[pick] - surv[best_b], 4),
            "pick_minus_value": round(surv[pick] - surv["value"], 4),
            "survival_b": surv}
    hit_rate = (num / den) if den else None
    out.update({"hit_numerator": num, "hit_denominator": den,
                "hit_rate": None if hit_rate is None else round(hit_rate, 4),
                "base_rate": round(3 / 8, 4),
                "families_with_veto": nonempty,
                "decision": ("memory_works" if (hit_rate is not None and hit_rate >= 0.6
                                                and len(nonempty) >= 3) else "refuted"),
                "rule": "pooled hit >= 0.6 and >= 3 families with a non-empty veto",
                "seconds": round(time.time() - t0, 1),
                "seed_rows": [{"family": r["family"], "band": r["band"], "block": r["block"],
                               "seed": r["seed"],
                               **{"alive_" + a: r["arms"][a][0] for a in ARMS},
                               **{"meals_" + a: r["arms"][a][1] for a in ARMS}}
                              for r in rows]})
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s bestA=%-11s veto=%-28s bottom3B=%-28s hits=%s pick=%s d_best=%+.3f"
              % (fam, e["best_a"], ",".join(e["veto"]) or "-",
                 ",".join(e["bottom3_b"]), ",".join(e["hits"]) or "-",
                 e["pick"], e["pick_minus_best_b"]))
    print("hit %d/%d = %s (base %.3f) | families with veto %d"
          % (num, den, out["hit_rate"], out["base_rate"], len(nonempty)))
    print("decision:", out["decision"], "| seconds", out["seconds"])
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
