"""docs/627: intervene on the mediator, not on the rule.

Four arms on one band: value and cells, each with and without an acquisition clamp.
The clamp sits at the actuator - once a life's trailing-100-step meal rate exceeds
35.0 meals per hundred steps, every further action is replaced by rest until the rate
falls back.  The agent keeps living and learning; only its hands are held.

m = (D - B) / (C - A) is the pre-registered mediation fraction.

output: results/axisA_acq_clamp_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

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

BAND, BLOCKS, SEEDS = 1351800, 24, 8
CAP = 35.0
T23 = 2.069
ARMS = {"A": ("value", 0.0, False), "B": ("value", 0.0, True),
        "C": ("cells", 0.0, False), "D": ("cells", 0.0, True)}


def run(family, seed, pick, margin, clamp):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    window = deque(maxlen=100)
    steps = meals = forced = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        rate = 100.0 * sum(window) / len(window) if window else 0.0
        if clamp and rate > CAP:
            a = Action.rest()
            forced += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        gained = 1 if float(r.info.get("energy_gained", 0.0) or 0.0) > 0 else 0
        window.append(gained)
        meals += gained
    return {"alive": int(steps >= HORIZON), "meals": meals, "steps": steps,
            "forced": forced, "rate": round(100.0 * meals / max(1, steps), 3)}


def cell(args):
    b, s = args
    out = {k: run("sparse_mid6", BAND + 100 * b + s, p, m, c)
           for k, (p, m, c) in ARMS.items()}
    return {"block": b, "seed": s, "arms": out}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0),
            "tie": sum(1 for x in d if x == 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_acq_clamp_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)

    def block_mean(arm, key):
        per = {}
        for r in rows:
            per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
        return {b: sum(v) / len(v) for b, v in per.items()}

    surv = {a: block_mean(a, "alive") for a in ARMS}
    rate = {a: block_mean(a, "rate") for a in ARMS}
    blocks = sorted(surv["A"])

    d = {"CA": [surv["C"][b] - surv["A"][b] for b in blocks],
         "DB": [surv["D"][b] - surv["B"][b] for b in blocks],
         "BA": [surv["B"][b] - surv["A"][b] for b in blocks],
         "DA": [surv["D"][b] - surv["A"][b] for b in blocks],
         "DC": [surv["D"][b] - surv["C"][b] for b in blocks]}
    stats = {k: stat(v) for k, v in d.items()}
    per_block_m = [d["DB"][i] / d["CA"][i] if d["CA"][i] else None for i in range(len(blocks))]

    ca, db = stats["CA"]["mean"], stats["DB"]["mean"]
    m = (db / ca) if ca else None
    device_ok = bool(rate["D"][blocks[0]] is not None
                     and sum(rate["D"].values()) / len(blocks) <= 36.0
                     and sum(rate["D"].values()) / len(blocks)
                     < sum(rate["C"].values()) / len(blocks))
    if stats["CA"]["ci95"][0] <= 0:
        decision, why = "unjudgeable_no_gain", "C-A interval lower bound is not above 0"
    elif not device_ok:
        decision, why = "device_failed", "clamp did not hold the acquisition rate"
    elif m is None:
        decision, why = "unjudgeable_no_gain", "zero denominator"
    elif m <= 0.5:
        decision, why = "mechanism_confirmed", "acquisition explains at least half the gain"
    elif m >= 0.8:
        decision, why = "mechanism_refuted", "acquisition explains less than a fifth"
    else:
        decision, why = "unjudgeable_grey", "mediation fraction between 0.5 and 0.8"

    out = {"registry": "docs/627", "family": "sparse_mid6", "band": BAND,
           "blocks": BLOCKS, "seeds": SEEDS, "cap": CAP, "arms": list(ARMS),
           "lives": len(rows) * len(ARMS), "seconds": round(time.time() - t0, 1),
           "survival": {a: round(sum(surv[a].values()) / len(blocks), 4) for a in ARMS},
           "rate_per_100": {a: round(sum(rate[a].values()) / len(blocks), 2) for a in ARMS},
           "forced_rest": {a: round(sum(r["arms"][a]["forced"] for r in rows) / len(rows), 1)
                           for a in ARMS},
           "deltas": stats, "mediation_fraction": None if m is None else round(m, 4),
           "median_block_m": (sorted([x for x in per_block_m if x is not None])[
               len([x for x in per_block_m if x is not None]) // 2]
               if any(x is not None for x in per_block_m) else None),
           "device_ok": device_ok, "decision": decision, "why": why,
           "rule": "m=(D-B)/(C-A); <=0.5 confirmed, >=0.8 refuted, else grey; "
                   "no gain or failed clamp -> not judged",
           "seed_rows": [{"block": r["block"], "seed": r["seed"],
                          **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                          **{"meals_" + a: r["arms"][a]["meals"] for a in ARMS},
                          **{"forced_" + a: r["arms"][a]["forced"] for a in ARMS}}
                         for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("survival", out["survival"])
    print("rate/100", out["rate_per_100"], "| forced", out["forced_rest"])
    for k in ("CA", "DB", "BA", "DA", "DC"):
        s = stats[k]
        print("%s %+.4f [%+.4f,%+.4f] mde=%.4f pos=%d/%d"
              % (k, s["mean"], s["ci95"][0], s["ci95"][1], s["mde"], s["positive"], s["n"]))
    print("m =", out["mediation_fraction"], "| median block m", out["median_block_m"])
    print("device", device_ok, "| decision", decision, "-", why)
    print("seconds", out["seconds"], "| written", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
