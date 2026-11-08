"""docs/466 pre-check: split the "never arrived" deaths into "did not know" and
"knew but did not go".

docs/465: in the worst spawn bucket 69% of deaths never got within interaction range
(inter = 1.0, stride = 1.0) of any stocked resource. Two different failures look the
same from the outside:

  A  unknown      truth says the trip is worth it, the agent's own map has nothing
                  stocked there  -> perception / exploration problem
  B  known_quiet  the agent knows a stocked resource and the trip is worth it, yet
                  it does not go -> decision problem (docs/457 forced exactly this
                  population and got -10.5pp)

Only B is an "arrival" problem; A is a "knowledge" problem. Their sizes decide whether
an arrival-rate experiment has a channel at all.

Window: from the first meal to death (the branch's starvation window, docs/447).
Worth it, in truth or in belief: gain > step_cost * d, gain = min(rem, meal, cap).

output: results/arrival_channel_20261113.json  (refuses to overwrite)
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
    stride = max(1e-9, agent.stride_plan)
    pos0 = obs.position
    n10 = sum(1 for r in cfg.resources
              if env.resource_remaining(r.entity_id) > 0
              and math.ceil(math.hypot(r.x - pos0[0], r.y - pos0[1]) / stride) <= 10)
    steps = 0
    last_meal = None
    a_steps = b_steps = 0
    first_a = first_b = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        if last_meal is not None:
            # truth
            best_true = None
            for r in cfg.resources:
                rem = env.resource_remaining(r.entity_id)
                if rem <= 0:
                    continue
                d = math.ceil(math.hypot(r.x - pos[0], r.y - pos[1]) / stride)
                gain = min(rem, agent.meal, cfg.max_energy - energy)
                net = gain - d * agent.step_cost
                if best_true is None or net > best_true[1]:
                    best_true = (d, net)
            # belief
            best_known = None
            for eid, m in agent.ents.items():
                if eid in agent.depleted or m["rem"] <= 0:
                    continue
                if agent.t < m.get("cool", 0):
                    continue
                d = math.ceil(math.hypot(m["x"] - pos[0], m["y"] - pos[1]) / stride)
                gain = min(m["rem"], agent.meal, cfg.max_energy - energy)
                net = gain * agent._trust(eid) - d * agent.step_cost
                if best_known is None or net > best_known[1]:
                    best_known = (d, net)
            worth_true = best_true is not None and best_true[1] > 0
            worth_known = best_known is not None and best_known[1] > 0
            if worth_true and not worth_known:
                a_steps += 1
                if first_a is None:
                    first_a = steps + 1
            elif worth_true and worth_known:
                b_steps += 1
                if first_b is None:
                    first_b = steps + 1
        a = agent.act(obs)
        kind = a.kind.value
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if kind == "forage":
            last_meal = steps
            a_steps = b_steps = 0
            first_a = first_b = None
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "n10": n10,
            "last_meal": last_meal or 0,
            "starvation_len": max(0, steps - (last_meal or 0)),
            "a_steps": a_steps, "b_steps": b_steps,
            "first_a": first_a, "first_b": first_b}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "arrival_channel_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    dead = [r for r in rows if not r["alive"]]
    worst = [r for r in dead if r["n10"] == 0]

    def summary(g, label):
        n = len(g)
        with_a = sum(1 for r in g if r["a_steps"] > 0)
        with_b = sum(1 for r in g if r["b_steps"] > 0)
        both = sum(1 for r in g if r["a_steps"] > 0 and r["b_steps"] > 0)
        only_a = sum(1 for r in g if r["a_steps"] > 0 and r["b_steps"] == 0)
        only_b = sum(1 for r in g if r["a_steps"] == 0 and r["b_steps"] > 0)
        neither = sum(1 for r in g if r["a_steps"] == 0 and r["b_steps"] == 0)
        return {"group": label, "n": n,
                "any_A_unknown": with_a, "share_A": round(with_a / n, 3),
                "any_B_known": with_b, "share_B": round(with_b / n, 3),
                "only_A": only_a, "only_B": only_b, "both": both, "neither": neither,
                "a_steps_total": sum(r["a_steps"] for r in g),
                "b_steps_total": sum(r["b_steps"] for r in g)}

    out = {"registry": "docs/466", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "deaths_all": summary(dead, "deaths (all)"),
           "deaths_worst": summary(worst, "deaths (n10=0)"),
           "dose": {"deaths": len(dead), "worst": len(worst), "total_lives": len(rows)},
           "rows": rows,
           "note": "A = worth it in truth, not worth it in the agent's own map; "
                   "B = worth it in both. Window = after the last meal."}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k in ("deaths_all", "deaths_worst"):
        s = out[k]
        print("%-14s n=%3d | anyA %3d (%.2f) anyB %3d (%.2f) | onlyA %3d onlyB %3d both %3d neither %3d"
              % (s["group"], s["n"], s["any_A_unknown"], s["share_A"],
                 s["any_B_known"], s["share_B"], s["only_A"], s["only_B"],
                 s["both"], s["neither"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
