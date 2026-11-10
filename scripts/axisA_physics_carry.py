"""docs/654: take the physics away, then carry an estimate of it.

The environment always runs on the true config.  The agent is built on a copy whose only
difference is the step cost it believes in: exact (A), half (B), carried from a measured
life (C), or 1.5x (D).  If the belief matters, both errors should cost survival and the
carried estimate should sit with the truth.

output: results/axisA_physics_carry_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import copy
import dataclasses
import json
import os
import statistics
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

BAND, BLOCKS, SEEDS = 1495400, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"A": 1.0, "B": 0.5, "C": None, "D": 1.5}   # None = carried (measured)
T23 = 2.069


def scaled_cfg(cfg, target_cost):
    base = cfg.passive_energy_cost + cfg.move_energy_cost
    s = target_cost / base
    return dataclasses.replace(cfg, passive_energy_cost=cfg.passive_energy_cost * s,
                               move_energy_cost=cfg.move_energy_cost * s)


def play(family, seed, target_cost):
    """One life.  target_cost=None means use the true config."""
    cfg_true = transfer_world(family, seed)
    cfg_agent = cfg_true if target_cost is None else scaled_cfg(cfg_true, target_cost)
    agent = CuriosityAgent(cfg_agent, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    steps, meals, gain = 0, 0, 0.0
    deltas = {"move": [], "rest": []}
    while steps < HORIZON and obs.alive:
        e0 = obs.energy
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        d = e0 - r.observation.energy
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if g <= 0 and d > 0:
            key = "move" if a.kind.value == "move" else ("rest" if a.kind.value == "rest" else None)
            if key:
                deltas[key].append(d)
        if g > 0:
            meals += 1
            gain += g
        obs = r.observation
        steps += 1
    return {"alive": int(steps >= HORIZON), "steps": steps, "meals": meals,
            "deltas": deltas}


def measure(family, seed):
    """A move step is charged passive+move, a rest step only passive, so the move delta
    already is the full step cost.  Summing the two double-counts passive (bug in the
    first run of this round, corrected here)."""
    out = play(family, seed, None)
    passive = statistics.median(out["deltas"]["rest"]) if out["deltas"]["rest"] else None
    move = statistics.median(out["deltas"]["move"]) if out["deltas"]["move"] else None
    return {"passive_hat": passive, "move_hat": move,
            "cost_hat": move if move is not None else (2 * passive if passive else None)}


def cell(args):
    fam, b, s, costs = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, costs[k]) for k in ARMS}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_physics_carry_b_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    measured = {f: measure(f, BAND + 999) for f in FAMILIES}
    true_cost = {f: (lambda c: c.passive_energy_cost + c.move_energy_cost)(
        transfer_world(f, BAND)) for f in FAMILIES}
    costs = {}
    for f in FAMILIES:
        ch = measured[f]["cost_hat"] or true_cost[f]
        costs[f] = {"A": true_cost[f], "B": true_cost[f] * 0.5, "C": ch, "D": true_cost[f] * 1.5}

    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s, costs[f]) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)

    out = {"registry": "docs/654", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "true_cost": true_cost, "measured": measured, "arm_costs": costs,
           "families": {}, "lives": len(rows) * len(ARMS), "seconds": None}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm, key="alive"):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        entry = {"survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
                 "meals": {a: round(sum(bm(a, "meals")) / len(blocks), 1) for a in ARMS},
                 "costs": costs[fam],
                 "CB": stat([x - y for x, y in zip(bm("C"), bm("B"))]),
                 "CD": stat([x - y for x, y in zip(bm("C"), bm("D"))]),
                 "AC": stat([x - y for x, y in zip(bm("A"), bm("C"))]),
                 "AB": stat([x - y for x, y in zip(bm("A"), bm("B"))])}
        entry["C_beats_B"] = entry["CB"]["ci95"][0] > 0
        entry["C_beats_D"] = entry["CD"]["ci95"][0] > 0
        entry["physics_matters"] = bool(entry["C_beats_B"] and entry["C_beats_D"])
        out["families"][fam] = entry
    wins = sum(1 for f in FAMILIES if out["families"][f]["physics_matters"])
    out["families_physics_matters"] = wins
    out["decision"] = ("physics_matters" if wins >= 2 else
                       "single_sided" if any(out["families"][f]["C_beats_B"]
                                             or out["families"][f]["C_beats_D"] for f in FAMILIES)
                       else "insensitive")
    out["rule"] = "C beats both B (half cost) and D (1.5x) with CI lower > 0 in >=2 of 3 families"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"meals_" + a: r["arms"][a]["meals"] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("true cost", true_cost)
    print("measured", {f: m["cost_hat"] for f, m in measured.items()})
    for fam, e in out["families"].items():
        print("%-13s surv %s" % (fam, e["survival"]))
        print("   C-B %+.3f [%+.3f,%+.3f] | C-D %+.3f [%+.3f,%+.3f] | A-C %+.3f -> %s"
              % (e["CB"]["mean"], e["CB"]["ci95"][0], e["CB"]["ci95"][1],
                 e["CD"]["mean"], e["CD"]["ci95"][0], e["CD"]["ci95"][1],
                 e["AC"]["mean"], "matters" if e["physics_matters"] else "no"))
    print("decision", out["decision"], "|", out["seconds"], "s")
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
