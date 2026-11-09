"""docs/575 runner: six frontier-selection rules, train/validation split."""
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

BANDS = {"sparse_mid6": (1165200, 1170000), "sense_long": (1167600, 1172400)}
BLOCKS, SEEDS = 12, 8
CANDS = [("nearest", 0.10), ("nearest", 0.25), ("farthest", 0.10),
         ("farthest", 0.25), ("cells", 0.0), ("safe", 0.0)]
T_CRIT = 2.201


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
    out = {"off": run(family, seed, "value", 0.0)}
    for m, t in CANDS:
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
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)] if se else [round(mean, 5)] * 2,
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "frontier_pick_language_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, split, b, BANDS[fam][0 if split == "train" else 1] + 100 * b + s)
             for fam in BANDS for split in ("train", "val")
             for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/575", "bands": BANDS, "blocks": BLOCKS,
           "candidates": ["%s:%g" % c for c in CANDS],
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 7, "families": {}}
    for fam in BANDS:
        fam_out = {"train": {}, "val": {}, "selected": None}
        for split in ("train", "val"):
            sub = [r for r in rows if r["family"] == fam and r["split"] == split]
            blocks = sorted({r["block"] for r in sub})
            for name in ["off"] + ["%s:%g" % c for c in CANDS]:
                per = [sum(r["alive"][name] for r in sub if r["block"] == b)
                       / max(1, len([r for r in sub if r["block"] == b])) for b in blocks]
                fam_out[split][name] = round(sum(per) / len(per), 4)
        best = max([k for k in fam_out["train"] if k != "off"],
                   key=lambda k: (fam_out["train"][k], -["%s:%g" % c for c in CANDS].index(k)))
        fam_out["selected"] = best
        sub_val = [r for r in rows if r["family"] == fam and r["split"] == "val"]
        blocks = sorted({r["block"] for r in sub_val})
        per_b = [sum(r["alive"][best] for r in sub_val if r["block"] == b)
                 / max(1, len([r for r in sub_val if r["block"] == b])) for b in blocks]
        per_o = [sum(r["alive"]["off"] for r in sub_val if r["block"] == b)
                 / max(1, len([r for r in sub_val if r["block"] == b])) for b in blocks]
        d = [x - y for x, y in zip(per_b, per_o)]
        fam_out["val_delta"] = stat(d, best)
        fam_out["device"] = {"diff": round(sum(diffrate(r["seq"]["off"], r["seq"][best])
                                               for r in sub_val) / len(sub_val), 4)}
        out["families"][fam] = fam_out
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-13s best %-12s train %.3f | val delta %+.4f %s | dev %.3f"
              % (fam, v["selected"], v["train"][v["selected"]],
                 v["val_delta"]["mean"], v["val_delta"]["ci95"], v["device"]["diff"]))
        for k in v["train"]:
            print("   %-12s train %.3f val %.3f" % (k, v["train"][k], v["val"][k]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
