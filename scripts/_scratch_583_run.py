"""docs/583: mechanism probe - does value-max pick farther targets?

Records, per frontier decision, the chosen target's steps and new_cells for
both arms, then compares block means.

output: results/pick_mechanism_20261117.json
"""
from __future__ import annotations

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

from scripts.curiosity_exploration import CuriosityAgent, GRID_N
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = {"sparse_mid6": 1182000, "sparse_short6": 1184400}
BLOCKS, SEEDS = 12, 8
ARMS = ("value", "cells")
_orig_move = CuriosityAgent._move_toward


def _w_move(self, pos, tx, ty):
    self._p583_move = (tx, ty)
    return _orig_move(self, pos, tx, ty)


CuriosityAgent._move_toward = _w_move


def run(family, seed, pick):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps_total = cells_total = n_dec = 0
    t = 0
    while t < HORIZON and obs.alive:
        before = agent.census.get("plan_frontier", 0)
        agent._p583_move = None
        a = agent.act(obs)
        after = agent.census.get("plan_frontier", 0)
        tgt = getattr(agent, "_p583_move", None)
        if after > before and tgt is not None:
            d = math.hypot(tgt[0] - obs.position[0], tgt[1] - obs.position[1])
            steps_total += max(1, math.ceil(d / agent.stride_plan))
            r = agent.sensor_r
            cells_total += sum(
                1 for ii in range(max(0, int(tgt[0] - r)), min(GRID_N - 1, int(tgt[0] + r)) + 1)
                for jj in range(max(0, int(tgt[1] - r)), min(GRID_N - 1, int(tgt[1] + r)) + 1)
                if (ii, jj) not in agent.obs_cells
                and math.hypot(ii + 0.5 - tgt[0], jj + 0.5 - tgt[1]) <= r)
            n_dec += 1
        rr = env.step(a)
        agent.learn_step(a, rr.info, rr.observation)
        obs = rr.observation
        t += 1
    return {"steps_mean": steps_total / n_dec if n_dec else 0.0,
            "cells_mean": cells_total / n_dec if n_dec else 0.0, "n_dec": n_dec}


def cell(args):
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            **{k: run(fam, BANDS[fam] + 100 * b + s, k) for k in ARMS}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    t = 2.201 if n == 12 else 2.069
    return {"label": label, "n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - t * se, 4), round(mean + t * se, 4)] if se else [round(mean, 4)] * 2,
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "pick_mechanism_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, b, s) for f in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/583", "bands": BANDS, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1), "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {}
        for b in blocks:
            g = [r for r in sub if r["block"] == b]
            per[b] = {k: (sum(x[k]["steps_mean"] for x in g) / len(g),
                          sum(x[k]["cells_mean"] for x in g) / len(g),
                          sum(x[k]["n_dec"] for x in g) / len(g)) for k in ARMS}
        d_steps = [per[b]["value"][0] - per[b]["cells"][0] for b in blocks]
        d_cells = [per[b]["value"][1] - per[b]["cells"][1] for b in blocks]
        out["families"][fam] = {
            "steps_mean": {k: round(sum(per[b][k][0] for b in blocks) / len(blocks), 3) for k in ARMS},
            "cells_mean": {k: round(sum(per[b][k][1] for b in blocks) / len(blocks), 3) for k in ARMS},
            "dec_per_life": {k: round(sum(per[b][k][2] for b in blocks) / len(blocks), 2) for k in ARMS},
            "d_steps": stat(d_steps, "steps(value)-steps(cells)"),
            "d_cells": stat(d_cells, "cells(value)-cells(cells)")}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s steps v/c %.2f/%.2f | cells v/c %.2f/%.2f | dsteps %+.3f %s | dcells %+.3f | dec %.1f/%.1f"
              % (fam, v["steps_mean"]["value"], v["steps_mean"]["cells"],
                 v["cells_mean"]["value"], v["cells_mean"]["cells"],
                 v["d_steps"]["mean"], v["d_steps"]["ci95"], v["d_cells"]["mean"],
                 v["dec_per_life"]["value"], v["dec_per_life"]["cells"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
