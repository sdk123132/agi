"""docs/592 runner: cells vs value on the three untested families."""
from __future__ import annotations

import json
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

BANDS = {"sparse_mid": 1192800, "sparse_8": 1194000, "sparse_short": 1195200}
BLOCKS, SEEDS = 12, 8
ARMS = ("value", "cells")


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
    seq, steps = [], 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        seq.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), seq


def cell(args):
    fam, b, s = args
    out = {k: run(fam, BANDS[fam] + 100 * b + s, k) for k in ARMS}
    return {"family": fam, "block": b, "seed": s,
            "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()}}


def stat(d, label):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - 2.201 * se, 5), round(mean + 2.201 * se, 5)] if se else [round(mean, 5)] * 2,
            "mde": round(2.201 * sd / (n ** 0.5), 5),
            "positive": int(sum(x > 0 for x in d)), "negative": int(sum(x < 0 for x in d)),
            "tie": int(sum(x == 0 for x in d))}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "cells_other_families_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(f, b, s) for f in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/592", "bands": BANDS, "blocks": BLOCKS,
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 2, "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {k: sum(r["alive"][k] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for k in ARMS}
               for b in blocks}
        d = [per[b]["cells"] - per[b]["value"] for b in blocks]
        dev = sum(diffrate(r["seq"]["value"], r["seq"]["cells"]) for r in sub) / len(sub)
        out["families"][fam] = {
            "survival": {k: round(sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS},
            "d_cells": stat(d, "cells-value"), "device": {"diff": round(dev, 4)},
            "seed_rows": [{"block": r["block"], "seed": r["seed"],
                           "alive_value": r["alive"]["value"], "alive_cells": r["alive"]["cells"]}
                          for r in sub]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    for fam, v in out["families"].items():
        print("%-13s value %.3f cells %.3f | d %+.4f %s | dev %.3f"
              % (fam, v["survival"]["value"], v["survival"]["cells"],
                 v["d_cells"]["mean"], v["d_cells"]["ci95"], v["device"]["diff"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
