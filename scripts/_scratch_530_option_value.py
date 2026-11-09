"""docs/530: is the frontier value really over-estimated, or just discounted differently?

docs/527 measured realised energy within 10 steps (~12-15) against a predicted 28-55 and
called it a 2-4x over-estimate. docs/529 then showed that calibrating to that immediate
payoff destroys the policy. The obvious reconciliation: a sweep also buys DISCOVERY, whose
payoff arrives later.

This measures, per frontier decision, the realised energy at 10 / 50 / 100 steps and how
many NEW resources were discovered afterwards. If the long-horizon payoff approaches the
predicted value, then "over-estimate" was a horizon error, not a bias.

Arm: p3 only. 4 families x 12 blocks x 16 seeds x 4 scales.

output: results/frontier_option_20261115.json  (refuses to overwrite)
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

FAMILIES = {"sparse_short6": 1068100, "sparse_mid6": 1069300,
            "sense_long": 1070500, "sparse_short": 1071700}
N, SCALES = 16, [0.6, 0.8, 1.0, 1.2]
BLOCKS, WINDOWS = 12, (10, 50, 100)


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
    known = set()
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
        new_disc = [e for e in agent.ents if e not in known]
        known.update(new_disc)
        cur = agent.census.get("plan_frontier", 0)
        if cur > prev_front:
            pred = max(rec) if rec else None
            for _ in range(cur - prev_front):
                events.append({"t": steps, "pred": pred, "gains": {w: 0.0 for w in WINDOWS},
                               "disc": 0})
            prev_front = cur
        if events:
            for e in events:
                if gained > 0 and steps - e["t"] <= max(WINDOWS):
                    for w in WINDOWS:
                        if steps - e["t"] <= w:
                            e["gains"][w] += gained
                e["disc"] += len(new_disc)
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "events": events, "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_option_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, base + 100 * b, base + 100 * b + i, sc)
             for fam, base in FAMILIES.items()
             for b in range(BLOCKS) for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    out = {"registry": "docs/530", "windows": list(WINDOWS), "families": {},
           "lives": len(rows), "seconds": round(time.time() - t0, 1)}
    for fam in FAMILIES:
        ev = [e for r in rows if r["family"] == fam for e in r["events"] if e["pred"] is not None]
        n = len(ev)
        if not n:
            out["families"][fam] = {"n": 0}
            continue
        d = {"n": n, "pred_mean": round(sum(e["pred"] for e in ev) / n, 2)}
        for w in WINDOWS:
            d["realized_%d" % w] = round(sum(e["gains"][w] for e in ev) / n, 2)
            d["ratio_%d" % w] = round(d["pred_mean"] / d["realized_%d" % w], 2) \
                if d["realized_%d" % w] else None
        d["disc_mean"] = round(sum(e["disc"] for e in ev) / n, 3)
        out["families"][fam] = d
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d seconds %.1f" % (len(rows), out["seconds"]))
    for fam, d in out["families"].items():
        print("%-14s n=%6d pred %6.2f | realized 10/50/100: %6.2f %6.2f %6.2f | ratio %s/%s/%s | disc %.3f"
              % (fam, d["n"], d["pred_mean"], d["realized_10"], d["realized_50"],
                 d["realized_100"], d["ratio_10"], d["ratio_50"], d["ratio_100"], d["disc_mean"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
