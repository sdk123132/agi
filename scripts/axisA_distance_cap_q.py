"""docs/662: cap the optimistic walk at a quantile, not at the mean.

Pilot first: three truth-believing lives per family, recording the trailing-hundred-step
distance at every step, and taking the 75th percentile as the cap.  Then three arms -
half-cost uncapped, half-cost capped, truth uncapped - with a two-sided device gate so a
cap that bites too hard is rejected instead of silently "winning".

output: results/axisA_distance_cap_q_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import statistics
import sys
import time
from collections import deque
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import Action, ViabilityEnv
from viability_agi.perturbations import transfer_world

BAND, BLOCKS, SEEDS = 1508400, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"A": (0.5, False), "B": (0.5, True), "C": (1.0, False)}
CAPS = {}
T23 = 2.069


def play(family, seed, bias, capped, collect=False):
    cfg_true = transfer_world(family, seed)
    cfg_agent = dataclasses.replace(cfg_true,
                                    passive_energy_cost=cfg_true.passive_energy_cost * bias,
                                    move_energy_cost=cfg_true.move_energy_cost * bias)
    agent = CuriosityAgent(cfg_agent, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    pos = obs.position
    win = deque(maxlen=100)
    steps = meals = forced = 0
    dist = 0.0
    trail = []
    cap = CAPS.get(family, float("inf"))
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        if capped and sum(win) >= cap:
            a = Action.rest()
            forced += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        newpos = r.observation.position
        d = math.hypot(newpos[0] - pos[0], newpos[1] - pos[1])
        win.append(d)
        dist += d
        pos = newpos
        obs = r.observation
        steps += 1
        if collect and len(win) == win.maxlen:
            trail.append(sum(win))
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "steps": steps, "meals": meals,
            "dist": round(dist, 2), "forced": forced,
            "rate": round(100.0 * dist / max(1, steps), 2), "trail": trail}


def pilot(family):
    vals = []
    for k in range(3):
        out = play(family, BAND + 900 + k, 1.0, False, collect=True)
        vals.extend(out["trail"])
    return round(statistics.quantiles(vals, n=4)[2], 2) if vals else 0.0


def cell(args):
    fam, b, s = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, bias, cap)
                     for k, (bias, cap) in ARMS.items()}}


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
    out_path = os.path.join(ROOT, "results", "axisA_distance_cap_q_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    for fam in FAMILIES:
        CAPS[fam] = pilot(fam)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/662", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "caps": CAPS, "arms": list(ARMS), "families": {},
           "lives": len(rows) * len(ARMS), "seconds": None}
    identified = 0
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(key, arm="alive"):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][key][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        e = {"survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
             "rate": {a: round(sum(bm(a, "rate")) / len(blocks), 2) for a in ARMS},
             "forced": {a: round(sum(bm(a, "forced")) / len(blocks), 1) for a in ARMS},
             "cap": CAPS[fam]}
        e["AC"] = stat([x - y for x, y in zip(bm("A"), bm("C"))])
        e["BC"] = stat([x - y for x, y in zip(bm("B"), bm("C"))])
        ratio = e["rate"]["B"] / max(1e-9, e["rate"]["C"])
        e["rate_ratio"] = round(ratio, 3)
        e["device_ok"] = bool(0.8 <= ratio <= 1.2)
        gain = e["AC"]["ci95"][0] > 0
        back = bool(e["BC"]["ci95"][0] <= 0 <= e["BC"]["ci95"][1]
                    and abs(e["BC"]["mean"]) < e["BC"]["mde"])
        still = e["BC"]["ci95"][0] > 0
        e["decision"] = ("distance_identified" if (e["device_ok"] and gain and back) else
                         "refuted" if (e["device_ok"] and still) else "unjudgeable")
        identified += int(e["decision"] == "distance_identified")
        out["families"][fam] = e
    out["identified"] = identified
    out["decision"] = ("distance_identified" if identified >= 2 else
                       "refuted" if sum(1 for f in FAMILIES
                                        if out["families"][f]["decision"] == "refuted") >= 2
                       else "unjudgeable")
    out["rule"] = "device gate 0.8<=rate_B/rate_C<=1.2, then B-C inside MDE while A-C>0, "
    out["rule"] = out["rule"] + "in >=2 of 3 families"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"rate_" + a: r["arms"][a]["rate"] for a in ARMS},
                         **{"forced_" + a: r["arms"][a]["forced"] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("caps", CAPS)
    for fam, e in out["families"].items():
        print("%-13s surv %s | rate %s | ratio %.2f | forced %s"
              % (fam, e["survival"], e["rate"], e["rate_ratio"], e["forced"]))
        print("   A-C %+.3f [%+.3f,%+.3f] | B-C %+.3f [%+.3f,%+.3f] mde %.3f | dev %s -> %s"
              % (e["AC"]["mean"], e["AC"]["ci95"][0], e["AC"]["ci95"][1],
                 e["BC"]["mean"], e["BC"]["ci95"][0], e["BC"]["ci95"][1],
                 e["BC"]["mde"], e["device_ok"], e["decision"]))
    print("decision", out["decision"], "| identified", identified, "|", out["seconds"], "s")
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
