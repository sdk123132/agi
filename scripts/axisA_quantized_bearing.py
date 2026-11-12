"""docs/894: quantized bearing - correlation versus precision adjudicated.

Arms: A control; B_sigma for sigma in {0, 15, 45, 90} degrees.  Each bearing arm
walks toward the true nearest remaining resource (identical to docs/860's B) with
the bearing vector rotated by a per-step N(0, sigma) angle drawn from a per-life
default_rng(life_seed) - deterministic and replayable; sigma=0 degenerates exactly
to the plain bearing because normal(0, 0) returns 0.0, so B0 doubles as the
third-band replication anchor (P1).

delta_definition = "A_minus_Bsigma" (control minus arm, docs/860 wording).
output: results/axisA_quantized_bearing_20261112.json
usage : python scripts/axisA_dose_response.py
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

BAND = 1_866_000
SEEDS = 200
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
SIGMA = {"B_cont": 0.0}
ARMS = ("A", "B_cont", "B_q45", "B_q90")
GRID = {"B_q45": math.pi / 4, "B_q90": math.pi / 2}
K = 15
CUT = 50
BLOCK = 8
BOOT = 10000
MDE = 0.05

ANCHOR_BAND = 2_150_000
ANCHOR_EXPECT = 36


def run_life(family: str, seed: int, arm: str) -> dict:
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, frontier_pick="cells")
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                for r in cfg.resources)
    grid = GRID.get(arm)
    steps = meals = overrides = 0
    first_meal = None
    angles = []
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        if arm != "A" and steps < K and not obs.visible_resources:
            live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
            if live:
                x, y = obs.position
                t = min(live, key=lambda r: math.hypot(r.x - x, r.y - y))
                dx, dy = t.x - x, t.y - y
                d = math.hypot(dx, dy)
                if d > 1e-9:
                    ux, uy = dx / d, dy / d
                    theta = math.atan2(uy, ux)
                    if grid is not None:
                        theta = round(theta / grid) * grid
                        angles.append(round(math.degrees(theta), 4))
                    a = Action.move(math.cos(theta) * cfg.max_move_distance,
                                    math.sin(theta) * cfg.max_move_distance)
                    overrides += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= HORIZON and obs.alive)
    return {"family": family, "seed": seed, "arm": arm,
            "alive": alive, "steps": steps,
            "death_step": None if alive else steps,
            "spawn": round(spawn, 9), "meals": meals,
            "first_meal_step": first_meal, "overrides": overrides,
            "angles": angles,
            "energy_end": round(obs.energy, 4), "integrity_end": round(obs.integrity, 4)}


def died(life: dict, cut: int) -> int:
    return int(life["death_step"] is not None and life["death_step"] < cut)


def boot(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    blocks = [round(float(diffs[i:i + BLOCK].mean()), 4) for i in range(0, n, BLOCK)]
    return {"mean": round(float(diffs.mean()), 4),
            "ci95": [round(float(np.percentile(m, 2.5)), 4),
                     round(float(np.percentile(m, 97.5)), 4)],
            "blocks": len(blocks), "block_values": blocks}


def cell(job) -> dict:
    family, seed, arm = job
    return run_life(family, seed, arm)


def main() -> int:
    t0 = time.time()
    out_path = os.path.join(ROOT, "results", "axisA_quantized_bearing_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    jobs = [(f, BAND + s, a) for f in FAMILIES for s in range(SEEDS) for a in ARMS]
    with Pool(6) as pool:
        rows = pool.map(cell, jobs, chunksize=4)
        anchor = [pool.apply_async(cell, ((("sparse_short5", ANCHOR_BAND + s, "A")),))
                  for s in range(SEEDS)]
        anchor_rows = [h.get() for h in anchor]

    anchor_deaths = sum(1 for r in anchor_rows if not r["alive"])
    anchor_ok = anchor_deaths == ANCHOR_EXPECT

    lives = {(r["family"], r["seed"], r["arm"]): r for r in rows}
    fams = {}
    for fi, fam in enumerate(FAMILIES):
        frows = {a: [lives[(fam, BAND + s, a)] for s in range(SEEDS)] for a in ARMS}
        n = SEEDS
        a_vec = np.array([died(r, CUT) for r in frows["A"]], dtype=float)
        mort = {a: round(float(np.mean([died(r, CUT) for r in frows[a]])), 4) for a in ARMS}
        deltas = {}
        for ai, a in enumerate(ARMS):
            if a == "A":
                continue
            b_vec = np.array([died(r, CUT) for r in frows[a]], dtype=float)
            deltas[a] = boot(a_vec - b_vec, np.random.default_rng([20261112, fi, ai]))
        d0 = deltas["B_cont"]["mean"]
        curve = {}
        for a in ("B_q45", "B_q90"):
            if d0 <= 0:
                curve[a] = {"r": None, "verdict": "no_reference"}
                continue
            r = round(deltas[a]["mean"] / d0, 4)
            lo, hi = deltas[a]["ci95"]
            half = 0.5 * d0
            thr = "retains_majority" if lo >= half else \
                  "loses_majority" if hi <= half else "indeterminate"
            curve[a] = {"r": r, "ci95": deltas[a]["ci95"], "verdict": thr}
        rates = {a: round(sum(r["overrides"] for r in frows[a]) / (n * K), 4)
                 for a in ARMS if a != "A"}
        fams[fam] = {
            "lives_per_arm": n, "mortality50": mort,
            "dose_rates": rates, "deltas": deltas, "retention_curve": curve,
            "first_meal_median": {
                a: (lambda v: float(statistics.median(v)) if v else None)(
                    [r["first_meal_step"] for r in frows[a] if r["first_meal_step"] is not None])
                for a in ARMS},
        }

    b0_hits = [f for f in FAMILIES
               if fams[f]["deltas"]["B_cont"]["mean"] >= MDE
               and fams[f]["deltas"]["B_cont"]["ci95"][0] > 0]
    g1_deaths = sum(fams[f]["mortality50"]["A"] for f in FAMILIES) * SEEDS
    if not (anchor_ok and len(b0_hits) >= 2):
        verdict = "device_invalid"
    else:
        q45_ok = sum(1 for f in FAMILIES
                     if fams[f]["retention_curve"]["B_q45"].get("verdict") == "retains_majority")
        q90_ok = sum(1 for f in FAMILIES
                     if fams[f]["retention_curve"]["B_q90"].get("verdict") == "retains_majority")
        q45_lose = sum(1 for f in FAMILIES
                       if fams[f]["retention_curve"]["B_q45"].get("verdict") == "loses_majority")
        if q45_ok >= 2 and q90_ok >= 2:
            verdict = "quantization_free"
        elif q45_ok >= 2 and q90_ok < 2:
            verdict = "coarse_floor"
        elif q45_lose >= 2:
            verdict = "quantization_costs"
        else:
            verdict = "indeterminate"

    out = {"registry": "docs/894", "band": BAND, "families": FAMILIES,
           "seeds": SEEDS, "grids": {k: math.degrees(v) for k, v in GRID.items()}, "k_window": K, "cutoff": CUT,
           "delta_definition": "A_minus_Bq",
           "mde": MDE, "rng_bootstrap": "default_rng([20261112, fam_idx, arm_idx])",
           "device": {"anchor_band": ANCHOR_BAND, "anchor_deaths": anchor_deaths,
                      "anchor_expected": ANCHOR_EXPECT, "anchor_pass": anchor_ok,
                      "b0_cliff_families": b0_hits,
                      "G1_pass": bool(g1_deaths >= 40)},
           "families": fams, "verdict": verdict,
           "expected_verdict": "quantization_free",
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "bearing_quantized_first15", "control": "control",
                          "anchor": CUT, "question_id": "bearing_quantized"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = fams[fam]
        rs = " ".join("r%s=%s" % (a[1:], e["retention_curve"][a].get("r"))
                      for a in ("B_q45", "B_q90"))
        print("%-14s mort A %.3f %s | %s"
              % (fam, e["mortality50"]["A"],
                 " ".join("%s %+.3f" % (a, e["deltas"][a]["mean"]) for a in ("B_cont", "B_q45", "B_q90")),
                 rs))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
