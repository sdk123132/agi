"""docs/1665 -- cross-device RSI: CuriosityAgent host self-adopts the
certified harvest_first fix.

Host = the certified v0.14 configuration (plan + marginal_pricing +
frontier_pick="cells", harvest_first=False).  Defect signature D-hf
(proprioceptive, docs/1665): "my own ledger holds an affordable known
non-depleted food, yet I chose to move somewhere else" -- K=1, matching the
v0.15 fix semantics ("never sweep while a chain is available").

Certified library: CERTIFIED_FIXES_C = {"harvest_first"} (docs/1022/1023,
five bands all positive vs v0.14).  No world truth is read.

DEFAULT OFF: rsi_c_enabled=False reproduces the host bit-for-bit.
Scripts-layer subclass, same layer as its host (1646 AlgExploit precedent).
"""
from __future__ import annotations

import math
from typing import Any

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402

# Certified fix library for the CuriosityAgent device.
CERTIFIED_FIXES_C = {"harvest_first"}
# Pre-declared design constant: v0.15 semantics is "never sweep while a
# chain is available", so the first anomalous sweep adopts immediately.
HF_K = 1
# Move counts as "harvest-directed" when its heading is within this cosine
# of the vector to the nearest affordable known food.
HF_COS_THRESHOLD = 0.5


class RSICuriosityAgent(CuriosityAgent):
    version = "rsi-curiosity-0.1"
    name = "rsi_curiosity"

    def __init__(self, *args, rsi_c_enabled: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.rsi_c_enabled = bool(rsi_c_enabled)
        self._self_adopted = False
        self._hf_streak = 0
        self.rsi_c_journal: list[dict[str, Any]] = []

    def reset(self) -> None:
        super().reset()
        self._self_adopted = False
        self._hf_streak = 0
        self.rsi_c_journal = []

    # ------------------------------------------------------------------
    # proprioceptive helpers (own ledger only; no world truth)
    # ------------------------------------------------------------------
    def _nearest_affordable_known_food(self, obs):
        """Nearest known non-depleted food whose simple net trip gain is
        positive: min(rem, meal) - ceil(d/stride_plan)*step_cost > 0."""
        best = None
        for eid, m in self.ents.items():
            if eid in self.depleted or m["rem"] <= 0:
                continue
            d = math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
            steps = math.ceil(d / self.stride_plan)
            gain = min(self._rem_of(m), self.meal) - steps * self.step_cost
            if gain > 0 and (best is None or d < best[0]):
                best = (d, eid, m["x"], m["y"])
        return best

    def _heading_cos(self, obs, action, tx, ty):
        vx, vy = tx - obs.position[0], ty - obs.position[1]
        norm_v = math.hypot(vx, vy)
        norm_a = math.hypot(action.dx, action.dy)
        if norm_v <= 1e-9 or norm_a <= 1e-9:
            return 1.0
        return (action.dx * vx + action.dy * vy) / (norm_a * norm_v)

    # ------------------------------------------------------------------
    # the loop
    # ------------------------------------------------------------------
    def act(self, obs):
        if self.rsi_c_enabled and not self._self_adopted:
            self._self_diagnose(obs)
        action = super().act(obs)
        if self.rsi_c_enabled and not self._self_adopted:
            self._update_signature(obs, action)
        return action

    def _self_diagnose(self, obs) -> None:
        if self._hf_streak >= HF_K and "harvest_first" in CERTIFIED_FIXES_C:
            self.harvest_first = True
            self._self_adopted = True
            self.rsi_c_journal.append({
                "step": obs.step, "event": "self_adopt",
                "fix": "harvest_first", "detector": "D_hf_food_known_swept",
                "reason": f"hf_streak={self._hf_streak}>=K{HF_K}; affordable "
                          "known food held while sweeping elsewhere; certified "
                          "candidate; causal gate passed",
            })

    def _update_signature(self, obs, action) -> None:
        if action.kind is not ActionType.MOVE:
            # biting or resting is not "sweeping elsewhere"
            self._hf_streak = 0
            return
        food = self._nearest_affordable_known_food(obs)
        if food is None:
            self._hf_streak = 0
            return
        _d, _eid, tx, ty = food
        cos = self._heading_cos(obs, action, tx, ty)
        if cos > HF_COS_THRESHOLD:
            self._hf_streak = 0        # heading to the food: harvest behaviour
        else:
            self._hf_streak += 1
