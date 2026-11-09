"""docs/585: distribution probe - tail / timing / hazard distance.

Records per life: max and p90 of decision steps, share of decisions >= 6,
step index of the first frontier decision, and mean distance from the chosen
target to the nearest KNOWN hazard. Compares value vs cells per block.

output: results/pick_distribution_20261117.json
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = {"sparse_mid6": 1185600, "sparse_short6": 1186800}
BLOCKS, SEEDS = 12, 8
ARMS = ("value", "cells")
_orig_move = CuriosityAgent._move_toward


def _w_move(self, pos, tx, ty):
    self._p585_move = (tx, ty)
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
    steps_list, haz_list, first_t = [], [], None
    t = 0
    while t < HORIZON and obs.alive:
        before = agent.census.get("plan_frontier", 0)
        agent._p585_move = None
        a = agent.act(obs)
        after = agent.census.get("plan_frontier", 0)
        tgt = getattr(agent, "_p585_move", None)
        if after > before and tgt is not None:
            d = math.hypot(tgt[0] - obs.position[0], tgt[1] - obs.position[1])
            steps_list.append(max(1, math.ceil(d / agent.stride_plan)))
            if first_t is None:
                first_t = t
            hs = [math.hypot(tgt[0] - m["x"], tgt[1] - m["y"]) for m in agent.hazs.values()]
            if hs:
                haz_list.append(min(hs))
        rr = env.step(a)
        agent.learn_step(a, rr.info, rr.observation)
        obs = rr.observation
        t += 1
    arr = np.array(steps_list) if steps_list else np.array([0.0])
    return {"max_steps": float(arr.max()), "p90_steps": float(np.percentile(arr, 90)),
            "share_ge6": float((arr >= 6).mean()), "n_dec": len(steps_list),
            "first_t": float(first_t) if first_t is not None else float(HORIZON),
            "haz_dist": float(np.mean(haz_list)) if haz_list else 0.0}


def cell(args):
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            **{k: run(fam, BANDS[fam] + 100 * b + s, k) for k in ARMS}}


def stat(d, label, tcrit):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - tcrit * se, 4), round(mean + tcrit * se, 4)] if se else [round(mean, 4)] * 2,
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "pick_distribution_20261117c.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, b, s) for f in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/585", "bands": BANDS, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1), "families": {}}
    tc = 2.201
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {k: {m: np.mean([x[k][m] for x in sub if x["block"] == b])
                       for m in ("max_steps", "p90_steps", "share_ge6", "first_t", "haz_dist", "n_dec")}
                    for k in ARMS} for b in blocks}
        def d(metric, a="value", b="cells"):
            return [per[blk][a][metric] - per[blk][b][metric] for blk in blocks]
        out["families"][fam] = {
            "means": {k: {m: round(float(np.mean([per[blk][k][m] for blk in blocks])), 3)
                          for m in ("max_steps", "p90_steps", "share_ge6", "first_t", "haz_dist", "n_dec")}
                      for k in ARMS},
            "d_max_steps": stat(d("max_steps"), "max(value)-max(cells)", tc),
            "d_share_ge6": stat(d("share_ge6"), "share(value)-share(cells)", tc),
            "d_first_t": stat(d("first_t"), "first(value)-first(cells)", tc),
            "d_haz": stat(d("haz_dist", "cells", "value"), "haz(cells)-haz(value)", tc)}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=float)
    for fam, v in out["families"].items():
        print("%-13s max %.1f/%.1f | share>=6 %.2f/%.2f | first %.1f/%.1f | haz %.1f/%.1f | dmax %+.2f %s | dshare %+.3f | dfirst %+.2f"
              % (fam, v["means"]["value"]["max_steps"], v["means"]["cells"]["max_steps"],
                 v["means"]["value"]["share_ge6"], v["means"]["cells"]["share_ge6"],
                 v["means"]["value"]["first_t"], v["means"]["cells"]["first_t"],
                 v["means"]["value"]["haz_dist"], v["means"]["cells"]["haz_dist"],
                 v["d_max_steps"]["mean"], v["d_max_steps"]["ci95"],
                 v["d_share_ge6"]["mean"], v["d_first_t"]["mean"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
