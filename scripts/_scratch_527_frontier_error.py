"""docs/527: how wrong is the frontier value? (predicted energy vs energy actually gained)

The line's crack: P3 spends budget on frontier sweeps, and its value is
    value = new_cells * rho_hat * meal - steps * step_cost
docs/491/492 showed this value barely predicts whether a meal follows. This measures the
size of the error: per frontier decision, the predicted value against the energy actually
gained within K steps, in four families that span the grid.

Arm: p3 only (that is the arm whose decision uses the value). 12 blocks x 16 seeds x
4 scales = 768 paired lives per family; four families.

output: results/frontier_error_20261115.json  (refuses to overwrite)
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

FAMILIES = {
    "sparse_short6": (1055000, "r6.0 / 6x100"),
    "sparse_mid6": (1056200, "r6.0 / 12x50"),
    "sense_long": (1057400, "r6.0 / 24x25"),
    "sparse_short": (1058600, "r2.5 / 6x100"),
}
N, SCALES, K = 16, [0.6, 0.8, 1.0, 1.2], 10
BLOCKS = 12


def life(args):
    family, blk, seed, scale = args
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    passive = cfg.passive_energy_cost

    def hook(new_cells, steps, d, agent, energy):
        v = new_cells * agent.rho_hat()
        hook.last.append(round(v * agent.meal - steps * agent.step_cost, 3))
        return v

    hook.last = []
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
        hook.last = []
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        gained = max(0.0, r.observation.energy - before_e + (passive if kind == "forage" else 0.0))
        obs = r.observation
        steps += 1
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev_front:
            pred = max(hook.last) if hook.last else None
            for _ in range(cur - prev_front):
                events.append({"t": steps, "pred": pred, "realized": 0.0})
            prev_front = cur
        if kind == "forage" and gained > 0:
            for e in events:
                if steps - e["t"] <= K:
                    e["realized"] += gained
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "events": events, "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_error_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, base + 100 * b, base + 100 * b + i, sc)
             for fam, (base, _) in FAMILIES.items()
             for b in range(BLOCKS) for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/527", "window": K, "blocks": BLOCKS, "lives": len(rows),
           "seconds": round(time.time() - t0, 1), "families": {}, "rows": rows}
    for fam, (_, label) in FAMILIES.items():
        ev = [e for r in rows if r["family"] == fam for e in r["events"] if e["pred"] is not None]
        n = len(ev)
        if not n:
            out["families"][fam] = {"label": label, "n": 0}
            continue
        mp = sum(e["pred"] for e in ev) / n
        mr = sum(e["realized"] for e in ev) / n
        hit = [e for e in ev if e["realized"] > 0]
        # 10-step windows overlap, so this is descriptive, not a clean expectation
        out["families"][fam] = {
            "label": label, "n": n,
            "pred_mean": round(mp, 3), "realized_mean": round(mr, 3),
            "ratio_pred_over_realized": round(mp / mr, 2) if mr > 0 else None,
            "share_realized_positive": round(len(hit) / n, 3),
            "realized_mean_when_positive": round(sum(e["realized"] for e in hit) / len(hit), 3)
            if hit else None}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d events per family" % len(rows))
    for fam, v in out["families"].items():
        print("%-14s %-16s n=%6d pred %7.2f realized %7.2f ratio %s | positive %.2f"
              % (fam, v.get("label"), v["n"], v.get("pred_mean", 0), v.get("realized_mean", 0),
                 v.get("ratio_pred_over_realized"), v.get("share_realized_positive", 0)))
    print("seconds %.1f" % out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
