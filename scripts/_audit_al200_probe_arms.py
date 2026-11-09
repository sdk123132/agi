"""AL199 probe: does the frozen fitted value make the frontier win *always*?

Read-only instrumentation. No engine edits: the engine already keeps a census
(`plan_chain`/`plan_frontier`) and the promised value of the open segment
(`seg_type`/`seg_promised`), which is exactly (value_learn, chain_value).

Runs the three docs/535 arms on new-band blocks and reports, per arm/family:
  - survival steps
  - plan decisions and the frontier share
  - median promised value for frontier segments vs chain segments (the two scales)
"""
from __future__ import annotations

import dataclasses
import json
import os
import statistics
import sys

ROOT = r"C:\Users\MR\Desktop\论文\11_具身自学习AGI"
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

WEIGHTS = json.load(open(os.path.join(ROOT, "results", "learned_value_weights_20261115.json")))
ARMS = ("base", "v1", "v_learn")


def run(family, arm, seed, scale):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, plan_full_lo=(arm != "base"))
    if arm == "v_learn":
        kw["frontier_value_w"] = tuple(WEIGHTS["families"][family]["weights"])
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    segs = []          # (type, promised, t_open)
    last = None
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        if agent.seg_type is not None:
            key = (agent.seg_type, agent.seg_start)
            if key != last:
                segs.append((agent.seg_type, float(agent.seg_promised), agent.seg_start))
                last = key
        elif last is not None:
            last = None
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    c = dict(agent.census)
    front = [p for k, p, _ in segs if k == "frontier"]
    chain = [p for k, p, _ in segs if k == "chain"]
    nplan = c.get("plan_frontier", 0) + c.get("plan_chain", 0)
    return dict(family=family, arm=arm, seed=seed, scale=scale, steps=steps,
                plan_frontier=c.get("plan_frontier", 0), plan_chain=c.get("plan_chain", 0),
                plan_decisions=nplan,
                plan_front_share=(c.get("plan_frontier", 0) / nplan) if nplan else None,
                target_frontier=c.get("target_frontier", 0),
                target_chain=c.get("target_chain", 0),
                n_front_seg=len(front), n_chain_seg=len(chain),
                med_front_value=statistics.median(front) if front else None,
                med_chain_value=statistics.median(chain) if chain else None,
                max_front_value=max(front) if front else None,
                max_chain_value=max(chain) if chain else None)


def main():
    fams = ["sparse_short6", "sparse_mid6", "sense_long"]
    seeds = [1082500 + i for i in range(4)]
    rows = []
    for fam in fams:
        for s in seeds:
            for arm in ARMS:
                rows.append(run(fam, arm, s, 1.0))
                print(json.dumps(rows[-1]), flush=True)
    out = os.path.join(ROOT, "algo_lab", "results", "al200_probe_arms.json")
    json.dump(rows, open(out, "w"), indent=1)
    print("written", out)


if __name__ == "__main__":
    main()
