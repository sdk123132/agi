"""docs/463 probe: where do the survivors' meals come from?

docs/459 搂5 candidate (1), diagnostic form only (no mechanism change, no new arm):
for every meal, log when it happened, how big it was, and how much moving it cost
to get there since the previous meal. Then compare survivors (steps >= 300) with
deaths on the same 384 lives used by docs/447-453 (3 blocks, 32 seeds x 4 scales).

The energy ledger is closed per life:
    intake (sum of gains) - passive (1.0/step) - move (1.5/move step) = final energy - initial
so "where the food came from" and "what it bought" are the same table.

output: results/meal_source_20261113.json  (refuses to overwrite)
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

FAMILY = "sparse_short6"
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    passive = cfg.passive_energy_cost
    move_cost = cfg.move_energy_cost
    steps = 0
    meals = []
    moves = rests = senses = 0
    pending_moves = 0
    e0 = obs.energy
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = obs.energy
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        after = r.observation.energy
        steps += 1
        if kind == "move":
            moves += 1
            pending_moves += 1
        elif kind == "rest":
            rests += 1
        elif kind == "sense":
            senses += 1
        elif kind == "forage":
            gain = after - before + passive
            meals.append({"t": steps, "gain": round(gain, 2),
                          "energy_before": round(before, 1),
                          "cap_before": round(cfg.max_energy - before, 1),
                          "moves_since_prev": pending_moves})
            pending_moves = 0
        obs = r.observation
    intake = sum(m["gain"] for m in meals)
    drain = passive * steps + move_cost * moves
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "e0": round(e0, 1),
            "final_energy": round(obs.energy, 2),
            "n_meals": len(meals), "intake": round(intake, 2),
            "drain": round(drain, 2),
            "ledger_residual": round(intake - drain - (obs.energy - e0), 3),
            "move_steps": moves, "rest_steps": rests, "sense_steps": senses,
            "last_meal": meals[-1]["t"] if meals else 0,
            "meals": meals}


def q(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    i = min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))
    return xs[i]


def summarize(rows, label):
    gains = [m["gain"] for r in rows for m in r["meals"]]
    times = [m["t"] for r in rows for m in r["meals"]]
    return {
        "group": label, "lives": len(rows),
        "steps_median": q([r["steps"] for r in rows], 0.5),
        "meals_per_life_median": q([r["n_meals"] for r in rows], 0.5),
        "meals_per_life_mean": round(sum(r["n_meals"] for r in rows) / len(rows), 2),
        "intake_median": q([r["intake"] for r in rows], 0.5),
        "drain_median": q([r["drain"] for r in rows], 0.5),
        "last_meal_median": q([r["last_meal"] for r in rows], 0.5),
        "gain_per_meal_median": q(gains, 0.5),
        "gain_per_meal_p90": q(gains, 0.9),
        "gain_per_meal_max": max(gains) if gains else None,
        "meal_time_p10": q(times, 0.10),
        "meal_time_median": q(times, 0.5),
        "meal_time_p90": q(times, 0.90),
        "moves_since_prev_median": q([m["moves_since_prev"] for r in rows for m in r["meals"]], 0.5),
        "share_meals_no_move_since_prev": round(
            sum(1 for r in rows for m in r["meals"] if m["moves_since_prev"] == 0) / max(1, len(gains)), 4),
        "move_share_of_steps": round(sum(r["move_steps"] for r in rows) / max(1, sum(r["steps"] for r in rows)), 4),
        "max_ledger_residual": max(abs(r["ledger_residual"]) for r in rows),
    }


def main() -> int:
    out_path = os.path.join(ROOT, "results", "meal_source_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    alive = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    out = {"registry": "docs/463", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "summary": {"survivors": summarize(alive, "survivors"),
                       "deaths": summarize(dead, "deaths")},
           "rows": rows,
           "note": "gain = energy_after - energy_before + passive (a forage step does not move)"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name in ("survivors", "deaths"):
        s = out["summary"][name]
        print("%-9s n=%3d meals/life %.2f (median %s) intake %s drain %s last_meal %s "
              "gain/meal med %s p90 %s moves_since_prev %s no-move %.2f move_share %.3f residual %.3f"
              % (name, s["lives"], s["meals_per_life_mean"], s["meals_per_life_median"],
                 s["intake_median"], s["drain_median"], s["last_meal_median"],
                 s["gain_per_meal_median"], s["gain_per_meal_p90"],
                 s["moves_since_prev_median"], s["share_meals_no_move_since_prev"],
                 s["move_share_of_steps"], s["max_ledger_residual"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
