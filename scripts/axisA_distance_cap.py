"""docs/660: pin the distance down - keep the optimistic planner, cap its walking.

Arms: A = half-cost belief, no cap; B = half-cost belief, capped at the speed the
truth-believing agent actually walks; C = truth belief, no cap.  If distance is the road,
B should fall back to C; if it does not, distance was only travelling alongside.

output: results/axisA_distance_cap_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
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

BAND, BLOCKS, SEEDS = 1506000, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
CAP = {"sparse_mid6": 10.6, "sparse_8": 10.8, "sparse_mid": 12.7}   # distance per 100 steps
ARMS = {"A": (0.5, False), "B": (0.5, True), "C": (1.0, False)}
T23 = 2.069


def play(family, seed, bias, capped):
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
    cap = CAP[family]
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
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "steps": steps, "meals": meals,
            "dist": round(dist, 2), "forced": forced,
            "rate": round(100.0 * dist / max(1, steps), 2)}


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
    out_path = os.path.join(ROOT, "results", "axisA_distance_cap_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/660", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "cap": CAP, "arms": list(ARMS), "families": {}, "lives": len(rows) * len(ARMS),
           "seconds": None}
    identified = 0
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(key, arm="alive"):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][key][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        entry = {"survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
                 "rate": {a: round(sum(bm(a, "rate")) / len(blocks), 2) for a in ARMS},
                 "forced": {a: round(sum(bm(a, "forced")) / len(blocks), 1) for a in ARMS},
                 "cap": CAP[fam]}
        entry["AC"] = stat([x - y for x, y in zip(bm("A"), bm("C"))])
        entry["BC"] = stat([x - y for x, y in zip(bm("B"), bm("C"))])
        entry["AB"] = stat([x - y for x, y in zip(bm("A"), bm("B"))])
        dev_ok = bool(entry["rate"]["B"] <= CAP[fam] * 1.05
                      and entry["rate"]["B"] < entry["rate"]["A"])
        entry["device_ok"] = dev_ok
        gain = entry["AC"]["ci95"][0] > 0
        back = bool(entry["BC"]["ci95"][0] <= 0 <= entry["BC"]["ci95"][1]
                    and abs(entry["BC"]["mean"]) < entry["BC"]["mde"])
        still = entry["BC"]["ci95"][0] > 0
        entry["decision"] = ("distance_identified" if (dev_ok and gain and back) else
                             "refuted" if (dev_ok and still) else "unjudgeable")
        identified += int(entry["decision"] == "distance_identified")
        out["families"][fam] = entry
    out["identified"] = identified
    out["decision"] = ("distance_identified" if identified >= 2 else
                       "refuted" if all(out["families"][f]["decision"] == "refuted"
                                        for f in FAMILIES) else "unjudgeable")
    out["rule"] = "B-C interval contains 0 and |B-C|<MDE while A-C>0, in >=2 of 3 families"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"rate_" + a: r["arms"][a]["rate"] for a in ARMS},
                         **{"forced_" + a: r["arms"][a]["forced"] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s surv %s | rate %s | forced %s"
              % (fam, e["survival"], e["rate"], e["forced"]))
        print("   A-C %+.3f [%+.3f,%+.3f] | B-C %+.3f [%+.3f,%+.3f] mde %.3f | dev %s -> %s"
              % (e["AC"]["mean"], e["AC"]["ci95"][0], e["AC"]["ci95"][1],
                 e["BC"]["mean"], e["BC"]["ci95"][0], e["BC"]["ci95"][1],
                 e["BC"]["mde"], e["device_ok"], e["decision"]))
    print("decision", out["decision"], "| identified", identified, "|", out["seconds"], "s")
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
