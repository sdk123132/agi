"""docs/460 probe: how much room does "price the 1.0/step you would have paid anyway
into the trip cost" (candidate (2) of docs/459 §5) actually have?

Two questions, both answerable without a new policy:

  Q1 identity  is opportunity-cost pricing the same criterion as docs/393's
               "incremental pricing"?  Algebra says yes:
                   net_inc = gain - d*move_cost
                   net_full = gain - d*step_cost
                   net_inc - net_full = d*(step_cost - move_cost) = d*1.0
               Verified row by row, not assumed.

  Q2 channel   a pricing change can only act on steps whose sign flips, i.e.
               net_inc > 0 >= net_full ("mispriced"). If that population is
               empty, the intervention has no channel at all.

Measured over the WHOLE life (not only the break step of docs/448), with ground
truth, on the same 384 lives / 3 blocks / 32 seeds x 4 scales, same agent config
as docs/448 so the break-step counts can be checked against it (device gate).

output: results/pricing_scope_460_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def options(agent, env, pos, energy, max_energy):
    """ground-truth options at this instant: (nearest, best_net_full, best_net_inc)."""
    near = None
    best_full = None
    best_inc = None
    for eid in list(agent.ents):
        m = agent.ents[eid]
        try:
            true_rem = env.resource_remaining(eid)
        except Exception:
            true_rem = m["rem"]
        if true_rem <= 0:
            continue
        d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
        st = math.ceil(d / agent.stride_plan)
        gain = min(true_rem, agent.meal, max_energy - energy)
        nf = gain - st * agent.step_cost
        ni = gain - st * env.config.move_energy_cost if hasattr(env, "config") else gain - st * 1.5
        if near is None or st < near[0]:
            near = (st, gain, nf, ni)
        if best_full is None or nf > best_full:
            best_full = nf
        if best_inc is None or ni > best_inc:
            best_inc = ni
    return near, best_full, best_inc


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    move_cost = cfg.move_energy_cost
    steps = 0
    last_meal = None
    c = Counter()          # step-level counts on the NEAREST option (docs/448 rule)
    c_best = Counter()     # step-level counts on the BEST-net option (decision rule)
    identity_dev = 0.0
    identity_n = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        near, best_full, best_inc = options(agent, env, pos, energy, cfg.max_energy)
        if near is not None:
            st, gain, nf, ni = near
            identity_n += 1
            identity_dev = max(identity_dev, abs((ni - nf) - st * (agent.step_cost - move_cost)))
            c["with_food"] += 1
            if ni > 0:
                c["inc_pos"] += 1
            if nf > 0:
                c["full_pos"] += 1
            if ni > 0 and nf <= 0:
                c["mispriced"] += 1
        else:
            c["no_food"] += 1
        if best_full is not None:
            c_best["with_food"] += 1
            if best_inc > 0:
                c_best["inc_pos"] += 1
            if best_full > 0:
                c_best["full_pos"] += 1
            if best_inc > 0 and best_full <= 0:
                c_best["mispriced"] += 1
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if a.kind.value == "forage":
            last_meal = steps
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "last_meal": last_meal or 0,
            "near": dict(c), "best": dict(c_best),
            "identity_n": identity_n, "identity_dev": identity_dev}


def main() -> int:
    out_path = ROOT / "results" / "pricing_scope_460_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    def agg(rows_sub, key):
        tot = Counter()
        for r in rows_sub:
            tot.update(r[key])
        return dict(tot)

    dead = [r for r in rows if not r["alive"]]
    alive = [r for r in rows if r["alive"]]
    out = {
        "registry": "docs/460",
        "family": FAMILY,
        "lives": len(rows),
        "seconds": round(time.time() - t0, 1),
        "cost_model": {"step_cost": "agent.step_cost (2.5/step incl. passive)",
                       "move_cost": "cfg.move_energy_cost (1.5/step, move only)",
                       "gap_per_step": 1.0},
        "identity": {"rows_checked": sum(r["identity_n"] for r in rows),
                     "max_abs_dev": max(r["identity_dev"] for r in rows)},
        "step_counts": {"all": agg(rows, "near"), "deaths": agg(dead, "near"),
                        "survivors": agg(alive, "near"),
                        "all_best_net": agg(rows, "best")},
        "lives": {
            "total": len(rows), "deaths": len(dead), "survivors": len(alive),
            "deaths_with_any_mispriced_step": sum(1 for r in dead if r["near"].get("mispriced", 0) > 0),
            "deaths_with_any_mispriced_step_best": sum(1 for r in dead if r["best"].get("mispriced", 0) > 0),
            "all_with_any_mispriced_step": sum(1 for r in rows if r["near"].get("mispriced", 0) > 0),
            "max_mispriced_steps_in_one_life": max([r["near"].get("mispriced", 0) for r in rows] + [0]),
        },
        "rows": rows,
        "note": "near = nearest stocked resource (docs/448 rule); best = max net_full option. "
                "mispriced = net_inc>0>=net_full, i.e. the only steps any "
                "opportunity-cost pricing change can flip.",
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    s = out["step_counts"]["all"]
    print("lives %d | deaths %d | seconds %.1f" % (len(rows), len(dead), out["seconds"]))
    print("identity rows %d max|dev| %.3g" % (out["identity"]["rows_checked"], out["identity"]["max_abs_dev"]))
    print("steps all: %s" % s)
    print("steps deaths: %s" % out["step_counts"]["deaths"])
    print("steps best-net: %s" % out["step_counts"]["all_best_net"])
    print("lives: %s" % out["lives"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
