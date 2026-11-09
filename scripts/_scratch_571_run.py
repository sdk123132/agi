"""docs/571 runner: A-prime - open a real consumer of the density belief.

Arms: off (gate None, belief 3), gate_default (gate 1.5, belief 3),
gate_truth (gate 1.5, belief k_b), gate_carry (gate 1.5, belief k_{b-1}).

output: results/l3_belief_consumer_20261117.json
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

BANDS = {"sparse_mid6": 1152000, "sense_long": 1154400}
BLOCKS, SEEDS = 24, 8
ARMS = ("off", "gate_default", "gate_truth", "gate_carry")
GATE = 1.5
T_CRIT = 2.069


def n_of(b):
    f = 0.75 + 0.25 * math.sin(2.0 * math.pi * b / 12.0)
    return max(6, int(round(24 * f)))


def k_of(n):
    return 50.0 * n / 400.0


def run(family, seed, arm, b):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, resources=tuple(cfg.resources[:n_of(b)]))
    if arm == "off":
        kw = dict(rho_prior_counts=3.0)
    elif arm == "gate_default":
        kw = dict(mark_density_gate=GATE, rho_prior_counts=3.0)
    elif arm == "gate_truth":
        kw = dict(mark_density_gate=GATE, rho_prior_counts=k_of(n_of(b)))
    else:
        kw = dict(mark_density_gate=GATE,
                  rho_prior_counts=k_of(n_of(b - 1) if b > 0 else 24))
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, **kw)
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
    family, b, seed = args
    out = {a: run(family, seed, a, b) for a in ARMS}
    return {"family": family, "block": b, "seed": seed,
            "alive": {a: out[a][0] for a in ARMS}, "seq": {a: out[a][1] for a in ARMS}}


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
    out_path = os.path.join(ROOT, "results", "l3_belief_consumer_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/571", "bands": BANDS, "blocks": BLOCKS, "arms": list(ARMS),
           "gate": GATE, "seconds": round(time.time() - t0, 1), "lives": len(rows) * len(ARMS),
           "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {a: sum(r["alive"][a] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for a in ARMS}
               for b in blocks}
        surv = {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS}
        d_g = [per[b]["gate_default"] - per[b]["off"] for b in blocks]
        d_t = [per[b]["gate_truth"] - per[b]["gate_default"] for b in blocks]
        d_c = [per[b]["gate_carry"] - per[b]["gate_default"] for b in blocks]
        dev = sum(diffrate(r["seq"]["off"], r["seq"]["gate_default"]) for r in sub) / len(sub)
        out["families"][fam] = {
            "blocks": len(blocks), "survival": surv,
            "d_gate": stat(d_g, "gate-off"), "d_truth": stat(d_t, "truth-gate"),
            "d_carry": stat(d_c, "carry-gate"),
            "device": {"diff_off_gate": round(dev, 4)},
            "per_block": [{"block": b, **{a: round(per[b][a], 4) for a in ARMS}} for b in blocks],
            "seed_rows": [{"block": r["block"], "seed": r["seed"],
                           **{"alive_" + a: r["alive"][a] for a in ARMS}} for r in sub],
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-13s off %.3f gdef %.3f gtrue %.3f gcar %.3f | G %+.4f | T %+.4f %s | C %+.4f %s | dev %.3f"
              % (fam, v["survival"]["off"], v["survival"]["gate_default"],
                 v["survival"]["gate_truth"], v["survival"]["gate_carry"],
                 v["d_gate"]["mean"], v["d_truth"]["mean"], v["d_truth"]["ci95"],
                 v["d_carry"]["mean"], v["d_carry"]["ci95"], v["device"]["diff_off_gate"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
