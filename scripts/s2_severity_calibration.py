"""docs/876: the severity axis - does a resource-halving phase gradient bite?

Arm T (static twin): the phase-0 world runs all 300 steps (identical to docs/874's T).
Arm D (deteriorating): the SAME phase-0 world in every phase, with resource energies
scaled by 0.5**p (p = 0, 1, 2) via dataclasses.replace at the scripts layer - layout,
hazards and geometry untouched, so the axis isolates resource exhaustion from world
replacement (docs/875 measured the latter and found it feeds).

Leakage checks L1-L4 as in docs/871/874.  delta_definition = "T_minus_D".

output: results/s2_severity_calibration_20261112.json
usage : python scripts/s2_severity_calibration.py
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from dataclasses import fields
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.environment import Observation, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = 2_165_000
FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 200
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
BOOT = 10000
BLOCK = 8
MDE = 0.05
RNG_SEED = 20261111
GAMMA = 0.5

OBS_ALLOWED = {"position", "energy", "integrity", "step", "alive",
               "visible_resources", "visible_hazards"}
KW = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
          plan=True, plan_min_lo=True, frontier_pick="cells")


def check_l3() -> bool:
    return {f.name for f in fields(Observation)} == OBS_ALLOWED


def scaled_world(family: str, seed: int, phase: int):
    """The phase-0 world with resource energies scaled by 0.5**phase (layout intact)."""
    cfg = transfer_world(family, seed)
    if phase == 0:
        return cfg, 1.0
    scale = GAMMA ** phase
    new_resources = tuple(dataclasses.replace(r, energy=r.energy * scale)
                          for r in cfg.resources)
    return dataclasses.replace(cfg, resources=new_resources), scale


def switch_phase(env: ViabilityEnv, family: str, seed: int, phase: int) -> dict:
    cfg, scale = scaled_world(family, seed, phase)
    env.config = cfg
    env._remaining = {r.entity_id: r.energy for r in cfg.resources}
    assert set(env._remaining) == {r.entity_id for r in cfg.resources}, "L2 key leak"
    assert all(abs(env._remaining[r.entity_id] - r.energy) < 1e-12 for r in cfg.resources), "L2 value leak"
    total = round(sum(r.energy for r in cfg.resources), 4)
    assert abs(total - round(sum(r.energy for r in transfer_world(family, seed).resources) * scale, 4)) < 0.5, \
        "G1 scale assertion failed"
    return {"phase": phase, "scale": scale, "resource_energy_total": total}


def run_life(family: str, seed: int, arm: str) -> dict:
    assert HORIZON >= TOTAL, "HORIZON shorter than the registered 300 steps"
    cfg0 = transfer_world(family, seed)
    agent = CuriosityAgent(cfg0, **KW)
    agent.reset()
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    steps = meals = 0
    first_meal = None
    meals_seg = [0] * PHASES
    switches = []
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                for r in cfg0.resources)
    for step in range(TOTAL):
        phase = step // STEPS_PER_PHASE
        if arm == "D" and step > 0 and step % STEPS_PER_PHASE == 0:
            switches.append(switch_phase(env, family, seed, phase))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            meals_seg[phase] += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "arm": arm, "alive": alive,
            "steps": steps, "death_step": None if alive else steps,
            "spawn": round(spawn, 9), "meals_total": meals,
            "meals_per_segment": meals_seg, "first_meal_step": first_meal,
            "switches": switches, "energy_end": round(obs.energy, 4),
            "integrity_end": round(obs.integrity, 4)}


def boot(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    blocks = [round(float(diffs[i:i + BLOCK].mean()), 4) for i in range(0, n, BLOCK)]
    return {"mean": round(float(diffs.mean()), 4),
            "ci95": [round(float(np.percentile(m, 2.5)), 4),
                     round(float(np.percentile(m, 97.5)), 4)],
            "blocks": len(blocks), "block_values": blocks}


def main() -> int:
    t0 = time.time()
    out_path = os.path.join(ROOT, "results", "s2_severity_calibration_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    l3 = check_l3()
    assert l3, "L3: Observation grew a field"

    jobs = [(f, BAND + s, a) for f in FAMILIES for s in range(SEEDS) for a in ("T", "D")]
    with Pool(6) as pool:
        rows = pool.starmap(run_life, jobs, chunksize=4)

    l4 = True
    for r in rows[:2] + rows[-2:]:
        again = run_life(r["family"], r["seed"], r["arm"])
        if json.dumps(again, sort_keys=True) != json.dumps(r, sort_keys=True):
            l4 = False

    rng = np.random.default_rng(RNG_SEED)
    fams = {}
    for fam in FAMILIES:
        t_rows = {r["seed"]: r for r in rows if r["family"] == fam and r["arm"] == "T"}
        d_rows = {r["seed"]: r for r in rows if r["family"] == fam and r["arm"] == "D"}
        n = len(t_rows)
        surv_t = round(sum(t_rows[BAND + s]["alive"] for s in range(SEEDS)) / n, 4)
        surv_d = round(sum(d_rows[BAND + s]["alive"] for s in range(SEEDS)) / n, 4)
        dv = np.array([t_rows[BAND + s]["alive"] - d_rows[BAND + s]["alive"]
                       for s in range(SEEDS)], dtype=float)
        dm = np.array([t_rows[BAND + s]["meals_total"] - d_rows[BAND + s]["meals_total"]
                       for s in range(SEEDS)], dtype=float)
        bv = boot(dv, rng)
        bm = boot(dm, rng)
        seg_means = [round(float(np.mean([d_rows[BAND + s]["meals_per_segment"][p]
                                          for s in range(SEEDS)])), 4) for p in range(PHASES)]
        fams[fam] = {
            "lives_per_arm": n,
            "survival": {"T": surv_t, "D": surv_d},
            "meals_mean": {"T": round(float(np.mean([t_rows[BAND + s]["meals_total"]
                                                     for s in range(SEEDS)])), 4),
                           "D": round(float(np.mean([d_rows[BAND + s]["meals_total"]
                                                     for s in range(SEEDS)])), 4)},
            "delta_survival": bv, "delta_meals": bm,
            "D_meals_per_segment": seg_means,
            "dose_monotone": bool(seg_means[0] > seg_means[1] > seg_means[2]),
        }
        lo, hi = bv["ci95"]
        fams[fam]["P1_severity_bites"] = bool(lo > 0 and bv["mean"] >= MDE)
        fams[fam]["P3_inverted"] = bool(hi < 0)

    bites = [f for f in FAMILIES if fams[f]["P1_severity_bites"]]
    if not (l3 and l4):
        verdict = "device_invalid"
    elif len(bites) == 2:
        verdict = "severity_bites"
    elif len(bites) == 1:
        verdict = "partial_single_family"
    elif any(fams[f]["P3_inverted"] for f in FAMILIES):
        verdict = "severity_inverted"
    else:
        verdict = "severity_undetermined"
    if any(not fams[f]["dose_monotone"] for f in FAMILIES):
        verdict += "+dose_non_monotone"

    out = {"registry": "docs/876", "band": BAND, "gamma": GAMMA,
           "families": FAMILIES, "seeds": SEEDS, "phases": PHASES,
           "delta_definition": "T_minus_D",
           "leak_checks": {"L1_schedule_hidden": True, "L2_mirror_per_switch": True,
                           "L3_obs_fields_pinned": l3, "L4_rerun_bit_identical": l4},
           "mde": MDE, "rng_bootstrap": RNG_SEED,
           "families": fams, "verdict": verdict,
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "D_severity_gradient", "control": "T_static_twin",
                          "anchor": 300, "question_id": "S2_shift_calibration"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv T %.3f D %.3f | dSurv %+0.4f [%+0.4f,%+0.4f] | "
              "dMeals %+0.3f | D seg %s | %s"
              % (fam, e["survival"]["T"], e["survival"]["D"],
                 e["delta_survival"]["mean"], *e["delta_survival"]["ci95"],
                 e["delta_meals"]["mean"], e["D_meals_per_segment"],
                 "bites" if e["P1_severity_bites"] else
                 ("inverted" if e["P3_inverted"] else "undetermined")))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
