"""docs/664: cap the moving fraction, which is the shape the mediator actually has.

Pilot measures how often the truth-believing agent moves; the capped arm is forced to rest
whenever its trailing-hundred move fraction exceeds that.  Two device gates: the cap must
fire at all, and it must not pin the agent to the floor.

output: results/axisA_movefrac_cap_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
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

BAND, BLOCKS, SEEDS = 1510800, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"A": (0.5, False), "B": (0.5, True), "C": (1.0, False)}
CAPFRAC = {}
T23 = 2.069


def play(family, seed, bias, capped, capfrac=None):
    cfg_true = transfer_world(family, seed)
    cfg_agent = dataclasses.replace(cfg_true,
                                    passive_energy_cost=cfg_true.passive_energy_cost * bias,
                                    move_energy_cost=cfg_true.move_energy_cost * bias)
    agent = CuriosityAgent(cfg_agent, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    win = deque(maxlen=100)
    steps = moves = forced = meals = 0
    cap = CAPFRAC.get(family, 1.0) if capfrac is None else capfrac
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        if capped and len(win) == win.maxlen and sum(win) / len(win) > cap:
            a = Action.rest()
            forced += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        win.append(1 if a.kind.value == "move" else 0)
        if a.kind.value == "move":
            moves += 1
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return {"alive": int(steps >= HORIZON), "steps": steps, "moves": moves,
            "forced": forced, "meals": meals,
            "frac": round(moves / max(1, steps), 3)}


def pilot(family, bias):
    vals = [play(family, BAND + 800 + k, bias, False, 1.0)["frac"] for k in range(3)]
    return round(sum(vals) / len(vals), 3)


def cell(args):
    fam, b, s, capfrac = args
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, bias, cap, capfrac)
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
    out_path = os.path.join(ROOT, "results", "axisA_movefrac_cap_b_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    pilot_05 = {}
    for fam in FAMILIES:
        pilot_05[fam] = pilot(fam, 0.5)
        CAPFRAC[fam] = pilot(fam, 1.0)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s, CAPFRAC[f]) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/664", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "capfrac": CAPFRAC, "pilot_frac_05": pilot_05, "families": {},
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

        e = {"capfrac": CAPFRAC[fam], "pilot_05": pilot_05[fam],
             "survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
             "frac": {a: round(sum(bm(a, "frac")) / len(blocks), 3) for a in ARMS},
             "forced": {a: round(sum(bm(a, "forced")) / len(blocks), 1) for a in ARMS}}
        e["AC"] = stat([x - y for x, y in zip(bm("A"), bm("C"))])
        e["BC"] = stat([x - y for x, y in zip(bm("B"), bm("C"))])
        ratio = e["frac"]["B"] / max(1e-9, e["frac"]["C"])
        e["frac_ratio"] = round(ratio, 3)
        e["device_ok"] = bool(e["forced"]["B"] > 0.5 and 0.7 <= ratio <= 1.1)
        gain = e["AC"]["ci95"][0] > 0
        back = bool(e["BC"]["ci95"][0] <= 0 <= e["BC"]["ci95"][1]
                    and abs(e["BC"]["mean"]) < e["BC"]["mde"])
        e["decision"] = ("movefrac_identified" if (e["device_ok"] and gain and back) else
                         "refuted" if (e["device_ok"] and e["BC"]["ci95"][0] > 0) else "unjudgeable")
        identified += int(e["decision"] == "movefrac_identified")
        out["families"][fam] = e
    out["identified"] = identified
    out["decision"] = ("movefrac_identified" if identified >= 2 else
                       "refuted" if sum(1 for f in FAMILIES
                                        if out["families"][f]["decision"] == "refuted") >= 2
                       else "unjudgeable")
    out["rule"] = ("device: forced>0 and B/C frac in [0.7,1.1]; then B-C inside MDE while "
                   "A-C>0, in >=2 of 3 families")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                         **{"moves_" + a: r["arms"][a]["moves"] for a in ARMS},
                         **{"forced_" + a: r["arms"][a]["forced"] for a in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("capfrac", CAPFRAC, "| pilot 0.5 frac", pilot_05)
    for fam, e in out["families"].items():
        print("%-13s surv %s | frac %s | forced %s | ratio %.2f"
              % (fam, e["survival"], e["frac"], e["forced"], e["frac_ratio"]))
        print("   A-C %+.3f [%+.3f,%+.3f] | B-C %+.3f [%+.3f,%+.3f] mde %.3f | dev %s -> %s"
              % (e["AC"]["mean"], e["AC"]["ci95"][0], e["AC"]["ci95"][1],
                 e["BC"]["mean"], e["BC"]["ci95"][0], e["BC"]["ci95"][1],
                 e["BC"]["mde"], e["device_ok"], e["decision"]))
    print("decision", out["decision"], "| id", identified, "|", out["seconds"], "s")
    print("written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
