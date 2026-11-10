"""docs/674: is there anything left on top of cells?

Two families that still have headroom, four arms: cells as it stands, plus one existing
structural knob at a time (longer frontier ticket, rest as a third option, action
commitment).  All three failing is the ceiling statement; any one passing twice is the
first thing to stack on cells in this whole session.

output: results/axisA_ceiling_20261119.json  (refuses to overwrite)
"""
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

BAND, BLOCKS, SEEDS = 1522800, 24, 8
FAMILIES = ["sparse_short", "sparse_8"]
KNOBS = {"b": {}, "h": {"frontier_horizon_mult": 2.0},
         "r": {"rest_floor": True}, "c": {"commit_steps": 3}}
T23 = 2.069


def play(family, seed, extra):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, frontier_pick="cells")
    kw.update(extra)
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
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, v) for k, v in KNOBS.items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_ceiling_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/674", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "knobs": list(KNOBS), "families": {}, "lives": len(rows) * len(KNOBS),
           "seconds": None}
    passes = {k: 0 for k in KNOBS if k != "b"}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        e = {"survival": {k: round(sum(bm(k)) / len(blocks), 4) for k in KNOBS}, "deltas": {}}
        for k in KNOBS:
            if k == "b":
                continue
            st = stat([x - y for x, y in zip(bm(k), bm("b"))])
            ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
            passes[k] += int(ok)
            e["deltas"][k] = {"stat": st, "pass": ok}
        out["families"][fam] = e
    out["passes"] = passes
    out["identified"] = [k for k, v in passes.items() if v == len(FAMILIES)]
    out["decision"] = "ceiling" if not out["identified"] else "stackable:" + ",".join(out["identified"])
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a] for a in KNOBS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s base %.3f | %s" % (fam, e["survival"]["b"],
              " | ".join("%s %+.3f [%+.3f,%+.3f]%s" % (k, e["deltas"][k]["stat"]["mean"],
                                                       e["deltas"][k]["stat"]["ci95"][0],
                                                       e["deltas"][k]["stat"]["ci95"][1],
                                                       "*" if e["deltas"][k]["pass"] else "")
                         for k in ("h", "r", "c"))))
    print("passes", passes, "-> decision", out["decision"], "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
