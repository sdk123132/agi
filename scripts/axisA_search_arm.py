"""docs/868: replace the oracle bearing with a non-oracle rule and see how much survives.

Three arms, same band, same seeds, same 15-step window, same trigger (nothing visible):
  A control   the agent's own policy (frontier_pick=cells), exactly as docs/861 and 865
  B oracle    one step toward the true nearest remaining resource  (reference, not a new claim)
  C inertia   one step along the current heading; if the last step did not move the body,
              rotate the heading 90 degrees.  Reads no resource coordinate at all.

C has no tunable parameter: heading starts at +x, the turn is always 90 degrees.  That is
deliberate - a rule with a knob would invite tuning after the fact.

output: results/axisA_search_arm_20261121.json
usage : python scripts/axisA_search_arm.py [--one FAMILY SEED ARM]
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
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "1860000"))
SEEDS = 200
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
ARMS = ("A", "B", "C")
K = 15
CUT = 50
BLOCK = 8
BOOT = 10000
MDE = 0.05
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_life(family: str, seed: int, arm: str) -> dict:
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, frontier_pick="cells")
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg.resources)
    heading = (1.0, 0.0)
    steps = meals = overrides = 0
    first_meal = None
    while steps < HORIZON and obs.alive:
        prev = obs.position
        a = agent.act(obs)
        if arm != "A" and steps < K and not obs.visible_resources:
            if arm == "B":
                live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
                if live:
                    x, y = obs.position
                    t = min(live, key=lambda r: math.hypot(r.x - x, r.y - y))
                    dx, dy = t.x - x, t.y - y
                    d = math.hypot(dx, dy)
                    if d > 1e-9:
                        a = Action.move(dx / d * cfg.max_move_distance,
                                        dy / d * cfg.max_move_distance)
                        overrides += 1
            else:
                a = Action.move(heading[0] * cfg.max_move_distance,
                                heading[1] * cfg.max_move_distance)
                overrides += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if arm == "C" and overrides and obs.position == prev:
            heading = (-heading[1], heading[0])
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= HORIZON and obs.alive)
    return {"alive": alive, "steps": steps,
            "death_step": None if alive else steps, "spawn": spawn,
            "meals": meals, "first_meal_step": first_meal, "overrides": overrides}


def cell(job) -> dict:
    family, seed = job
    return {"family": family, "seed": seed,
            "arms": {arm: run_life(family, seed, arm) for arm in ARMS}}


def died(life: dict, cut: int) -> int:
    return int(life["death_step"] is not None and life["death_step"] < cut)


def boot(diffs: np.ndarray, rng: np.random.Generator):
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    return (round(float(diffs.mean()), 4),
            [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)])


def main() -> int:
    if "--one" in sys.argv:
        i = sys.argv.index("--one")
        print(json.dumps(run_life(sys.argv[i + 1], int(sys.argv[i + 2]), sys.argv[i + 3])))
        return 0

    out_path = os.path.join(ROOT, "results",
                            "axisA_search_arm_20261121%s.json" % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, BAND + s) for f in FAMILIES for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=4)
        anchor = [p.get() for p in
                  [pool.apply_async(run_life, (FAMILIES[0], ANCHOR_BAND + s, "A"))
                   for s in range(SEEDS)]]

    anchor_deaths = sum(1 for a in anchor if not a["alive"])
    rng = np.random.default_rng(20261121)
    fam_out, total_a = {}, 0
    for fam in FAMILIES:
        fr = [r for r in rows if r["family"] == fam]
        n = len(fr)
        a50 = np.array([died(r["arms"]["A"], CUT) for r in fr], dtype=float)
        total_a += int(a50.sum())
        entry = {"lives_per_arm": n,
                 "mortality50": {x: round(sum(died(r["arms"][x], CUT) for r in fr) / n, 4)
                                 for x in ARMS},
                 "never_ate": {x: int(sum(1 for r in fr
                                          if r["arms"][x]["first_meal_step"] is None))
                               for x in ARMS},
                 "death_step_median": {}, "dose": {}, "delta": {}}
        for x in ARMS:
            ds = sorted(r["arms"][x]["death_step"] for r in fr
                        if r["arms"][x]["death_step"] is not None)
            entry["death_step_median"][x] = float(statistics.median(ds)) if ds else None
            entry["dose"][x] = round(sum(r["arms"][x]["overrides"] for r in fr) / (n * K), 4)
        for label, arm in (("C_minus_A", "C"), ("B_minus_A", "B")):
            # docs/868: the pre-registered convention is delta = control - arm (positive = the arm
            # kills fewer lives early), the same as docs/860.  The first run of this script had
            # the difference inverted, which made the oracle arm read as harmful.
            d = np.array([died(r["arms"]["A"], CUT) - died(r["arms"][arm], CUT) for r in fr],
                         dtype=float)
            mean, ci = boot(d, rng)
            blocks = [float(d[i:i + BLOCK].mean()) for i in range(0, n, BLOCK)]
            entry["delta"][label] = {"mean": mean, "ci95": ci, "blocks": len(blocks),
                                     "block_values": [round(x, 4) for x in blocks],
                                     "blocks_positive": int(sum(1 for v in blocks if v > 0))}
        ca, ba = entry["delta"]["C_minus_A"], entry["delta"]["B_minus_A"]
        entry["retention"] = (round(ca["mean"] / ba["mean"], 4) if ba["mean"] > 0
                              else "no_reference")
        entry["P1_pass"] = bool(ca["ci95"][0] > 0 and ca["mean"] >= MDE
                                and entry["dose"]["C"] >= 0.05)
        entry["P2_pass"] = bool(ba["ci95"][0] > 0 and ba["mean"] >= MDE
                                and entry["dose"]["B"] >= 0.05)
        entry["harmful"] = bool(ca["ci95"][1] < 0)
        entry["learnable_here"] = bool(entry["P1_pass"] and entry["P2_pass"]
                                       and isinstance(entry["retention"], float)
                                       and entry["retention"] >= 0.50)
        fam_out[fam] = entry

    meds = [v for f in FAMILIES for v in [fam_out[f]["death_step_median"]["A"]] if v]
    g1 = bool(total_a >= 40 and meds and 20 <= statistics.median(meds) <= 45)
    anchor_ok = anchor_deaths == ANCHOR_EXPECT

    learn = [f for f in FAMILIES if fam_out[f]["learnable_here"]]
    passes = [f for f in FAMILIES if fam_out[f]["P1_pass"]]
    harms = [f for f in FAMILIES if fam_out[f]["harmful"]]
    if not (g1 and anchor_ok):
        verdict = "device_invalid" if not g1 else "anchor_drift"
    elif len(learn) >= 2:
        verdict = "cliff_search_learnable"
    elif len(passes) >= 1:
        verdict = "partial_learnable"
    elif len(harms) >= 2:
        verdict = "search_harmful"
    else:
        verdict = "indeterminate"

    out = {"registry": "docs/868", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "arms": list(ARMS), "k_window": K, "cutoff": CUT, "mde": MDE,
           "lives": len(rows) * len(ARMS), "workers": int(os.environ.get("AXIS_WORKERS", "6")),
           "device": {"total_deaths_A": total_a,
                      "median_death_step_A": float(statistics.median(meds)) if meds else None,
                      "G1_pass": g1, "anchor_deaths": anchor_deaths,
                      "anchor_expected": ANCHOR_EXPECT, "anchor_pass": anchor_ok},
           "families": fam_out, "verdict": verdict,
           "seconds": round(time.time() - t0, 1),
           "seed_rows": [{"family": r["family"], "seed": r["seed"],
                          **{f"death_{x}": r["arms"][x]["death_step"] for x in ARMS},
                          **{f"meals_{x}": r["arms"][x]["meals"] for x in ARMS},
                          **{f"ovr_{x}": r["arms"][x]["overrides"] for x in ARMS},
                          "spawn": round(r["arms"]["A"]["spawn"], 4)} for r in rows]}
    out["comparison"] = {"arm": "inertia_first15", "control": "cells",
                         "anchor": CUT, "question_id": "death_race_at_cutoff"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fam_out[fam]
        ca, ba = e["delta"]["C_minus_A"], e["delta"]["B_minus_A"]
        print("%-14s mort50 A %.3f C %.3f B %.3f | C-A %+.4f [%+.4f,%+.4f] | B-A %+.4f | "
              "r %s | dose C %.3f B %.3f | P1 %s P2 %s"
              % (fam, e["mortality50"]["A"], e["mortality50"]["C"], e["mortality50"]["B"],
                 ca["mean"], ca["ci95"][0], ca["ci95"][1], ba["mean"], e["retention"],
                 e["dose"]["C"], e["dose"]["B"], e["P1_pass"], e["P2_pass"]))
    print("G1 deaths %d median %s | anchor %d (expect %d) | verdict %s | %.1fs"
          % (total_a, out["device"]["median_death_step_A"], anchor_deaths,
             ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
