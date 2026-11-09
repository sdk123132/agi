"""docs/531: what horizon is the frontier value implicitly tuned to?

docs/530 showed the prediction sits between the 10-step and 50-step realised payoff. This
locates the crossing point: for windows 5..120 step 5, the horizon h* where mean realised
intake equals the predicted value. If h* is the same for every family, the valuation has a
fixed implicit horizon, and families whose payoff arrives later are structurally over-valued
(the gradient in one number).

Arm p3 only; 4 families x 12 blocks x 16 seeds x 4 scales.

output: results/frontier_horizon_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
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

FAMILIES = {"sparse_short6": 1071800, "sparse_mid6": 1073000,
            "sense_long": 1074200, "sparse_short": 1075400}
N, SCALES = 16, [0.6, 0.8, 1.0, 1.2]
BLOCKS = 12
WINDOWS = list(range(5, 121, 5))


def life(args):
    family, blk, seed, scale = args
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    passive = cfg.passive_energy_cost
    rec = []

    def hook(new_cells, steps, d, agent, energy):
        v = new_cells * agent.rho_hat()
        rec.append(round(v * agent.meal - steps * agent.step_cost, 3))
        return v

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=True,
                           frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    prev_front = 0
    events = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before_e = obs.energy
        rec.clear()
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        gained = max(0.0, r.observation.energy - before_e + (passive if kind == "forage" else 0.0))
        obs = r.observation
        steps += 1
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev_front:
            pred = max(rec) if rec else None
            for _ in range(cur - prev_front):
                events.append({"t": steps, "pred": pred, "g": []})
            prev_front = cur
        if gained > 0:
            for e in events:
                if steps - e["t"] <= max(WINDOWS):
                    e["g"].append((steps - e["t"], gained))
    # cumulative per window
    out = []
    for e in events:
        if e["pred"] is None:
            continue
        cum = {}
        for w in WINDOWS:
            cum[w] = sum(g for dt, g in e["g"] if dt <= w)
        out.append({"pred": e["pred"], "cum": cum})
    return {"family": family, "events": out}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_horizon_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, base + 100 * b, base + 100 * b + i, sc)
             for fam, base in FAMILIES.items()
             for b in range(BLOCKS) for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/531", "windows": WINDOWS, "families": {},
           "lives": len(rows), "seconds": round(time.time() - t0, 1)}
    for fam in FAMILIES:
        ev = [e for r in rows if r["family"] == fam for e in r["events"]]
        n = len(ev)
        pred = sum(e["pred"] for e in ev) / n
        curve = {w: round(sum(e["cum"][w] for e in ev) / n, 2) for w in WINDOWS}
        # first window where the realised curve reaches the prediction
        h_star = None
        for w in WINDOWS:
            if curve[w] >= pred:
                h_star = w
                break
        out["families"][fam] = {"n": n, "pred": round(pred, 2), "curve": curve,
                                "h_star": h_star}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d seconds %.1f" % (len(rows), out["seconds"]))
    for fam, d in out["families"].items():
        print("%-14s pred %6.2f | curve@5..120 %s | h* = %s"
              % (fam, d["pred"], ",".join("%.1f" % d["curve"][w] for w in WINDOWS[:8]),
                 d["h_star"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
