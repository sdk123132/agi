"""docs/916: move the trigger earlier instead of changing the action.

docs/915 measured that the door shuts a median of nineteen to twenty one steps before death in
the short families and ten in sparse eight, while the rules of docs/911 and 913 only fired at
energy five to seven and a half, roughly two to three steps from the end.  If being late is the
whole story, the same action at a higher threshold should behave differently.

  A  baseline
  B  energy <= 25, walk toward the nearest visible resource
  C  energy <= 35, same

Harm is implemented exactly as registered this time: an early-mortality rise of at least five
hundredths with the interval's lower bound above zero (docs/911's runner dropped the magnitude
condition and had to be corrected afterwards).

output: results/threshold_forward_20261112.json
usage : python scripts/threshold_forward.py
"""
from __future__ import annotations

import json
import math
import os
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

BAND = int(os.environ.get("AXIS_BAND", "2183000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
ARMS = {"A": 0.0, "B": 25.0, "C": 35.0}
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
            e = min(obs.visible_resources, key=lambda o: math.hypot(o.x - x, o.y - y))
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
                            "threshold_forward_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
    L = {(r["family"], r["seed"], r["arm"]): r for r in rows}
    rng = np.random.default_rng(20261121)
    fams, judged = {}, {}
    for fam in FAMILIES:
        alive = {a: np.array([L[(fam, BAND + s, a)]["alive"] for s in range(SEEDS)], float)
                 for a in ARMS}
        m50 = {a: np.array([died(L[(fam, BAND + s, a)], CUT) for s in range(SEEDS)], float)
               for a in ARMS}
        e = {"survival": {a: round(float(alive[a].mean()), 4) for a in ARMS},
             "mortality50": {a: round(float(m50[a].mean()), 4) for a in ARMS},
             "dose": {a: round(float(np.mean([L[(fam, BAND + s, a)]["overrides"] > 0
                                              for s in range(SEEDS)])), 4) for a in ("B", "C")},
             "overrides_median": {a: float(np.median([L[(fam, BAND + s, a)]["overrides"]
                                                      for s in range(SEEDS)]))
                                  for a in ("B", "C")},
             "delta": {}, "harm": {}}
        for arm in ("B", "C"):
            d = boot(alive[arm] - alive["A"], rng)
            d["pass"] = bool(d["ci95"][0] > 0 and d["mean"] >= MDE)
            e["delta"][arm] = d
            h = boot(m50[arm] - m50["A"], rng)
            e["harm"][arm] = bool(h["mean"] >= MDE and h["ci95"][0] > 0)
            e.setdefault("harm_detail", {})[arm] = h
        fams[fam] = e

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(
        1 for r in rows if r["arm"] == "A" and not r["alive"]) >= 40)
    fired = {a: any(fams[f]["dose"][a] >= 0.05 for f in FAMILIES) for a in ("B", "C")}
    passes = {a: [f for f in FAMILIES if fams[f]["delta"][a]["pass"]] for a in ("B", "C")}
    harms = {a: [f for f in FAMILIES if fams[f]["harm"][a]] for a in ("B", "C")}

    for arm in ("B", "C"):
        if harms[arm]:
            v = "rule_burns_fuel"
        elif not fired[arm]:
            v = "rule_never_fires"
        elif passes[arm]:
            v = "timing_confirmed"
        else:
            v = "no_effect_at_this_threshold"
        judged[arm] = {"verdict": v, "passes": passes[arm], "harms": harms[arm],
                       "fired": fired[arm]}

    if not g1:
        verdict = "device_invalid"
    elif passes["B"] or passes["C"]:
        verdict = "timing_confirmed"
    elif not (fired["B"] or fired["C"]):
        verdict = "rule_never_fires"
    else:
        verdict = "action_refuted"

    out = {"registry": "docs/916", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "arms": ARMS, "gamma": GAMMA, "cutoff": CUT, "mde": MDE, "lives": len(rows),
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT, "G1_pass": g1},
           "families": fams, "arms_judged": judged, "verdict": verdict,
           "seconds": round(time.time() - t0, 1), "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv A %.3f B %.3f C %.3f | dB %+.3f %s | dC %+.3f %s | dose B %.2f C %.2f | harm B %s C %s"
              % (fam, e["survival"]["A"], e["survival"]["B"], e["survival"]["C"],
                 e["delta"]["B"]["mean"], e["delta"]["B"]["ci95"],
                 e["delta"]["C"]["mean"], e["delta"]["C"]["ci95"],
                 e["dose"]["B"], e["dose"]["C"], e["harm"]["B"], e["harm"]["C"]))
    for arm in ("B", "C"):
        print("arm", arm, "->", judged[arm]["verdict"], "| passes", judged[arm]["passes"],
              "| harms", judged[arm]["harms"])
    print("anchor %d/%d | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
