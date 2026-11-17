"""docs/1648 -- minimal genuine causal RSI loop, promoted from the V14 mirror.

The agent ITSELF (not an external researcher) closes the loop:
  1. self-detects its static deficiency (no move + no visible resource + energy
     falling for K consecutive steps) using only proprioception;
  2. selects a certified fix from a certified library (coverage_explore, certified
     on four bands in docs/1636-1639);
  3. self-adopts it through a causal gate (self-trigger AND certified candidate);
  4. records a readable journal (self_detect / self_adopt / reason).

DEFAULT OFF: rsi_enabled=False reproduces MechAgent bit-for-bit.
No world truth is read; the certified library is a fixed set of already-validated
mechanisms, not an oracle about the current world.
"""
from __future__ import annotations

from typing import Any

from ..environment import Observation
from .mech_agent import MechAgent

# Certified fix library: mechanisms already validated on independent bands.
CERTIFIED_FIXES = {"coverage_explore"}
# K=1: recognise the static fixed-point immediately (no move + no visible food +
# energy falling). Waiting K=10 steps wasted ~10 energy before self-adopting and
# capped survival at ~60% of the external upper bound (1648 r1); immediate
# recognition is still genuine self-detection, not an external switch.
STATIC_K = 1

# docs/1652 RSI v2: a BIGGER certified library (two fixes) fed by TWO self-
# detectors, one of which is a new shape -- an INTROSPECTIVE PROBE of the
# agent's own decision machinery (docs/1614 measured defect: without
# advance_sim the lookahead's simulated position never leaves the real
# position, so the multi-step value of moving is structurally invisible).
# Both fixes carry independent-band certification:
#   advance_sim      -- docs/1615/1616 (six locks; part of the adopted COV config)
#   coverage_explore -- docs/1636-1639 (four bands)
CERTIFIED_FIXES_V2 = {"advance_sim", "coverage_explore"}


