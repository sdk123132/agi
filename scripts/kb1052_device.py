"""docs/1052 device: K_B threshold enumeration for the dual-signal trigger.

scripts-layer only.  scripts/multitrig1039_device.py, scripts/curiosity_exploration.py
and src/ are NOT modified (docs/1052 s3.1).  The single intervention is the B-side
minimum evidence count: fire when  len(A events) >= TRIG_K  OR  len(B events) >= k_b.
k_b defaults to 3, which is textually the frozen rule, so KBTriggerAgent(k_b=3) must
reproduce the archived v015t rows bit-for-bit (gate C0a).

_perceive / _trig_fire / clear_world_content are INHERITED, never overridden
(docs/1052 s3.2): the action field set and the B collector are not free variables
this round.  learn_step cannot call super() because TriggerAgent.learn_step already
contains the frozen fire rule; it calls the ENGINE base directly and re-states the
bookkeeping verbatim with only the threshold changed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import multitrig1039_device as D  # noqa: E402
from multitrig1039_device import (  # noqa: E402
    CONTRA_CLIP, CuriosityAgent, FAMILIES, FORBIDDEN_INFO_SUBSTRINGS, GRID_N,
    HORIZON, PHASES, STEPS_PER_PHASE, TOTAL, TRIG_K, TRIG_WINDOW, TRIGGER_NAME,
    V015, ViabilityEnv, _act_digest, _spawn_dist, _world_digest, check_l3,
    phase_seed, switch_phase, transfer_world,
)

DEVICE_SHA = "d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f"

# ---- docs/1052 s4: single-segment layout, no affine two-segment key collision --
BAND = 5_400_000
STRIDE = 1500
N = 1500
CONSUMED_BLOCKS = ["5400000-5401499", "5401500-5402999", "5403000-5404499"]
STATIC_BAND = 5_404_500
STATIC_STRIDE = 200
STATIC_N = 200
STATIC_FAMILIES = ["source", "same_density"]
STATIC_CONSUMED = ["5404500-5404699"]
RESERVED_FREE = "5404700-5409999"

K_B_OF = {"kb1": 1, "kb2": 2, "kb3": 3}
KB_ARMS = tuple(K_B_OF)
CELLS = ("v015_S", "v015r_S", "kb3_S", "kb2_S", "kb1_S",
         "v015_T", "kb3_T", "kb2_T", "kb1_T")
ANNOT = ("global_s", "segment", "band_used", "stride_used")


class KBTriggerAgent(D.TriggerAgent):
    """Only learn_step differs from the frozen TriggerAgent."""

    def __init__(self, config, memory_reset_trigger: str = TRIGGER_NAME,
                 k_b: int = TRIG_K, **kw):
        super().__init__(config, memory_reset_trigger=memory_reset_trigger, **kw)
        self.k_b = int(k_b)
        assert 1 <= self.k_b <= TRIG_K, "K_B enumeration is {1,2,3} only"

    def learn_step(self, action, info: dict, obs) -> None:
        if self.memory_reset_trigger == "none":
            CuriosityAgent.learn_step(self, action, info, obs)
            return
        miss_before = sum(m["misses"] for m in self.ents.values())
        CuriosityAgent.learn_step(self, action, info, obs)
        miss_after = sum(m["misses"] for m in self.ents.values())
        # ---- signal A (docs/1035 s3.2 semantics verbatim; agent-observable) --
        ev = None
        kind = action.kind.value
        if kind == "forage" and float(info.get("energy_gained", 0.0) or 0.0) <= 0.0:
            ev = "hard_miss"
        elif kind == "move" and miss_after > miss_before:
            ev = "chase_miss"
        if ev is not None:
            self._trig_events.append(self.t)
        # ---- sliding window of the last TRIG_WINDOW agent-steps (both signals)
        cut = self.t - TRIG_WINDOW
        if self._trig_events and self._trig_events[0] <= cut:
            self._trig_events[:] = [e for e in self._trig_events if e > cut]
        if self._trig_contra and self._trig_contra[0] <= cut:
            self._trig_contra[:] = [e for e in self._trig_contra if e > cut]
        # ---- THE ONLY CHANGE (docs/1052 s3.2): B threshold is k_b, not TRIG_K
        if len(self._trig_events) >= TRIG_K or len(self._trig_contra) >= self.k_b:
            self._trig_fire()


def run_life(family: str, seed: int, cell: str, band: int = BAND,
             stride: int = STRIDE, agent_override=None) -> dict:
    """One life.  Agent branch of multitrig1039_device.run_life, copied verbatim;
    the only substitutions are the cell vocabulary and the agent construction
    (kb arms build KBTriggerAgent with k_b=K_B_OF[arm]).  No oracle arm this round
    (docs/1052 s4: headroom already established by docs/1045/1046).

    agent_override is a gate-only hook (cfg0 -> agent) used by C0b to run the NEW
    class with memory_reset_trigger="none"; None means the normal construction."""
    assert cell in CELLS, cell
    arm, protocol = cell.rsplit("_", 1)
    assert protocol in ("S", "T")
    assert HORIZON == TOTAL
    if arm == "v015r":
        assert protocol == "S", "reset arm is S-only (docs/1033 s2.2)"
    if protocol == "T":
        pseed_for = lambda p: phase_seed(seed, 0, band, stride)   # noqa: E731
    else:
        pseed_for = lambda p: phase_seed(seed, p, band, stride)   # noqa: E731
    cfg0 = transfer_world(family, phase_seed(seed, 0, band, stride))
    info_keys: set = set()
    digest: list = []
    switches: list = []
    resets: list = []
    want_digest_all = arm in ("v015",) + KB_ARMS
    digest_all: list = []
    if agent_override is not None:
        agent = agent_override(cfg0)
    elif arm in KB_ARMS:
        agent = KBTriggerAgent(cfg0, memory_reset_trigger=TRIGGER_NAME,
                               k_b=K_B_OF[arm], **V015)
    else:
        agent = CuriosityAgent(cfg0, **V015)
    agent.reset()
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    steps = meals = 0
    first_meal = None
    meals_seg = [0] * PHASES
    spawn = _spawn_dist(cfg0, obs.position)
    blocks_all = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % STEPS_PER_PHASE == 0:
            pre_energy = obs.energy
            if arm == "v015r":
                disc_before, cells_before = agent.discovered, len(agent.obs_cells)
                blocks_all += agent.census.get("harvest_first_block", 0)
            switches.append(switch_phase(env, family,
                                         pseed_for(step // STEPS_PER_PHASE)))
            obs = env._observe()   # the agent must decide on post-switch observations
            if arm == "v015r":
                agent = CuriosityAgent(env.config, **V015)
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
        if want_digest_all:
            digest_all.append(_act_digest(a))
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
    row = {"cell": cell, "arm": arm, "protocol": protocol, "family": family,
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
    if arm in KB_ARMS:
        triggers = [dict(m, phase=m["step"] // STEPS_PER_PHASE if protocol == "S" else None)
                    for m in agent._trig_ledger]
        row["triggers"] = triggers
        row["trig_fired_total"] = len(triggers)
        row["first_fire_step"] = (triggers[0]["step"] if triggers else None)
    if want_digest_all:
        row["digest_all"] = digest_all
    return row


def fire_split(row: dict) -> dict:
    """B-driven vs A-driven, docs/1052 s5.2: both satisfied counts as B-driven
    (conservative - stricter on the candidate).

    The inherited _trig_fire writes b_satisfied as (contra >= TRIG_K), i.e. always
    against 3, NOT against self.k_b.  That flag is therefore only valid for kb3.
    Classify from the RAW ledger counts instead, which are threshold-independent.
    At k_b=3 this reproduces the frozen flag exactly (proved in kb1052_firelabel)."""
    tr = row.get("triggers") or []
    k_b = K_B_OF.get(row.get("arm"), TRIG_K)
    b = sum(1 for t in tr if t["window_contra_events"] >= k_b)
    a = sum(1 for t in tr if t["window_miss_events"] >= TRIG_K
            and t["window_contra_events"] < k_b)
    return {"n_fires": len(tr), "n_b_driven": b, "n_a_only": a,
            "b_driven_life": int(b > 0), "any_fire_life": int(len(tr) > 0)}


def leak_check(row: dict) -> list:
    bad = [k for k in row.get("info_keys", [])
           if any(s in k for s in FORBIDDEN_INFO_SUBSTRINGS)]
    return bad


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def device_anchor_ok() -> bool:
    return sha256_file(os.path.join(ROOT, "scripts",
                                    "multitrig1039_device.py")) == DEVICE_SHA