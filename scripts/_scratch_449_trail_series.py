"""docs/449 probe: after the last meal, does the tank ever make a trip affordable again?

docs/448 measured the break point as a single instant: 61% no food, 36% blocked by a
full tank (cap ~1.5) with food one step away. But cap must grow as energy falls
(-1/step), so the trip should become affordable a few steps later. Does it?

Per trailing step we record:
  cap      = max_energy - energy
  d_steps  = ceil(distance / stride) to nearest known charged resource
  net_full = min(rem, meal, cap) - d*step_cost
  action   = what the agent did

and then ask, per dying life:
  did net_full ever turn positive?
  if yes, what did the agent do in those steps?

output: results/trail_series_20261112.json
"""
from __future__ import annotations

import dataclasses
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
    steps = 0
    last_meal = None
    series = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        cap = cfg.max_energy - energy
        best = None
        for eid, m in agent.ents.items():
            if eid in agent.depleted or m["rem"] <= 0:
                continue
            d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
            st = math.ceil(d / agent.stride_plan)
            if best is None or st < best[0]:
                best = (st, m["rem"])
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if a.kind.value == "forage":
            last_meal = steps
            series = []
            continue
        if last_meal is not None:
            if best is None:
                net, d_steps = None, None
            else:
                d_steps, rem = best
                gain = min(rem, agent.meal, cap)
                net = gain - d_steps * agent.step_cost
            if len(series) < 300:
                series.append({"t": steps, "cap": round(cap, 2),
                               "d": d_steps, "net": None if net is None else round(net, 2),
                               "act": a.kind.value})
    positive = [s for s in series if s["net"] is not None and s["net"] > 0]
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "last_meal": last_meal or 0,
            "trail_len": len(series), "n_positive": len(positive),
            "acts_when_positive": [s["act"] for s in positive][:40],
            "first_positive": positive[0] if positive else None,
            "series": series[:120]}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "trail_series_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    dead = [r for r in rows if not r["alive"]]
    with_pos = [r for r in dead if r["n_positive"] > 0]
    acts = {}
    for r in with_pos:
        for a in r["acts_when_positive"]:
            acts[a] = acts.get(a, 0) + 1
    out = {"registry": "docs/449", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "deaths": len(dead), "deaths_with_positive_step": len(with_pos),
           "act_counts_when_positive": acts,
           "sample_first_positive": [r["first_positive"] for r in with_pos[:3]],
           "rows": rows,
           "note": "net = min(known rem, meal, cap) - d*step_cost, using the agent's own estimate"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("deaths %d | with a positive-net step %d (%.2f)"
          % (len(dead), len(with_pos), len(with_pos) / max(1, len(dead))))
    print("  actions in those steps:", acts)
    for r in with_pos[:2]:
        print("  sample first positive:", r["first_positive"])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
