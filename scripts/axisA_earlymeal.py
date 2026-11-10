"""docs/642: intervene on the buffer - when energy crosses 20, take the hands.

Four arms (value/cells x with/without override) on one band, three families.  The
override acts at the actuator: below 20 energy it walks to the nearest visible resource
and eats, ignoring whatever the agent wanted.  If the trough is causal, value with the
override should close the gap to cells; if cells is already above the threshold, the
override should do nothing there (that is the mechanism check).

output: results/axisA_earlymeal_20261118.json  (refuses to overwrite)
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

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import Action, ViabilityEnv
from viability_agi.perturbations import transfer_world

BAND, BLOCKS, SEEDS = 1401400, 24, 8
THRESH = 20.0
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"A": ("value", 0.0, False), "B": ("value", 0.0, True),
        "C": ("cells", 0.0, False), "D": ("cells", 0.0, True)}
T23 = 2.069


def run(family, seed, pick, margin, override, thresh=None):
    thresh = THRESH if thresh is None else float(thresh)
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = meals = taken = 0
    step_len = cfg.max_move_distance
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        if override and obs.energy < thresh:
            best = None
            for e in obs.visible_resources:
                d = math.hypot(e.x - obs.position[0], e.y - obs.position[1])
                if best is None or d < best[0]:
                    best = (d, e)
            if best is not None:
                d, e = best
                if d <= cfg.interaction_radius:
                    a = Action.forage()
                else:
                    ux = (e.x - obs.position[0]) / max(1e-9, d)
                    uy = (e.y - obs.position[1]) / max(1e-9, d)
                    a = Action.move(ux * step_len, uy * step_len)
                taken += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "steps": steps, "meals": meals, "taken": taken}


def cell(args):
    fam, band, thresh, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: run(fam, band + 100 * b + s, p, m, o, thresh)
                     for k, (p, m, o) in ARMS.items()}}


FAMILY = None


def init(fam):
    global FAMILY
    FAMILY = fam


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
    global BAND, THRESH, BLOCKS
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, default=BAND)
    ap.add_argument("--thresh", type=float, default=THRESH)
    ap.add_argument("--blocks", type=int, default=BLOCKS)
    ap.add_argument("--out", default="axisA_earlymeal_20261118.json")
    args = ap.parse_args()
    BAND, THRESH, BLOCKS = int(args.band), float(args.thresh), int(args.blocks)
    out_path = os.path.join(ROOT, "results", args.out)
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    rows = []
    for fam in FAMILIES:
        with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
            rows.extend(pool.map(cell, [(fam, BAND, THRESH, b, s) for b in range(BLOCKS)
                                        for s in range(SEEDS)], chunksize=4))
    out = {"registry": "docs/642", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "threshold": THRESH, "arms": list(ARMS), "lives": len(rows) * len(ARMS),
           "families": {}, "seconds": None}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm, key="alive"):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        entry = {"survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
                 "taken_steps": {a: round(sum(bm(a, "taken")) / len(blocks), 1) for a in ARMS},
                 "meals": {a: round(sum(bm(a, "meals")) / len(blocks), 1) for a in ARMS}}
        entry["dB"] = stat([y - x for x, y in zip(bm("A"), bm("B"))])
        entry["dD"] = stat([y - x for x, y in zip(bm("C"), bm("D"))])
        entry["dCB"] = stat([x - y for x, y in zip(bm("C"), bm("B"))])
        entry["dCA"] = stat([x - y for x, y in zip(bm("C"), bm("A"))])
        gainB = entry["dB"]["ci95"][0] > 0
        mech_ok = abs(entry["dD"]["mean"]) < entry["dD"]["mde"]
        entry["decision"] = ("buffer_causal" if (gainB and mech_ok) else
                             "unjudgeable" if gainB else "refuted")
        out["families"][fam] = entry
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"taken_" + a: r["arms"][a]["taken"] for a in ARMS}}
                        for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print(fam, "survival", e["survival"], "| taken", e["taken_steps"])
        print("   dB %+.3f [%+.3f,%+.3f] | dD %+.3f [%+.3f,%+.3f] mde %.3f | C-B %+.3f -> %s"
              % (e["dB"]["mean"], e["dB"]["ci95"][0], e["dB"]["ci95"][1],
                 e["dD"]["mean"], e["dD"]["ci95"][0], e["dD"]["ci95"][1],
                 e["dD"]["mde"], e["dCB"]["mean"], e["decision"]))
    print("seconds", out["seconds"], "| written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
