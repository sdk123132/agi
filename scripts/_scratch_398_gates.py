"""docs/398 gates G2/G4 on the M arm (3-block replay, 768 lives).

G2: action-stream divergence between paired C and M lives, conditional on the
    M life firing at least once (F168 fix).
G4: at every matched trigger, cosine between the chosen heading and the centre
    of the most information-stale sector; the placebo is valid only if the mean
    sits near zero (|mean| < 0.30).

output: results/matched_placebo_gates_20261110.json
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


class Probe(CuriosityAgent):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.align: list[float] = []

    def _random_step(self, pos, energy):
        a = super()._random_step(pos, energy)
        if a is not None:
            n = math.hypot(a.dx, a.dy)
            if n > 1e-9:
                s = min(range(8), key=lambda k: (self._dir_last[k], k))
                ang = -math.pi + (s + 0.5) * (math.pi / 4.0)
                self.align.append((a.dx / n) * math.cos(ang) + (a.dy / n) * math.sin(ang))
        return a


def life(args):
    tag, seed, scale, arm = args
    cfg = transfer_world("sparse_short6", seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    cls = Probe if arm == "M" else CuriosityAgent
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo", plan=True, plan_min_lo=True)
    if arm == "M":
        kw.update(deep_sweep=True, deep_sweep_mode="matched_random")
    agent = cls(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    acts, steps = [], 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        acts.append((a.kind.value, round(a.dx, 3), round(a.dy, 3)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "arm": arm, "steps": steps,
            "fired": agent.census.get("deep_sweep", 0),
            "align": getattr(agent, "align", None), "acts": acts}


def div(a, b):
    n = max(len(a), len(b))
    return 0.0 if n == 0 else (abs(len(a) - len(b)) + sum(1 for x, y in zip(a, b) if x != y)) / n


def main() -> int:
    out_path = os.path.join(ROOT, "results", "matched_placebo_gates_20261110.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(t, b + i, s, arm) for t, b in BLOCKS.items()
             for i in range(N) for s in SCALES for arm in ("C", "M")]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as p:
        rows = p.map(life, tasks, chunksize=8)
    by = {(r["block"], r["seed"], r["scale"], r["arm"]): r for r in rows}
    ds, aligns = [], []
    for k, rc in by.items():
        if k[3] != "C":
            continue
        rm = by[k[:3] + ("M",)]
        if rm["fired"] > 0:
            ds.append(div(rc["acts"], rm["acts"]))
            aligns.extend(rm["align"] or [])
    out = {"registry": "docs/398", "lives": len(rows), "scope": "3 blocks (N1-N3)",
           "g2": {"n_pairs": len(ds), "mean_divergence": sum(ds) / len(ds) if ds else None,
                  "pass": bool(ds) and sum(ds) / len(ds) >= 0.10},
           "g4": {"n_steps": len(aligns),
                  "mean_cosine_to_stalest": sum(aligns) / len(aligns) if aligns else None,
                  "pass": bool(aligns) and abs(sum(aligns) / len(aligns)) < 0.30}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("G2 pairs %d mean divergence %.3f -> %s" % (
        out["g2"]["n_pairs"], out["g2"]["mean_divergence"] or 0.0,
        "PASS" if out["g2"]["pass"] else "FAIL"))
    print("G4 steps %d mean cosine %.3f -> %s" % (
        out["g4"]["n_steps"], out["g4"]["mean_cosine_to_stalest"] or 0.0,
        "PASS" if out["g4"]["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
