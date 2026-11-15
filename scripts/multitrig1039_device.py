"""docs/1039 device library: DUAL-signal trigger-based drift-aware memory
("multi2") on the docs/1033 drift apparatus, scripts layer only.

This is scripts/memtrig1035_device.py copied and extended (the original is NOT
modified; zero src/ change, zero change to scripts/curiosity_exploration.py,
zero change to any earlier device).  Base protocol (docs/1033 section 2
verbatim semantics): 3 phases x 100 steps; the phase-p world is a FRESH
transfer_world(family, seed_p) draw; at steps 100/200 env.config is replaced
live, _remaining is rebuilt exactly like reset(), the agent's state persists
across the switch (carry), the post-switch observation is generated BEFORE the
agent decides.  T protocol = the phase-0 world for all 300 steps (no
switches; docs/1028 s2).

Cells (docs/1039 s4, mirroring docs/1035 s4):
  v015_S  : v0.15 explicit config, S protocol - the carry control
  v015t_S : v0.15 config + TriggerAgent(memory_reset_trigger="miss3w100|multi2")
            - the deployable dual-signal candidate: the agent detects "world
            may have changed" from its OWN experience via signal A OR signal
            B (docs/1039 s3) and clears its world-content beliefs; body and
            self-calibration state is NOT touched
  v015r_S : reset-per-phase arm (docs/1033 s2.2 verbatim) - schedule-driven
            full rebuild; NOT deployable; provides the Q2 replication readout
            (carry-vs-reset) and the capture-rate denominator
  oracle_S: full-information myopic oracle, decision tree copied line-for-line
            from floor_feasibility.oracle_episode (P0.8 re-proves the copy)
  v015_T  : carry arm, static twin (phase-0 world, 300 steps)
  v015t_T : dual-trigger arm on the static twin - quiet-zone false-fire
            readout AND GATE (docs/1039 s7: <= 5/400 lives, frozen)

The DUAL trigger (docs/1039 s3, frozen before any new-band run):
  signal A (miss surge; miss3_w100 semantics of docs/1035 verbatim)
    events (agent-observable, from learn_step inputs only):
      hard_miss  = agent issued forage and info["energy_gained"] <= 0
      chase_miss = agent issued move while chasing a remembered entity and the
                   agent's OWN miss bookkeeping incremented (the exact
                   condition that increments m["misses"],
                   curiosity_exploration.py:2150-2163)
    evidence    = count of A events in the last TRIG_WINDOW agent-steps
  signal B (discovery-confirmation collapse; NEW in docs/1039)
    event       = the agent RE-OBSERVES a KNOWN entity (entity_id already in
                  self.ents) and the observation contradicts the memory:
                  residual = hypot(e.x - m["x"], e.y - m["y"]) >
                  CONTRA_CLIP.  This is the very residual the engine itself
                  computes at curiosity_exploration.py:747 and clips at 2.0
                  when feeding its sensor-noise estimate (:750
                  min(residual, 2.0)) - residuals beyond the engine's own
                  noise-evidence clip are contradiction-grade evidence that
                  the remembered position is wrong.  In a static world a
                  re-observed static resource can only sit at its remembered
                  position up to sensor noise (measured: 0 events in 80 T
                  probe lives, results/_multitrig1039_design_probe.json), so
                  the rate of VALID rediscoveries (residual <= clip) is
                  structurally 1.0 there and collapses under drift.
    evidence    = count of B events in the last TRIG_WINDOW agent-steps
    hazards are NOT tracked by B (resources only; declared boundary).
  fire rule    = evidence_A >= TRIG_K  OR  evidence_B >= TRIG_K, where
                 TRIG_K = MISS_DROP = 3 (pre-existing constant,
                 curiosity_exploration.py:67 - the same retire-grade evidence
                 standard that removes ONE entity's belief, applied to the
                 map as a whole) and TRIG_WINDOW = 100 agent-steps
                 (structural constant, shared with signal A; the coincidence
                 with the device's STEPS_PER_PHASE is declared; the trigger
                 reads NO phase counter and no schedule).
  hysteresis   = on fire BOTH event windows are emptied (counters restart);
                 no other cooling constant exists.
  action       = clear_world_content(): IDENTICAL frozen field set to
                 docs/1035 s3.3 (ents/hazs/obs_cells/frontier/lane plan/
                 depleted/discovered/new_cells_seen/free_cells/_vis_res/
                 field/_last_forage_id reset; body and self-calibration state
                 NOT touched).  Same rationale as docs/1035 s3.3 for clearing
                 discovered/new_cells_seen (sweep cutoff reads them; entity
                 ids repeat across phase worlds).

Default-off flag: memory_reset_trigger="none" makes TriggerAgent pure carry -
no trigger state exists and the overrides return super() results (contract:
bitwise identity with CuriosityAgent, proven by smoke/L6d).  The _perceive
override is a pure READER (it touches no engine state), so flag-off behaviour
is constructively identical; smoke proves it bitwise anyway.

Band (docs/1039 s9): RSI axis 2177200-2178999 (precisely registered out of
the segment 2177200-2179999 released by docs/1035/1036; 2179000-2179999 stays
free), phase blocks of 600 raw seeds (400 Stage-B + 200 G2 dose block), both
families share the raw numbers (worlds are keyed by (family, seed) - docs/1033
s9 convention).  The band=/stride= parameters of phase_seed/run_life exist
ONLY for the L6d default-branch check against the 1033 device layout
(2170000, stride 1600); every measurement cell uses the defaults.

No src/ change, no change to scripts/curiosity_exploration.py (the v0.11
default anchor stays untouched), no change to any earlier S2/memtrig script.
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

from scripts.curiosity_exploration import (  # noqa: E402
    CuriosityAgent, GRID_N, MISS_DROP)
from viability_agi.environment import (  # noqa: E402
    Action, ActionType, Observation, ViabilityEnv)
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = 2_177_200            # docs/1039 registered band segment start (RSI axis)
PHASE_STRIDE = 600          # raw seeds per phase block
FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 600                 # per phase block: s in [0,600)
STAGE_B_SEEDS = 400         # s in [0,400)  - Stage B measurement
G2_SEEDS = 200              # s in [400,600) - G2 dose block (separate seeds)
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
HORIZON = TOTAL             # == curiosity_exploration.HORIZON (asserted below)

TRIGGER_NAME = "miss3w100|multi2"
TRIG_WINDOW = 100           # agent-step window (structural, shared A/B; docs/1039 s3)
TRIG_K = MISS_DROP          # 3 = pre-existing MISS_DROP (curiosity_exploration.py:67)
CONTRA_CLIP = 2.0           # engine's own noise-evidence clip (curiosity_exploration.py:750)

V015 = dict(plan=True, marginal_pricing=True, frontier_pick="cells",
            harvest_first=True)
ARMS = {"v015": V015, "v015t": V015, "v015r": V015}
CELLS = ("v015_S", "v015t_S", "v015r_S", "oracle_S", "v015_T", "v015t_T")
G2_CELLS = ("v015_S", "v015t_S", "v015t_T")

OBS_ALLOWED = {"position", "energy", "integrity", "step", "alive",
               "visible_resources", "visible_hazards"}
FORBIDDEN_INFO_SUBSTRINGS = ("phase", "schedule", "seed", "gamma", "switch")


def check_l3() -> bool:
    return {f.name for f in fields(Observation)} == OBS_ALLOWED


def phase_seed(seed: int, phase: int, band: int = BAND,
               stride: int = PHASE_STRIDE) -> int:
    return band + phase * stride + seed


def _world_digest(cfg) -> dict:
    """L7 change manifest: what exactly changed at a switch (verbatim 1033)."""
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
    """871 mechanism verbatim + L7 generator-fidelity assertions (docs/1033 s4
    text; pseed is always a fresh phase seed in this device - no R cells)."""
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
    (identical text to the docs/1028/1033/1035 devices' copy; P0.8 re-proves the copy)."""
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


