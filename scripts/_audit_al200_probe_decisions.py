"""AL199b: at each decision, what are the two currencies actually being compared?

Wraps CuriosityAgent._harvest_chain (read-only: it is already called once per
decision) to capture chain_value, and records the agent's own plan decision
(plan_frontier / plan_chain census delta) plus the opened segment's promised
value. No engine edit.
"""
from __future__ import annotations

import dataclasses
import json
import os
import statistics as st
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
_orig = CuriosityAgent._harvest_chain


def _wrapped(self, pos, energy):
    out = _orig(self, pos, energy)
    self._al199_chain = out[0]
    self._al199_chain_first = out[1] is not None
    return out


CuriosityAgent._harvest_chain = _wrapped


def run(family, seed, scale=1.0):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=True,
                           frontier_value_w=tuple(WEIGHTS["families"][family]["weights"]))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    decisions = []
    steps = 0
    while steps < HORIZON and obs.alive:
        before = (agent.census.get("plan_frontier", 0), agent.census.get("plan_chain", 0))
        a = agent.act(obs)
        after = (agent.census.get("plan_frontier", 0), agent.census.get("plan_chain", 0))
        picked = "front" if after[0] > before[0] else ("chain" if after[1] > before[1] else "none")
        kind = str(getattr(getattr(a, "kind", None), "value", getattr(a, "kind", None)))
        decisions.append(dict(t=steps, chain=agent._al199_chain, has_chain=agent._al199_chain_first,
                              picked=picked, kind=kind,
                              promised=agent.seg_promised if agent.seg_type else None,
                              seg=agent.seg_type))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return dict(family=family, seed=seed, steps=steps, alive=int(steps >= HORIZON),
                passive=cfg.passive_energy_cost, decisions=decisions)


def main():
    fams = ["sparse_short6", "sparse_mid6", "sense_long"]
    seeds = [1082500 + i for i in range(4)]
    rows = []
    for fam in fams:
        for s in seeds:
            r = run(fam, s)
            rows.append(r)
            print(fam, s, "steps", r["steps"], flush=True)
    out = os.path.join(ROOT, "algo_lab", "results", "al200_probe_decisions.json")
    json.dump(rows, open(out, "w"))
    print("written", out)


if __name__ == "__main__":
    main()
