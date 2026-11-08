"""docs/430: the options probe again, with ground truth alongside belief.

AL137/F213: the first version counted a resource as an option when
    min(agent._rem_of(m), meal, cap) * agent._trust(eid) - steps*step_cost > 0
i.e. using the ESTIMATED remaining charge and the LEARNED trust. Both are beliefs.
So options==0 mixed three cases - nothing reachable, trust too low, remaining
under-estimated - and could not support "the option never exists".

This version records both, per step:
    belief_options  as above
    oracle_options  min(env.resource_remaining(id), meal, cap) - steps*step_cost > 0
The gap between the two shares is the part of the absence that the belief creates.

output: results/options_probe_oracle_20261111.json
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
    steps = belief_zero = oracle_zero = belief_pos = oracle_pos = 0
    both_zero = belief_only = oracle_only = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos, energy = obs.position, obs.energy
        cap = cfg.max_energy - energy
        b = o = 0
        for eid, m in agent.ents.items():
            if eid in agent.depleted:
                continue
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            st = math.ceil(d / agent.stride_plan)
            if m["rem"] > 0:
                gb = min(agent._rem_of(m), agent.meal, cap) * agent._trust(eid)
                if gb - st * agent.step_cost > 0:
                    b += 1
            try:
                true_rem = env.resource_remaining(eid)
            except Exception:
                true_rem = m["rem"]
            if true_rem > 0:
                go = min(true_rem, agent.meal, cap)
                if go - st * agent.step_cost > 0:
                    o += 1
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if b == 0:
            belief_zero += 1
        else:
            belief_pos += 1
        if o == 0:
            oracle_zero += 1
        else:
            oracle_pos += 1
        if b == 0 and o == 0:
            both_zero += 1
        elif b == 0:
            belief_only += 1
        elif o == 0:
            oracle_only += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "belief_zero": belief_zero,
            "oracle_zero": oracle_zero, "both_zero": both_zero,
            "belief_only": belief_only, "oracle_only": oracle_only}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "options_probe_oracle_20261111.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    tot = sum(r["steps"] for r in rows)
    agg = {k: sum(r[k] for r in rows) for k in
           ("belief_zero", "oracle_zero", "both_zero", "belief_only", "oracle_only")}
    out = {"registry": "docs/430", "family": FAMILY, "lives": len(rows),
           "steps": tot, "seconds": round(time.time() - t0, 1),
           "share_belief_zero": agg["belief_zero"] / tot,
           "share_oracle_zero": agg["oracle_zero"] / tot,
           "share_both_zero": agg["both_zero"] / tot,
           "share_belief_only_zero": agg["belief_only"] / tot,
           "share_oracle_only_zero": agg["oracle_only"] / tot,
           "rows": rows,
           "note": "belief = agent's estimate*trust; oracle = env.resource_remaining, trust 1"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("lives %d steps %d" % (len(rows), tot))
    print("  belief says no option: %.3f" % out["share_belief_zero"])
    print("  oracle says no option:%.3f" % out["share_oracle_zero"])
    print("  both zero:              %.3f" % out["share_both_zero"])
    print("  belief-only zero:       %.3f  <- absence created by the belief"
          % out["share_belief_only_zero"])
    print("  oracle-only zero:       %.3f" % out["share_oracle_only_zero"])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