class TriggerAgent(CuriosityAgent):
    """docs/1039 s3 candidate: scripts-layer subclass; the engine file is NOT
    modified.  memory_reset_trigger="none" (default) = pure carry: no trigger
    state exists and the overrides return super() results (contract: bitwise
    identity with CuriosityAgent, proven by smoke/L6d).  "miss3w100|multi2" =
    the frozen DUAL rule: signal A (miss surge, docs/1035 miss3_w100 semantics)
    OR signal B (discovery-confirmation collapse: re-observation of a known
    entity with residual > CONTRA_CLIP).  Both signals read ONLY the agent's
    own experience (action kind, info["energy_gained"], its own miss counters,
    obs.visible_resources vs its own ents memory, and the step clock self.t) -
    never the schedule, the phase, the config or any world truth.
    """

    def __init__(self, config, memory_reset_trigger: str = "none", **kw):
        super().__init__(config, **kw)
        self.memory_reset_trigger = str(memory_reset_trigger)
        if self.memory_reset_trigger != "none":
            self._trig_events: list = []   # A: agent-step of each unexpired miss event
            self._trig_contra: list = []   # B: agent-step of each unexpired contradiction
            self._trig_ledger: list = []   # one row per fire (device copies it)

    def _perceive(self, obs: Observation) -> None:
        # signal B collector: pure read, runs BEFORE the engine updates the
        # memories, so the residual equals the engine's own value at
        # curiosity_exploration.py:747 (pre-update hypot vs self.ents).
        if self.memory_reset_trigger != "none":
            for e in obs.visible_resources:
                m = self.ents.get(e.entity_id)
                if m is not None:
                    if math.hypot(e.x - m["x"], e.y - m["y"]) > CONTRA_CLIP:
                        self._trig_contra.append(obs.step)
        super()._perceive(obs)

    def learn_step(self, action: Action, info: dict, obs: Observation) -> None:
        if self.memory_reset_trigger == "none":
            super().learn_step(action, info, obs)
            return
        miss_before = sum(m["misses"] for m in self.ents.values())
        super().learn_step(action, info, obs)
        miss_after = sum(m["misses"] for m in self.ents.values())
        # ---- signal A (docs/1035 s3.2 semantics verbatim; agent-observable) --
        ev = None
        kind = action.kind.value
        if kind == "forage" and float(info.get("energy_gained", 0.0) or 0.0) <= 0.0:
            ev = "hard_miss"
        elif kind == "move" and miss_after > miss_before:
            ev = "chase_miss"   # the agent's own bookkeeping retired-grade hit
        if ev is not None:
            self._trig_events.append(self.t)
        # ---- sliding window of the last TRIG_WINDOW agent-steps (both signals)
        cut = self.t - TRIG_WINDOW
        if self._trig_events and self._trig_events[0] <= cut:
            self._trig_events[:] = [e for e in self._trig_events if e > cut]
        if self._trig_contra and self._trig_contra[0] <= cut:
            self._trig_contra[:] = [e for e in self._trig_contra if e > cut]
        # ---- fire rule: evidence_A >= K OR evidence_B >= K (docs/1039 s3) ----
        if len(self._trig_events) >= TRIG_K or len(self._trig_contra) >= TRIG_K:
            self._trig_fire()

    def _trig_fire(self) -> None:
        a_n = len(self._trig_events)
        b_n = len(self._trig_contra)
        self._trig_ledger.append({
            "step": self.t,
            "window_miss_events": a_n,
            "window_contra_events": b_n,
            "a_satisfied": bool(a_n >= TRIG_K),
            "b_satisfied": bool(b_n >= TRIG_K),
            "rule": TRIGGER_NAME,
            "discovered_before": self.discovered,
            "new_cells_seen_before": self.new_cells_seen,
            "n_ents_before": len(self.ents),
            "n_frontier_before": len(self.frontier),
            "n_depleted_before": len(self.depleted),
            "n_cells_before": len(self.obs_cells),
        })
        self._trig_events[:] = []      # hysteresis: both counters restart
        self._trig_contra[:] = []
        self.clear_world_content()

    def clear_world_content(self) -> None:
        """docs/1035 s3.3 frozen field set, UNCHANGED for docs/1039 (the action
        is not a free variable this round): world-content beliefs die,
        body/self-calibration state survives.  Field names follow reset()
        (curiosity_exploration.py:492-563)."""
        self.ents = {}                 # known food list (positions/charges/trust)
        self.hazs = {}                 # known hazard list
        self.obs_cells = {}            # observed-cell map
        self.frontier = set()          # frontier memory
        self._lane_r = None            # lanes coverage plan (unread in v0.15)
        self._lane_plan = []
        self._lane_i = 0
        self.depleted = set()          # known-depleted list
        self.discovered = 0            # coverage belief (sweep cutoff reads it)
        self.new_cells_seen = 0        # coverage belief (rho_hat denominator)
        self.free_cells = set()        # free lower bound disc (docs/147)
        self._vis_res = []             # last-step visible positions cache
        self.field = {}                # discovery evidence density field
        self._last_forage_id = None    # pending forage target points at deleted belief


