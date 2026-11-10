"""docs/690: what does the mined combination actually change in sparse_8?

Two arms, twenty-four blocks, four recorded quantities per life.  Direction first, then a
block-level mediation share for whichever mediator actually moves.

output: results/axisA_combo_mediator_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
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

FAMILY, BAND, BLOCKS, SEEDS = "sparse_8", 1554600, 24, 8
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
T23 = 2.069


def play(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos = obs.position
    steps = meals = 0
    dist = 0.0
    e_min = obs.energy
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        newpos = r.observation.position
        dist += math.hypot(newpos[0] - pos[0], newpos[1] - pos[1])
        pos = newpos
        obs = r.observation
        steps += 1
        e_min = min(e_min, obs.energy)
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "coverage": len(agent.obs_cells),
            "dist": round(dist, 2), "min_energy": round(e_min, 2), "meals": meals}


def cell(args):
    b, s = args
    return {"block": b, "seed": s,
            "arms": {k: play(BAND + 100 * b + s, v) for k, v in ARMS.items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0)}


def ols(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return my, 0.0
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - k * mx, k


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_combo_mediator_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    blocks = sorted({r["block"] for r in rows})

    def bm(arm, key):
        per = {}
        for r in rows:
            per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
        return [sum(per[b]) / len(per[b]) for b in blocks]

    out = {"registry": "docs/690", "family": FAMILY, "band": BAND, "blocks": BLOCKS,
           "seeds": SEEDS, "survival": {a: round(sum(bm(a, "alive")) / len(blocks), 4)
                                        for a in ARMS}, "mediators": {}}
    d_surv = [x - y for x, y in zip(bm("cand", "alive"), bm("base", "alive"))]
    T = sum(d_surv) / len(d_surv)
    out["total_effect"] = round(T, 4)
    found = []
    for key in ("coverage", "dist", "min_energy", "meals"):
        dm = [x - y for x, y in zip(bm("cand", key), bm("base", key))]
        st = stat(dm)
        a, k = ols(dm, d_surv)
        share = (1 - a / T) if abs(T) > 1e-9 else None
        ok = bool(st["ci95"][0] > 0 and share is not None and share >= 0.5)
        if ok:
            found.append(key)
        out["mediators"][key] = {"delta": st,
                                 "share": None if share is None else round(share, 3),
                                 "pass": ok,
                                 "means": {x: round(sum(bm(x, key)) / len(blocks), 2)
                                           for x in ARMS}}
    out["found"] = found
    out["decision"] = "mechanism_" + ",".join(found) if found else "no_mediator_moves"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"block": r["block"], "seed": r["seed"],
                         **{k + "_" + a: r["arms"][a][k] for a in ARMS
                            for k in ("alive", "coverage", "dist", "min_energy", "meals")}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("survival", out["survival"], "| total effect %+.3f" % T)
    for key, e in out["mediators"].items():
        d = e["delta"]
        print("  %-10s %+8.2f [%+8.2f,%+8.2f] mde %7.2f share %s %s"
              % (key, d["mean"], d["ci95"][0], d["ci95"][1], d["mde"], e["share"],
                 "PASS" if e["pass"] else ""))
    print("decision", out["decision"], "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
