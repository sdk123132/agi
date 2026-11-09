"""docs/573 runner: 12-candidate frozen frontier-gate language, train/val split.

Candidates: value/belief x {0.01,0.02,0.03,0.04}; cells x {2,4,6,8}.
Train: 12 blocks/band; validation: 12 fresh blocks/band. 8 seeds, scale 1.0.

output: results/frontier_gate_language_20261117.json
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

BANDS = {"sparse_mid6": (1156800, 1161600), "sense_long": (1159200, 1164000)}
BLOCKS, SEEDS = 12, 8
CANDIDATES = [("value", t) for t in (0.01, 0.02, 0.03, 0.04)] + \
             [("belief", t) for t in (0.01, 0.02, 0.03, 0.04)] + \
             [("cells", t) for t in (2, 4, 6, 8)]
T_CRIT = 2.201


def run(family, seed, mode, theta):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if mode != "off":
        kw.update(frontier_gate=mode, gate_theta=float(theta))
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
    family, split, blk, seed = args
    base = BANDS[family][0 if split == "train" else 1]
    out = {}
    mode, theta = "off", 0.0
    out["off"] = run(family, seed, mode, theta)
    for i, (m, t) in enumerate(CANDIDATES):
        out["%s:%g" % (m, t)] = run(family, seed, m, t)
    return {"family": family, "split": split, "block": blk, "seed": seed,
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
    out_path = os.path.join(ROOT, "results", "frontier_gate_language_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, split, b, BANDS[fam][0 if split == "train" else 1] + 100 * b + s)
             for fam in BANDS for split in ("train", "val")
             for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/573", "bands": BANDS, "blocks": BLOCKS,
           "candidates": ["%s:%g" % c for c in CANDIDATES],
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * (len(CANDIDATES) + 1),
           "families": {}}
    for fam in BANDS:
        fam_out = {"train": {}, "val": {}, "selected": None}
        for split in ("train", "val"):
            sub = [r for r in rows if r["family"] == fam and r["split"] == split]
            blocks = sorted({r["block"] for r in sub})
            per = {}
            for name in ["off"] + ["%s:%g" % c for c in CANDIDATES]:
                per[name] = [sum(r["alive"][name] for r in sub if r["block"] == b)
                             / max(1, len([r for r in sub if r["block"] == b])) for b in blocks]
            fam_out[split] = {k: round(sum(v) / len(v), 4) for k, v in per.items()}
            fam_out[split + "_blocks"] = {k: v for k, v in per.items()}
        best = max(fam_out["train"], key=lambda k: fam_out["train"][k] if k != "off" else -1)
        fam_out["selected"] = best
        sub_val = [r for r in rows if r["family"] == fam and r["split"] == "val"]
        blocks = sorted({r["block"] for r in sub_val})
        per_off = [[r["alive"]["off"] for r in sub_val if r["block"] == b] for b in blocks]
        per_best = [[r["alive"][best] for r in sub_val if r["block"] == b] for b in blocks]
        d = [sum(x) / len(x) - sum(y) / len(y) for x, y in zip(per_best, per_off)]
        dev = sum(diffrate(r["seq"]["off"], r["seq"][best]) for r in sub_val) / len(sub_val)
        fam_out["val_delta"] = stat(d, best)
        fam_out["device"] = {"diff": round(dev, 4)}
        out["families"][fam] = fam_out
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-13s best %-12s train %.3f val_delta %+.4f %s | dev %.3f"
              % (fam, v["selected"], v["train"][v["selected"]],
                 v["val_delta"]["mean"], v["val_delta"]["ci95"], v["device"]["diff"]))
        for k in v["train"]:
            print("   %-12s train %.3f val %.3f" % (k, v["train"][k], v["val"][k]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