def run_life(family: str, seed: int, cell: str, band: int = BAND,
             stride: int = PHASE_STRIDE) -> dict:
    """One life; cell = <arm>_<protocol> with arm in {v015, v015t, v015r,
    oracle} and protocol in {S, T} (docs/1039 s4).  S = fresh phase
    replacement at steps 100/200; T = the phase-0 world for all 300 steps
    (no switches).  band=/stride= exist only for the L6d cross-device check
    (docs/1039 s5); all measurement cells use the defaults."""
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
    triggers: list = []
    if arm == "oracle":
        env = ViabilityEnv(cfg0)
        obs0 = env.reset()
        spawn = _spawn_dist(cfg0, obs0.position)
        steps = meals = 0
        first_meal = None
        meals_seg = [0] * PHASES
        for step in range(TOTAL):
            if protocol == "S" and step > 0 and step % STEPS_PER_PHASE == 0:
                switches.append(switch_phase(env, family,
                                             pseed_for(step // STEPS_PER_PHASE)))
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
    # agent cells: v015 carry / v015t dual-trigger / v015r reset-per-phase
    # digest_all: full action digest recorded for the carry/trigger pair rows
    # only - the L6r-b/c prefix/divergence checks (smoke G1, G2, Stage B) need
    # post-fire action streams; reset/oracle rows skip it.
    want_digest_all = arm in ("v015", "v015t")
    digest_all: list = []
    if arm == "v015t":
        agent = TriggerAgent(cfg0, memory_reset_trigger=TRIGGER_NAME, **ARMS["v015"])
    else:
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
        if protocol == "S" and step > 0 and step % STEPS_PER_PHASE == 0:
            pre_energy = obs.energy
            if arm == "v015r":
                disc_before, cells_before = agent.discovered, len(agent.obs_cells)
                blocks_all += agent.census.get("harvest_first_block", 0)
            switches.append(switch_phase(env, family,
                                         pseed_for(step // STEPS_PER_PHASE)))
            obs = env._observe()   # the agent must decide on post-switch observations
            if arm == "v015r":
                # docs/1033 s2.2 verbatim: discard the whole agent, rebuild
                # fresh in the new phase world; the body is NOT touched.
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
    if arm == "v015t":
        # trigger ledger is agent-side state (exactly what the agent knew);
        # the device annotates each fire with its own phase bookkeeping.
        triggers = [dict(m, phase=m["step"] // STEPS_PER_PHASE if protocol == "S" else None)
                    for m in agent._trig_ledger]
        row["triggers"] = triggers
        row["trig_fired_total"] = len(triggers)
        row["first_fire_step"] = (triggers[0]["step"] if triggers else None)
    if want_digest_all:
        row["digest_all"] = digest_all
    return row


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
