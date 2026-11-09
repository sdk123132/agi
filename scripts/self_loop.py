"""Self-loop v0: propose -> select on train -> judge on a fresh band -> adopt or revert.

L0 (the judge) is read-only here: bands, MDE rule and CI are constants in this
file and are NOT written by the loop.  v0 only emits a recommendation; it does
not edit configs/ (that is v1).

Run: .venv\\Scripts\\python.exe scripts\\self_loop.py --family sparse_mid6 --train 1220000 --val 1222400
"""
from __future__ import annotations

import argparse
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

BLOCKS, SEEDS = 12, 8
T_CRIT = 2.201
# Frozen grammar (L1 only; changing this list is an L2 change and needs a human)
CANDIDATES = [("cells", 0.0), ("nearest", 0.10), ("nearest", 0.25),
              ("farthest", 0.10), ("safe", 0.0)]


def run(family, seed, pick, margin):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON)


def cell(args):
    fam, band, b, s, pick, margin = args
    return {"block": b, "seed": s,
            "value": run(fam, band + 100 * b + s, "value", 0.0),
            "cand": run(fam, band + 100 * b + s, pick, margin)}


def block_means(rows):
    blocks = sorted({r["block"] for r in rows})
    return {b: (sum(r["value"] for r in rows if r["block"] == b) / max(1, len([r for r in rows if r["block"] == b])),
                sum(r["cand"] for r in rows if r["block"] == b) / max(1, len([r for r in rows if r["block"] == b])))
            for b in blocks}


def stats(d):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "ci95": [round(mean - T_CRIT * se, 4), round(mean + T_CRIT * se, 4)] if se else [round(mean, 4)] * 2,
            "mde": round(T_CRIT * sd / (n ** 0.5), 4),
            "positive": int(sum(x > 0 for x in d))}


def evaluate(pool, family, band, pick, margin):
    tasks = [(family, band, b, s, pick, margin) for b in range(BLOCKS) for s in range(SEEDS)]
    rows = pool.map(cell, tasks, chunksize=2)
    per = block_means(rows)
    d = [per[b][1] - per[b][0] for b in per]
    return stats(d), sum(per[b][1] for b in per) / len(per)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", default="sparse_mid6")
    ap.add_argument("--train", type=int, required=True)
    ap.add_argument("--val", type=int, required=True)
    args = ap.parse_args()

    t0 = time.time()
    out = {"policy": "selfloop_v0", "family": args.family,
           "train_band": args.train, "val_band": args.val,
           "grammar": [f"{p}:{m}" for p, m in CANDIDATES], "train": {}}
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        for pick, margin in CANDIDATES:
            st, mean = evaluate(pool, args.family, args.train, pick, margin)
            out["train"][f"{pick}:{margin}"] = {"delta": st, "cand_survival": round(mean, 4)}
        winner = max(out["train"], key=lambda k: out["train"][k]["cand_survival"])
        pick, margin = winner.split(":")
        out["winner"] = winner
        st_val, val_mean = evaluate(pool, args.family, args.val, pick, float(margin))
        out["val"] = {"candidate": winner, "delta": st_val, "cand_survival": round(val_mean, 4)}
        train_pos = out["train"][winner]["delta"]["mean"] > 0
        passes = st_val["mean"] > 0 and st_val["ci95"][0] > 0 and st_val["mean"] >= max(st_val["mde"], 0.0)
        out["decision"] = ("recommend" if (passes and train_pos) else "reject")
        out["reason"] = ("val CI lower > 0 and delta >= MDE" if passes
                         else "val CI crosses 0 or delta < MDE")
        out["seconds"] = round(time.time() - t0, 1)
    path = os.path.join(ROOT, "results", "selfloop_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps({k: out[k] for k in ("winner", "decision", "reason", "val", "seconds")},
                     ensure_ascii=False, indent=1))
    print("written", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