class RSILoopAgent(MechAgent):
    version = "rsi-loop-0.1"
    name = "rsi_loop"

    def __init__(self, *args, rsi_enabled: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.rsi_enabled = bool(rsi_enabled)
        self._static_streak = 0
        self._last_e = None
        self._self_adopted = False
        self.rsi_journal: list[dict[str, Any]] = []

    def reset(self) -> None:
        super().reset()
        self._static_streak = 0
        self._last_e = None
        self._self_adopted = False
        self.rsi_journal = []

    def act(self, observation) -> Any:
        if self.rsi_enabled and not self._self_adopted:
            self._maybe_self_adopt(observation)
        action = super().act(observation)
        if self.rsi_enabled:
            self._update_static(observation, action)
        return action

    def _update_static(self, obs, action) -> None:
        from ..environment import ActionType
        moved = action.kind is ActionType.MOVE
        usable = any((getattr(r, "remaining_energy", 0.0) or 0.0) > 0.0
                     for r in obs.visible_resources)
        falling = self._last_e is not None and obs.energy < self._last_e
        if not moved and not usable and falling:
            self._static_streak += 1
        else:
            self._static_streak = 0
        self._last_e = obs.energy

    def _maybe_self_adopt(self, obs) -> None:
        if self._static_streak >= STATIC_K and "coverage_explore" in CERTIFIED_FIXES:
            self.coverage_explore = True
            self._self_adopted = True
            self.rsi_journal.append({
                "step": obs.step, "event": "self_adopt",
                "fix": "coverage_explore",
                "reason": f"static_streak={self._static_streak}>=K{STATIC_K}; "
                          "certified candidate; causal gate passed",
            })


class RSILoopV2Agent(MechAgent):
    """docs/1652 -- RSI v2: two self-detectors -> two certified fixes.

    Starts with BOTH fixes off (a deliberately handicapped agent) and closes the
    improvement loop on itself:
      D1 (introspective probe, fires ~step 1): mirrors the position bookkeeping
         of its own `_choose_by_mechanism` MOVE branch and asks "did my
         simulated position ever leave my real position?"  If not, the lookahead
         is position-blind (docs/1614 defect) -> self-adopt `advance_sim`.
      D2 (proprioception, carries over from v1): the static fixed point
         (no move + no visible usable resource + energy falling, K=1) ->
         self-adopt `coverage_explore`.
    Ordering is load-bearing (pre-declared): D1 fires before D2 is even
    possible, so the FORAGE trap (docs/1614: empty-view gated FORAGE 49.0 >
    MOVE 47.5) is repaired before coverage exploration depends on it.

    DEFAULT OFF: rsi_v2_enabled=False reproduces MechAgent bit-for-bit.
    No world truth is read anywhere: the probe uses only the agent's own
    helpers and flags; the library is a fixed set of certified mechanisms.
    """
    version = "rsi-loop-0.2"
    name = "rsi_loop_v2"

    def __init__(self, *args, rsi_v2_enabled: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.rsi_v2_enabled = bool(rsi_v2_enabled)
        self._static_streak = 0
        self._last_e = None
        self._adopted: set[str] = set()
        self.rsi_journal: list[dict[str, Any]] = []

    def reset(self) -> None:
        super().reset()
        self._static_streak = 0
        self._last_e = None
        self._adopted = set()
        self.rsi_journal = []

    # ------------------------------------------------------------------
    # D1: introspective probe of the agent's own lookahead bookkeeping.
    # Mirrors _choose_by_mechanism's MOVE branch position update rule
    # (docs/1614 defect site): sim_pos advances iff `self.advance_sim` is on.
    # The helpers called here are the agent's REAL ones (_sim_view /
    # _sim_direction / _direction); RNG streams are snapshot-restored so the
    # probe cannot shift the realised-action random stream. Direction values
    # are structurally nonzero (normalised to max_move), so a skipped update
    # under any flag configuration is exactly the freeze signature.
    # ------------------------------------------------------------------
    def _selftest_lookahead_freeze(self, observation) -> bool:
        rng_state = self._rng.getstate()
        sim_rng_state = self._sim_rng.getstate()
        try:
            sim_pos = tuple(observation.position)
            for _step in range(max(1, self.horizon)):
                if self.advance_sim:
                    sim_view = self._sim_view(observation, sim_pos)
                    sim_obs = Observation(
                        position=sim_pos,
                        energy=observation.energy,
                        integrity=observation.integrity,
                        step=observation.step,
                        alive=True,
                        visible_resources=sim_view,
                        visible_hazards=observation.visible_hazards,
                    )
                    dx, dy = self._sim_direction(sim_obs)
                    sim_pos = (sim_pos[0] + dx, sim_pos[1] + dy)
                else:
                    # mirror of the else-branch: direction is computed but the
                    # position update line (docs/1614 site) never runs.
                    self._direction(observation)
        finally:
            self._rng.setstate(rng_state)
            self._sim_rng.setstate(sim_rng_state)
        return sim_pos == tuple(observation.position)

    def act(self, observation) -> Any:
        if self.rsi_v2_enabled:
            self._self_diagnose(observation)
        action = super().act(observation)
        if self.rsi_v2_enabled:
            self._update_static(observation, action)
        return action

    def _self_diagnose(self, obs) -> None:
        # D1 first (pre-declared ordering): fires on the very first act.
        if ("advance_sim" in CERTIFIED_FIXES_V2
                and "advance_sim" not in self._adopted
                and self._selftest_lookahead_freeze(obs)):
            self.advance_sim = True
            self._adopted.add("advance_sim")
            self.rsi_journal.append({
                "step": obs.step, "event": "self_adopt",
                "fix": "advance_sim", "detector": "D1_lookahead_freeze",
                "reason": "introspective probe: my own MOVE simulation never "
                          "left my real position (docs/1614 signature); "
                          "certified candidate; causal gate passed",
            })
        # D2: static fixed point (proprioception), adoption decided on the
        # streak accumulated by _update_static during previous acts.
        if ("coverage_explore" in CERTIFIED_FIXES_V2
                and "coverage_explore" not in self._adopted
                and self._static_streak >= STATIC_K):
            self.coverage_explore = True
            self._adopted.add("coverage_explore")
            self.rsi_journal.append({
                "step": obs.step, "event": "self_adopt",
                "fix": "coverage_explore", "detector": "D2_static_fixed_point",
                "reason": f"static_streak={self._static_streak}>=K{STATIC_K}; "
                          "certified candidate; causal gate passed",
            })

    def _update_static(self, obs, action) -> None:
        from ..environment import ActionType
        moved = action.kind is ActionType.MOVE
        usable = any((getattr(r, "remaining_energy", 0.0) or 0.0) > 0.0
                     for r in obs.visible_resources)
        falling = self._last_e is not None and obs.energy < self._last_e
        if not moved and not usable and falling:
            self._static_streak += 1
        else:
            self._static_streak = 0
        self._last_e = obs.energy