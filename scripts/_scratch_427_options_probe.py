"""docs/427 probe: is the FEASIBLE SET (options) a leading indicator of survival?

For every step of every life we record, from the agent's own state:
  options  = number of known resources that are affordable right now, i.e.
             rem > 0 and min(rem, meal, cap) * trust - steps * step_cost > 0
  energy, known_alive (rem > 0 at all), action kind, and whether the step rested.

Then we ask descriptive questions only - no arm, no effect size, no verdict:
  Q1 how often is options 0?
  Q2 after the FIRST options==0 step, how long until death?
  Q3 does early (t<=100) mean options separate survivors from the rest?
  Q4 how often does the agent rest while options >= 1 (options present, unused)?

output: results/options_probe_20261111.json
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

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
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
    opts_series, zero_first, rest_with_options = [], None, 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        opts = 0
        known = 0
        for eid, m in agent.ents.items():
            if eid in agent.depleted or m["rem"] <= 0:
                continue
            known += 1
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            st = math.ceil(d / agent.stride_plan)
            gain = min(agent._rem_of(m), agent.meal, cfg.max_energy - energy) * agent._trust(eid)
            if gain - st * agent.step_cost > 0:
                opts += 1
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        opts_series.append(opts)
        if opts == 0 and zero_first is None:
            zero_first = steps
        if opts >= 1 and a.kind.value == "rest":
            rest_with_options += 1
    alive = int(steps >= HORIZON)
    early = opts_series[:100]
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps, "alive": alive,
            "zero_steps": sum(1 for o in opts_series if o == 0),
            "zero_first": zero_first if zero_first is not None else 0,
            "rest_with_options": rest_with_options,
            "early_mean_options": (sum(early) / len(early)) if early else 0.0}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "options_probe_20261111.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    tot_steps = sum(r["steps"] for r in rows)
    zero = sum(r["zero_steps"] for r in rows)
    unused = sum(r["rest_with_options"] for r in rows)

    def bucket(m):
        return "high" if m >= 1.0 else "low"

    agg = {}
    for name in ("high", "low"):
        g = [r for r in rows if bucket(r["early_mean_options"]) == name]
        agg[name] = {"n": len(g), "alive": sum(r["alive"] for r in g) / len(g) if g else None,
                     "steps": sum(r["steps"] for r in g) / len(g) if g else None}

    gap = [r["steps"] - r["zero_first"] for r in rows if r["zero_first"] > 0]
    out = {"registry": "docs/427", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "share_zero_option_steps": zero / max(1, tot_steps),
           "rest_with_options_steps": unused,
           "rest_with_options_share": unused / max(1, tot_steps),
           "lives_with_no_options_at_all": sum(1 for r in rows if r["zero_steps"] == r["steps"]),
           "median_steps_from_first_zero_to_death": sorted(gap)[len(gap) // 2] if gap else None,
           "early_options_buckets": agg,
           "rows": rows,
           "note": "condition for every share: all steps of 384 lives, sparse_short6, blocks 949220/300/400"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | zero-option steps %.3f | rest-with-options steps %d (%.3f)"
          % (len(rows), out["share_zero_option_steps"], unused, out["rest_with_options_share"]))
    print("lives that NEVER had an option: %d/%d" % (out["lives_with_no_options_at_all"], len(rows)))
    print("median steps from first zero-option step to death: %s"
          % out["median_steps_from_first_zero_to_death"])
    for k, v in agg.items():
        print("  early options %s: n=%d alive %.3f steps %.1f" % (k, v["n"], v["alive"], v["steps"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
