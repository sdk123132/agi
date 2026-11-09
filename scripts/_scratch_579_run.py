"""docs/579 runner: 2x2 (pick x plan_full_lo) on short6 and sense_long."""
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

BANDS = {"sparse_short6": 1176000, "sense_long": 1178400}
BLOCKS, SEEDS = 12, 8
ARMS = {"A": ("value", False), "B": ("cells", False),
        "C": ("value", True), "D": ("cells", True)}
T_CRIT = 2.201


def run(family, seed, pick, full_lo):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, plan_full_lo=full_lo)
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
    family, b, s = args
    out = {k: run(family, BANDS[family] + 100 * b + s, p, f) for k, (p, f) in ARMS.items()}
    return {"family": family, "block": b, "seed": s,
            "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)] if se else [round(mean, 5)] * 2,
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "pick_plan_interaction_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, b, s) for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/579", "bands": BANDS, "blocks": BLOCKS, "arms": list(ARMS),
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 4, "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {k: sum(r["alive"][k] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for k in ARMS}
               for b in blocks}
        surv = {k: round(sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS}
        dB = [per[b]["B"] - per[b]["A"] for b in blocks]
        dC = [per[b]["C"] - per[b]["A"] for b in blocks]
        dD = [per[b]["D"] - per[b]["C"] for b in blocks]
        inter = [x - y for x, y in zip(dD, dB)]
        dev = sum(diffrate(r["seq"]["A"], r["seq"]["B"]) for r in sub) / len(sub)
        out["families"][fam] = {"blocks": len(blocks), "survival": surv,
                                "B_A": stat(dB, "cells-value"), "C_A": stat(dC, "p3"),
                                "D_C": stat(dD, "cells|p3"), "interaction": stat(inter, "inter"),
                                "device": {"diff": round(dev, 4)},
                                "seed_rows": [{"block": r["block"], "seed": r["seed"],
                                               **{"alive_" + k: r["alive"][k] for k in ARMS}}
                                              for r in sub]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-13s A %.3f B %.3f C %.3f D %.3f | B-A %+.4f %s | C-A %+.4f | D-C %+.4f | int %+.4f %s | dev %.3f"
              % (fam, v["survival"]["A"], v["survival"]["B"], v["survival"]["C"], v["survival"]["D"],
                 v["B_A"]["mean"], v["B_A"]["ci95"], v["C_A"]["mean"], v["D_C"]["mean"],
                 v["interaction"]["mean"], v["interaction"]["ci95"], v["device"]["diff"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
