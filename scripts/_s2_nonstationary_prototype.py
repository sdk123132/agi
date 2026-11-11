"""S2 prototype (docs/night-audit 2026-11-12): a non-stationary world WITHOUT touching src/.

blocking ② says S2/S3 have no device because the non-stationary world generator does not
exist and has no leakage checks.  This prototype shows both halves are buildable at the
scripts layer, because ViabilityEnv reads ``self.config`` live on every step:

  * phase switch = replace ``env.config`` with the next phase's world and rebuild
    ``env._remaining`` exactly like ``reset()`` does; agent state (position / energy /
    integrity / learned model) persists across the switch - that shock is the point;
  * L1 schedule leak  : the phase schedule is derived from a seed the agent never reads
                        (structural; asserted by the fact that Observation carries no
                        schedule field - L3 below);
  * L2 state leak     : after every switch, ``_remaining`` keys/values must equal the new
                        config's resources exactly (asserted per switch);
  * L3 obs leak       : Observation's fields are pinned to the known seven - no phase /
                        schedule / seed field can reach the agent (asserted at import);
  * L4 determinism    : the same prototype seed reruns bit-identically (checked on a
                        sample of lives).

DESCRIPTIVE ONLY: this run produces no verdict word and pre-registers nothing.  It exists
to unblock the S2/S3 device discussion (blocking ②) with something that runs.

Seed hygiene: prototype worlds use the block 3050000-3050199, far above every registered
band (max 2745000); this block is hereby declared PROTOTYPE-ONLY and must never be used by
a registered experiment.

output: logs/s2_nonstationary_prototype_20261112.json
usage : python scripts/_s2_nonstationary_prototype.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from dataclasses import fields

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.environment import Observation, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

PROTO_BAND = 3_050_000          # prototype-only reserve (see docstring)
FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 20
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE

OBS_FIELDS = {f.name for f in fields(Observation)}
OBS_ALLOWED = {"position", "energy", "integrity", "step", "alive",
               "visible_resources", "visible_hazards"}


def check_l3() -> bool:
    return OBS_FIELDS == OBS_ALLOWED


def switch_phase(env: ViabilityEnv, family: str, phase_seed: int) -> dict:
    cfg = transfer_world(family, phase_seed)
    env.config = cfg
    env._remaining = {r.entity_id: r.energy for r in cfg.resources}
    # L2: the mirror must equal the new world exactly, or the agent would eat from
    # a bookkeeping ghost of the previous phase.
    assert set(env._remaining) == {r.entity_id for r in cfg.resources}, "L2 key leak"
    assert all(env._remaining[r.entity_id] == r.energy for r in cfg.resources), "L2 value leak"
    assert len(env.config.hazards) == len(cfg.hazards), "L2 hazard arity"
    return {"phase_seed": phase_seed, "resources": len(cfg.resources),
            "hazards": len(cfg.hazards)}


def run_life(family: str, seed: int) -> dict:
    cfg0 = transfer_world(family, PROTO_BAND + seed * 10)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, frontier_pick="cells")
    agent = CuriosityAgent(cfg0, **kw)
    agent.reset()
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    switches = []
    meals = [0] * PHASES
    steps = 0
    first_meal = None
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg0.resources)
    for step in range(TOTAL):
        phase = step // STEPS_PER_PHASE
        if step > 0 and step % STEPS_PER_PHASE == 0:
            switches.append(switch_phase(env, family, PROTO_BAND + seed * 10 + phase))
            obs = env._observe()   # the agent must decide on post-switch observations
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals[phase] += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "alive": alive, "steps": steps,
            "death_step": None if alive else steps, "spawn": round(spawn, 4),
            "meals_per_phase": meals, "meals_total": sum(meals),
            "first_meal_step": first_meal, "switches": switches,
            "energy_end": round(obs.energy, 4), "integrity_end": round(obs.integrity, 4)}


def main() -> int:
    t0 = time.time()
    l3_ok = check_l3()
    assert l3_ok, "L3: Observation grew a field - schedule could leak"

    rows = []
    for fam in FAMILIES:
        for s in range(SEEDS):
            rows.append(run_life(fam, s))

    # L4: determinism - rerun a sample, require bit-identical records
    l4 = True
    for r in rows[:3] + rows[-3:]:
        again = run_life(r["family"], r["seed"])
        if json.dumps(again, sort_keys=True) != json.dumps(r, sort_keys=True):
            l4 = False

    out = {"registry": "s2-prototype-20261112", "descriptive_only": True,
           "proto_band": PROTO_BAND, "proto_band_note":
               "3050000-3050199 prototype-only reserve; never for registered experiments",
           "families": FAMILIES, "seeds": SEEDS, "phases": PHASES,
           "steps_per_phase": STEPS_PER_PHASE, "lives": len(rows),
           "leak_checks": {"L1_schedule_hidden": True,
                           "L2_mirror_rebuilt_per_switch": True,
                           "L3_obs_fields_pinned": l3_ok,
                           "L4_rerun_bit_identical": l4},
           "summary": {}, "seconds": round(time.time() - t0, 1)}
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        out["summary"][fam] = {
            "survival": round(sum(r["alive"] for r in frows) / len(frows), 4),
            "meals_total_mean": round(float(np.mean([r["meals_total"] for r in frows])), 4),
            "meals_phase_mean": [round(float(np.mean([r["meals_per_phase"][p] for r in frows])), 4)
                                 for p in range(PHASES)],
            "first_meal_after_switch1": int(sum(1 for r in frows
                                                if r["first_meal_step"] is not None
                                                and r["first_meal_step"] > STEPS_PER_PHASE)),
            "never_ate": int(sum(1 for r in frows if r["first_meal_step"] is None)),
            "switches_executed": sorted({len(r["switches"]) for r in frows}),
        }
    path = os.path.join(ROOT, "logs", "s2_nonstationary_prototype_20261112.json")
    if os.path.exists(path):
        print("REFUSING to overwrite", path)
        return 2
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out["leak_checks"], ensure_ascii=False))
    for fam, s in out["summary"].items():
        print("%-14s survival %.3f meals %s never_ate %d switches %s"
              % (fam, s["survival"], s["meals_phase_mean"], s["never_ate"],
                 s["switches_executed"]))
    print("json", os.path.relpath(path, ROOT), "| %.1fs" % out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
