"""docs/1033 device library: the docs/1028 drift device extended with a
reset-per-phase arm and recording-only replenishment cells.

Base protocol (docs/1028 section 2, verbatim semantics, new band and n):
3 phases x 100 steps; the phase-p world is a FRESH transfer_world(family,
seed_p) draw (seed_p = 2170000 + p*1600 + s; stride is band bookkeeping only);
at steps 100/200 env.config is replaced live, _remaining is rebuilt exactly
like reset(), the agent's state (position / energy / integrity / learned
model) persists across the switch; the post-switch observation is generated
BEFORE the agent decides.

Cells (docs/1033 section 3):
  v015_S / v014_S : the adopted and previous mainline baselines under S
  oracle_S        : full-information myopic oracle, decision tree copied
                    line-for-line from scripts/floor_feasibility.oracle_episode
                    via the docs/1028 device (faithfulness gate P0.8)
  v015r_S         : reset-per-phase arm (docs/1033 s2.2) - at EVERY switch the
                    current agent object is discarded and a brand-new
                    CuriosityAgent(env.config, **v0.15 kwargs) is constructed
                    (its __init__ ends in reset(), so all learned state is
                    empty); the environment body (position/energy/integrity)
                    is NOT touched.  A `resets` manifest per life records
                    phase, phase_seed, energy before/after the switch (body
                    continuity) and the new config's resource-position digest
                    (must equal the switch manifest's - the fresh agent really
                    got the new phase world).
  v015_R / v014_R : recording-only replenishment cells (docs/1033 s2.3) - the
                    R protocol re-installs the PHASE-0 world at every switch
                    (same seed = the docs/874-875 same-seed semantics), so the
                    config digests are identical across switches (the
                    "replenishment fingerprint").  Same seeds as phase 0 =>
                    zero new band consumption.  NO gates, no verdict words.

No T cells this round (docs/1033 s2.1 declared before the run).

This file extends the docs/1028 device; scripts/s2formal1028_device.py, the
prototype scripts/_s2_nonstationary_prototype.py and every earlier S2 script
(874/875/880/885-925 lines) are NOT modified.

Leakage checks L1-L7 are re-adapted in docs/1033 section 4 BEFORE any run
(L6 -> L6r reset-vs-carry + L6-R R-vs-S first-100-step digest identity; there
are no T cells, so the 1028 T/S comparison does not apply this round).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from dataclasses import fields

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent, GRID_N  # noqa: E402
from viability_agi.environment import (  # noqa: E402
    Action, ActionType, Observation, ViabilityEnv)
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = 2_170_000            # docs/1033 registered band segment start
PHASE_STRIDE = 1600         # band bookkeeping only, not a device change
FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 1600
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
HORIZON = TOTAL             # == curiosity_exploration.HORIZON (asserted below)

V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
V015 = dict(V014, harvest_first=True)
ARMS = {"v014": V014, "v015": V015, "v015r": V015}
CELLS = ("v015_S", "v014_S", "oracle_S", "v015r_S", "v015_R", "v014_R")

OBS_ALLOWED = {"position", "energy", "integrity", "step", "alive",
               "visible_resources", "visible_hazards"}
FORBIDDEN_INFO_SUBSTRINGS = ("phase", "schedule", "seed", "gamma", "switch")


def check_l3() -> bool:
    return {f.name for f in fields(Observation)} == OBS_ALLOWED


def phase_seed(seed: int, phase: int) -> int:
    return BAND + phase * PHASE_STRIDE + seed


def _world_digest(cfg) -> dict:
    """L7 change manifest: what exactly changed at a switch."""
    return {
        "n_resources": len(cfg.resources),
        "n_hazards": len(cfg.hazards),
        "res_positions_sha": hashlib.sha1(
            json.dumps([[r.entity_id, round(r.x, 6), round(r.y, 6)]
                        for r in sorted(cfg.resources, key=lambda r: r.entity_id)],
                       sort_keys=True).encode()).hexdigest()[:12],
        "res_energies_sha": hashlib.sha1(
            json.dumps([[r.entity_id, round(float(r.energy), 6)]
                        for r in sorted(cfg.resources, key=lambda r: r.entity_id)],
                       sort_keys=True).encode()).hexdigest()[:12],
    }


def switch_phase(env: ViabilityEnv, family: str, pseed: int) -> dict:
    """871 mechanism verbatim + L7 generator-fidelity assertions (docs/1028 s4,
    re-declared in docs/1033 s4; for R cells pseed is the phase-0 seed, so the
    manifest being identical across switches IS the replenishment fingerprint).
    """
    assert transfer_world.__module__ == "viability_agi.perturbations", "L7 generator provenance"
    cfg = transfer_world(family, pseed)
    recomputed = transfer_world(family, pseed)
    fa = (type(cfg).__name__, cfg.resources, cfg.hazards,
          cfg.passive_energy_cost, cfg.move_energy_cost, cfg.max_energy,
          cfg.forage_energy_gain, cfg.interaction_radius, cfg.max_move_distance)
    fb = (type(recomputed).__name__, recomputed.resources, recomputed.hazards,
          recomputed.passive_energy_cost, recomputed.move_energy_cost,
          recomputed.max_energy, recomputed.forage_energy_gain,
          recomputed.interaction_radius, recomputed.max_move_distance)
    assert fa == fb, "L7 generator not deterministic for the phase seed"
    env.config = cfg
    env._remaining = {r.entity_id: r.energy for r in cfg.resources}
    # L2: the mirror must equal the new world exactly (prototype assertion verbatim)
    assert set(env._remaining) == {r.entity_id for r in cfg.resources}, "L2 key leak"
    assert all(env._remaining[r.entity_id] == r.energy for r in cfg.resources), "L2 value leak"
    assert len(env.config.hazards) == len(cfg.hazards), "L2 hazard arity"
    m = _world_digest(cfg)
    m.update({"phase_seed": pseed, "resources": len(cfg.resources),
              "hazards": len(cfg.hazards)})
    return m


def _oracle_pick(env: ViabilityEnv, s) -> Action:
    """Line-for-line copy of floor_feasibility.oracle_episode's per-step decision
    (identical text to the docs/1028 device's copy; P0.8 re-proves the copy)."""
    safety = 2.0
    cfg = env.config

    def net_gain(rid: str, energy: float) -> float:
        cap = cfg.max_energy - energy
        return min(env.resource_remaining(rid), cfg.forage_energy_gain, cap)

    def path_clear(x: float, y: float, tx: float, ty: float) -> bool:
        r = cfg.interaction_radius * safety
        for h in cfg.hazards:
            ax, ay = tx - x, ty - y
            l2 = ax * ax + ay * ay
            t = 0.0 if l2 <= 0 else max(0.0, min(1.0, ((h.x - x) * ax + (h.y - y) * ay) / l2))
            px, py = x + t * ax, y + t * ay
            if math.hypot(h.x - px, h.y - py) <= r:
                return False
        return True

    step_cost = cfg.passive_energy_cost + cfg.move_energy_cost
    best_local = None
    for res in cfg.resources:
        if env.resource_remaining(res.entity_id) <= 0:
            continue
        d = math.hypot(res.x - s.x, res.y - s.y)
        if d <= cfg.interaction_radius:
            g = net_gain(res.entity_id, s.energy)
            if g > 1e-9 and (best_local is None or g > best_local[1]):
                best_local = (res, g)
    if best_local is not None:
        return Action.forage()
    targets = []
    for res in cfg.resources:
        rem = env.resource_remaining(res.entity_id)
        if rem <= 0:
            continue
        d = math.hypot(res.x - s.x, res.y - s.y)
        if d <= cfg.interaction_radius:
            continue
        steps = math.ceil(d / cfg.max_move_distance)
        gain = min(rem, cfg.forage_energy_gain, cfg.max_energy - s.energy)
        net = gain - steps * step_cost
        if net > 0:
            targets.append((net, d, res))
    if targets:
        targets.sort(key=lambda t: (-t[0], t[1]))
        _, _, res = targets[0]
        dx, dy = res.x - s.x, res.y - s.y
        if not path_clear(s.x, s.y, s.x + dx, s.y + dy):
            # original: only the FIRST near hazard is considered; if one of the
            # two perpendicular detours is clear it is taken (and the plain move
            # is skipped), otherwise the original falls through to the plain
            # move(dx, dy) - both cases return here.
            for h in cfg.hazards:
                if math.hypot(h.x - s.x, h.y - s.y) < cfg.interaction_radius * safety * 2:
                    d = math.hypot(res.x - s.x, res.y - s.y) or 1.0
                    ux, uy = (res.x - s.x) / d, (res.y - s.y) / d
                    px, py = -uy, ux
                    for sgn in (1.0, -1.0):
                        mx = ux * 0.7 + px * sgn * 0.7
                        my = uy * 0.7 + py * sgn * 0.7
                        if path_clear(s.x, s.y, s.x + mx * 5, s.y + my * 5):
                            return Action.move(mx * cfg.max_move_distance,
                                               my * cfg.max_move_distance)
                    break
        return Action.move(dx, dy)
    return Action.rest()


def _act_digest(a: Action) -> list:
    if a is None:
        return ["none"]
    if a.kind is ActionType.MOVE:
        return ["move", round(float(a.dx), 6), round(float(a.dy), 6)]
    return [a.kind.name]


def _spawn_dist(cfg, position) -> float:
    return min(math.hypot(r.x - position[0], r.y - position[1])
               for r in cfg.resources)


def run_life(family: str, seed: int, cell: str) -> dict:
    """One life; cell = <arm>_<protocol> with arm in
    {v014, v015, oracle, v015r} and protocol in {S, R} (docs/1033 s3).

    v015r_S = reset-per-phase (S only).  *_R = replenishment: every switch
    re-installs the phase-0 world (docs/874-875 same-seed semantics).
    """
    assert cell in CELLS, cell
    arm, protocol = cell.rsplit("_", 1)
    assert protocol in ("S", "R")
    assert HORIZON == TOTAL
    if arm == "v015r":
        assert protocol == "S", "reset arm is S-only (docs/1033 s2.2)"
    pseed_for = (lambda p: phase_seed(seed, 0)) if protocol == "R" \
        else (lambda p: phase_seed(seed, p))
    cfg0 = transfer_world(family, phase_seed(seed, 0))
    info_keys: set = set()
    digest: list = []
    switches: list = []
    resets: list = []
    if arm == "oracle":
        env = ViabilityEnv(cfg0)
        obs0 = env.reset()
        spawn = _spawn_dist(cfg0, obs0.position)
        steps = meals = 0
        first_meal = None
        meals_seg = [0] * PHASES
        for step in range(TOTAL):
            if step > 0 and step % STEPS_PER_PHASE == 0:
                switches.append(switch_phase(env, family, pseed_for(step // STEPS_PER_PHASE)))
            if not env._state.alive:
                break
            a = _oracle_pick(env, env._state)
            if step < STEPS_PER_PHASE:
                digest.append(_act_digest(a))
            r = env.step(a)
            info_keys.update(r.info.keys())
            steps += 1
            if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
                meals += 1
                meals_seg[step // STEPS_PER_PHASE] += 1
                if first_meal is None:
                    first_meal = steps
        alive = int(env._state.step >= TOTAL and env._state.alive)
        return {"cell": cell, "arm": arm, "protocol": protocol, "family": family,
                "seed": seed, "alive": alive, "steps": env._state.step,
                "death_step": None if alive else env._state.step,
                "meals_total": meals, "meals_per_phase": meals_seg,
                "first_meal_step": first_meal, "switches": switches,
                "resets": resets,
                "energy_end": round(env._state.energy, 4),
                "integrity_end": round(env._state.integrity, 4),
                "coverage_end": None, "discovered": None,
                "blocks": None, "blocks_all": None,
                "spawn": round(spawn, 9),
                "info_keys": sorted(info_keys), "digest100": digest}
    # agent cells: v014 / v015 carry, v015r reset-per-phase
    agent = CuriosityAgent(cfg0, **ARMS[arm])
    agent.reset()
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    steps = meals = 0
    first_meal = None
    meals_seg = [0] * PHASES
    spawn = _spawn_dist(cfg0, obs.position)
    blocks_all = 0
    for step in range(TOTAL):
        if step > 0 and step % STEPS_PER_PHASE == 0:
            pre_energy = obs.energy
            if arm == "v015r":
                disc_before, cells_before = agent.discovered, len(agent.obs_cells)
                blocks_all += agent.census.get("harvest_first_block", 0)
            switches.append(switch_phase(env, family, pseed_for(step // STEPS_PER_PHASE)))
            obs = env._observe()   # the agent must decide on post-switch observations
            if arm == "v015r":
                # docs/1033 s2.2: discard the whole agent, rebuild fresh in the
                # new phase world; the body (env state) is NOT touched.
                agent = CuriosityAgent(env.config, **ARMS[arm])
                resets.append({
                    "phase": step // STEPS_PER_PHASE,
                    "phase_seed": pseed_for(step // STEPS_PER_PHASE),
                    "energy_before": round(pre_energy, 6),
                    "energy_after": round(obs.energy, 6),
                    "cfg_res_sha": _world_digest(env.config)["res_positions_sha"],
                    "discovered_before": disc_before,
                    "cells_before": cells_before,
                })
        if not obs.alive:
            break
        a = agent.act(obs)
        if step < STEPS_PER_PHASE:
            digest.append(_act_digest(a))
        r = env.step(a)
        info_keys.update(r.info.keys())
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            meals_seg[step // STEPS_PER_PHASE] += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= TOTAL and obs.alive)
    blocks_final = agent.census.get("harvest_first_block", 0)
    if arm == "v015r":
        blocks_all += blocks_final
    return {"cell": cell, "arm": arm, "protocol": protocol, "family": family,
            "seed": seed, "alive": alive, "steps": steps,
            "death_step": None if alive else steps,
            "meals_total": meals, "meals_per_phase": meals_seg,
            "first_meal_step": first_meal, "switches": switches,
            "resets": resets,
            "energy_end": round(obs.energy, 4),
            "integrity_end": round(obs.integrity, 4),
            "coverage_end": len(agent.obs_cells) / (GRID_N * GRID_N),
            "discovered": agent.discovered,
            "blocks": blocks_final,
            "blocks_all": blocks_all if arm == "v015r" else blocks_final,
            "spawn": round(spawn, 9),
            "info_keys": sorted(info_keys), "digest100": digest}


def oracle_faithfulness(n_per_family: int = 2) -> dict:
    """P0.8: our drift oracle loop with no switches must equal oracle_episode
    bit-for-bit on static transfer_world lives (new-band phase-0 seeds)."""
    from scripts.floor_feasibility import oracle_episode
    bad, checked = [], 0
    for fam in FAMILIES:
        for k in range(n_per_family):
            s = BAND + k * 7   # any in-band seed; static world, no switch
            cfg = transfer_world(fam, s)
            env_a = ViabilityEnv(cfg)
            env_a.reset()
            steps = 0
            for _ in range(TOTAL):
                if not env_a._state.alive:
                    break
                r = env_a.step(_oracle_pick(env_a, env_a._state))
                steps += 1
            mine = {"steps": env_a._state.step, "survived": env_a._state.alive,
                    "energy": env_a._state.energy, "integrity": env_a._state.integrity}
            ref = oracle_episode(ViabilityEnv(cfg))
            checked += 1
            if json.dumps(mine, sort_keys=True) != json.dumps(ref, sort_keys=True):
                bad.append({"family": fam, "seed": s, "mine": mine, "ref": ref})
    return {"checked": checked, "mismatches": bad, "pass": not bad}
