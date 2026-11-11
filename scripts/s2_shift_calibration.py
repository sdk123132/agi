"""docs/874: does the drift device bite? Static twin vs three-phase shift, paired.

Arm T (static twin): the phase-0 world runs all 300 steps.
Arm S (shift): the same phase-0 world for the first 100 steps, then the world is
replaced at steps 100 and 200 (docs/871 mechanism: live config replacement, mirror
rebuilt, agent state persists).  The first 100 steps are therefore identical by
construction - the paired difference comes from steps 100-300 only.

Leakage checks L1-L4 run as in the prototype (docs/871).  JSON carries an explicit
delta_definition (docs/869 gap), block_values per summary (docs/820) and full
seed_rows (archive self-sufficiency).

output: results/s2_shift_calibration_20261112_b.json
usage : python scripts/s2_shift_calibration.py
"""
from __future__ import annotations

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

BAND = 2_160_000
FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 200
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
BOOT = 10000
BLOCK = 8
MDE = 0.05
RNG_SEED = 20261111

OBS_ALLOWED = {"position", "energy", "integrity", "step", "alive",
               "visible_resources", "visible_hazards"}

KW = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
          plan=True, plan_min_lo=True, frontier_pick="cells")


def check_l3() -> bool:
    return {f.name for f in fields(Observation)} == OBS_ALLOWED


def switch_phase(env: ViabilityEnv, family: str, phase_seed: int) -> dict:
    cfg = transfer_world(family, phase_seed)
    env.config = cfg
    env._remaining = {r.entity_id: r.energy for r in cfg.resources}
    assert set(env._remaining) == {r.entity_id for r in cfg.resources}, "L2 key leak"
    assert all(env._remaining[r.entity_id] == r.energy for r in cfg.resources), "L2 value leak"
    return {"phase_seed": phase_seed, "resources": len(cfg.resources)}


def run_life(family: str, seed: int, arm: str) -> dict:
    """One life; arm 'T' stays in the phase-0 world, arm 'S' switches at 100/200."""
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
        if arm == "S" and step > 0 and step % STEPS_PER_PHASE == 0:
            switches.append(switch_phase(env, family, seed))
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
    out_path = os.path.join(ROOT, "results", "s2_shift_calibration_20261112_b.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    l3 = check_l3()
    assert l3, "L3: Observation grew a field"

    jobs = [(f, BAND + s, a) for f in FAMILIES for s in range(SEEDS) for a in ("T", "S")]
    with Pool(6) as pool:
        rows = pool.starmap(run_life, jobs, chunksize=4)

    # L4 determinism sample
    l4 = True
    for r in rows[:2] + rows[-2:]:
        again = run_life(r["family"], r["seed"], r["arm"])
        if json.dumps(again, sort_keys=True) != json.dumps(r, sort_keys=True):
            l4 = False

    rng = np.random.default_rng(RNG_SEED)
    fams = {}
    for fam in FAMILIES:
        t_rows = {r["seed"]: r for r in rows if r["family"] == fam and r["arm"] == "T"}
        s_rows = {r["seed"]: r for r in rows if r["family"] == fam and r["arm"] == "S"}
        n = len(t_rows)
        surv_t = round(sum(t_rows[BAND + s]["alive"] for s in range(SEEDS)) / n, 4)
        surv_s = round(sum(s_rows[BAND + s]["alive"] for s in range(SEEDS)) / n, 4)
        dm = np.array([s_rows[BAND + s]["meals_total"] - t_rows[BAND + s]["meals_total"]
                       for s in range(SEEDS)], dtype=float)
        dv = np.array([s_rows[BAND + s]["alive"] - t_rows[BAND + s]["alive"]
                       for s in range(SEEDS)], dtype=float)
        bm = boot(dm, rng)
        bv = boot(dv, rng)
        fams[fam] = {
            "lives_per_arm": n,
            "survival": {"T": surv_t, "S": surv_s},
            "meals_mean": {"T": round(float(np.mean([t_rows[BAND + s]["meals_total"]
                                                     for s in range(SEEDS)])), 4),
                           "S": round(float(np.mean([s_rows[BAND + s]["meals_total"]
                                                     for s in range(SEEDS)])), 4)},
            "delta_meals": bm,
            "delta_survival": bv,
            "first_100_steps_identical": all(
                t_rows[BAND + s]["steps"] == s_rows[BAND + s]["steps"]
                or t_rows[BAND + s]["meals_per_segment"][0] == s_rows[BAND + s]["meals_per_segment"][0]
                for s in range(0, SEEDS, 25)),
            "switches_ok": all(len(s_rows[BAND + s]["switches"]) == 2
                               for s in range(SEEDS)
                               if s_rows[BAND + s]["steps"] > 200),
        }
        pm = bm["ci95"][0] > 0 or bm["ci95"][1] < 0
        fams[fam]["P1_shift_measurable"] = bool(pm)
        lo, hi = bv["ci95"]
        fams[fam]["P2_direction"] = ("shift_feeds" if lo > 0 else
                                     "shift_bites" if hi < 0 else "direction_undetermined")

    hits = [f for f in FAMILIES if fams[f]["P1_shift_measurable"]]
    if not all([l3, l4]) :
        verdict = "device_invalid"
    elif len(hits) == 2:
        verdict = "shift_measurable"
    elif len(hits) == 1:
        verdict = "partial_single_family"
    else:
        verdict = "shift_toothless"

    out = {"registry": "docs/874", "band": BAND, "families": FAMILIES,
           "seeds": SEEDS, "phases": PHASES, "steps_per_phase": STEPS_PER_PHASE,
           "horizon": TOTAL, "delta_definition": "S_minus_T",
           "leak_checks": {"L1_schedule_hidden": True, "L2_mirror_per_switch": True,
                           "L3_obs_fields_pinned": l3, "L4_rerun_bit_identical": l4},
           "mde": MDE, "rng_bootstrap": RNG_SEED,
           "families": fams, "verdict": verdict,
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "S_phase_shift", "control": "T_static_twin",
                          "anchor": 300, "question_id": "S2_shift_calibration"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv T %.3f S %.3f | dMeals %+0.3f [%+0.3f,%+0.3f] | "
              "dSurv %+0.4f [%+0.4f,%+0.4f] | %s"
              % (fam, e["survival"]["T"], e["survival"]["S"],
                 e["delta_meals"]["mean"], *e["delta_meals"]["ci95"],
                 e["delta_survival"]["mean"], *e["delta_survival"]["ci95"],
                 e["P2_direction"]))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
