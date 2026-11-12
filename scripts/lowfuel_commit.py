"""docs/910: cash the one or two steps docs/909 measured.

docs/909 found the lives that die with food in sight were short by one or two moving steps
(about five energy points) in sparse eight and by three or more in the short families.  This
turns that number into a rule that reads nothing but the observation:

    if energy <= T and something is visible: step toward the nearest visible resource

The thresholds come from that arithmetic (2.5 energy per moving step), not from a sweep:
T = 5 covers two steps, T = 7.5 covers three.

output: results/lowfuel_commit_20261112.json
usage : python scripts/lowfuel_commit.py
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import THETA  # noqa: E402
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "2180000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
ARMS = {"A": 0.0, "B": 5.0, "C": 7.5}     # arm -> low-fuel threshold (0 disables the rule)
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
CUT = 50
BOOT, BLOCK, MDE = 10000, 8, 0.05
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_one(job) -> dict:
    family, seed, arm, apply_decay = job
    T = ARMS[arm]
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = overrides = 0
    while steps < TOTAL:
        if apply_decay and steps > 0 and steps % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        a = agent.act(obs)
        if T > 0 and obs.energy <= T and obs.visible_resources:
            x, y = obs.position
            e = min(obs.visible_resources,
                    key=lambda o: math.hypot(o.x - x, o.y - y))
            dx, dy = e.x - x, e.y - y
            d = math.hypot(dx, dy)
            if d > 1e-9:
                a = Action.move(dx / d * cfg.max_move_distance,
                                dy / d * cfg.max_move_distance)
                overrides += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "arm": arm, "alive": alive,
            "steps": int(steps), "death_step": None if alive else int(steps),
            "overrides": overrides}


def died(r: dict, cut: int) -> int:
    return int(r["death_step"] is not None and r["death_step"] < cut)


def boot(d: np.ndarray, rng) -> dict:
    n = len(d)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = d[idx].mean(axis=1)
    return {"mean": round(float(d.mean()), 4),
            "ci95": [round(float(np.percentile(m, 2.5)), 4),
                     round(float(np.percentile(m, 97.5)), 4)],
            "blocks": n // BLOCK,
            "block_values": [round(float(d[i:i + BLOCK].mean()), 4)
                             for i in range(0, n - n % BLOCK, BLOCK)]}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "lowfuel_commit_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, BAND + s, a, True) for f in FAMILIES for s in range(SEEDS) for a in ARMS]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)
        anchor = [p.get() for p in
                  [pool.apply_async(run_one, (("sparse_short5", ANCHOR_BAND + s, "A", False),))
                   for s in range(200)]]

    anchor_deaths = sum(1 for r in anchor if not r["alive"])
    lives = {(r["family"], r["seed"], r["arm"]): r for r in rows}
    rng = np.random.default_rng(20261121)
    fams, sig = {}, []
    for fam in FAMILIES:
        A = np.array([lives[(fam, BAND + s, "A")]["alive"] for s in range(SEEDS)], float)
        a50 = np.array([died(lives[(fam, BAND + s, "A")], CUT) for s in range(SEEDS)], float)
        entry = {"survival": {"A": round(float(A.mean()), 4)}, "delta": {},
                 "mortality50": {"A": round(float(a50.mean()), 4)}, "dose": {}}
        for arm in ("B", "C"):
            X = np.array([lives[(fam, BAND + s, arm)]["alive"] for s in range(SEEDS)], float)
            x50 = np.array([died(lives[(fam, BAND + s, arm)], CUT) for s in range(SEEDS)], float)
            entry["survival"][arm] = round(float(X.mean()), 4)
            entry["mortality50"][arm] = round(float(x50.mean()), 4)
            entry["dose"][arm] = round(float(np.mean(
                [lives[(fam, BAND + s, arm)]["overrides"] > 0 for s in range(SEEDS)])), 4)
            d = X - A
            b = boot(d, rng)
            b["pass"] = bool(b["ci95"][0] > 0 and b["mean"] >= MDE)
            b["harm"] = bool(boot(x50 - a50, rng)["ci95"][0] > 0)
            entry["delta"][arm] = b
        fams[fam] = entry

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(
        1 for r in rows if r["arm"] == "A" and not r["alive"]) >= 40)
    arms_ok = {arm: any(fams[f]["dose"][arm] >= 0.05 for f in FAMILIES) for arm in ("B", "C")}

    verdicts = {}
    for arm in ("B", "C"):
        hits = [f for f in FAMILIES if fams[f]["delta"][arm]["pass"]]
        harms = [f for f in FAMILIES if fams[f]["delta"][arm]["harm"]]
        d8 = fams["sparse_8"]["delta"][arm]
        shorts = [fams[f]["delta"][arm]["mean"] for f in ("sparse_short5", "sparse_short6")]
        signature = bool(d8["pass"] and all(d8["mean"] > s for s in shorts))
        if harms:
            v = "rule_burns_fuel"
        elif not arms_ok[arm]:
            v = "rule_never_fires"
        elif signature:
            v = "one_step_short_converted"
        elif hits:
            v = "family_split_" + "_".join(sorted(hits))
        else:
            v = "gap_not_cashed"
        verdicts[arm] = {"verdict": v, "hits": hits, "harms": harms,
                         "signature": signature, "fired": arms_ok[arm]}

    out = {"registry": "docs/910", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "arms": ARMS, "gamma": GAMMA, "cutoff": CUT, "mde": MDE,
           "lives": len(rows), "workers": int(os.environ.get("AXIS_WORKERS", "6")),
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT, "G1_pass": g1},
           "families": fams, "arms_judged": verdicts,
           "verdict": "device_invalid" if not g1 else
                      {a: verdicts[a]["verdict"] for a in ("B", "C")},
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv A %.3f B %.3f C %.3f | dB %+.3f %s | dC %+.3f %s | dose B %.2f C %.2f"
              % (fam, e["survival"]["A"], e["survival"]["B"], e["survival"]["C"],
                 e["delta"]["B"]["mean"], e["delta"]["B"]["ci95"],
                 e["delta"]["C"]["mean"], e["delta"]["C"]["ci95"],
                 e["dose"]["B"], e["dose"]["C"]))
    for arm in ("B", "C"):
        print("arm", arm, "->", verdicts[arm]["verdict"], "| hits", verdicts[arm]["hits"],
              "| harms", verdicts[arm]["harms"], "| signature", verdicts[arm]["signature"])
    print("anchor %d/%d | %.1fs" % (anchor_deaths, ANCHOR_EXPECT, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
