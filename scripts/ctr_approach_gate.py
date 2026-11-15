"""C-TR approach-gate (docs/64 draft): pure action post-processor.

When C-TR's chosen action is ``forage`` but the nearest visible resource is
outside the interaction radius, substitute a move toward that resource; every
other action is returned unchanged. No weights, no proposal source, no veto
semantics are touched -- this is a deterministic wrapper only.

Type-aware but dependency-free: works with the environment's frozen dataclasses
(``Action(kind=ActionType,...)``, ``Observation(.position,.visible_resources)``)
and with plain dicts (for unit tests), without importing ``viability_agi``.
"""

from __future__ import annotations

import dataclasses
import math


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _kind_value(action):
    """Extract the action kind as a plain string ('move'/'forage'/...)."""
    kind = _get(action, "kind")
    return getattr(kind, "value", kind)


def _make_move(action, dx: float, dy: float):
    """Build a move action of the SAME concrete type as ``action``."""
    if isinstance(action, dict):
        return {"kind": "move", "dx": dx, "dy": dy}
    try:
        new_kind = type(action.kind)("move")
    except Exception:
        new_kind = "move"
    return dataclasses.replace(action, kind=new_kind, dx=dx, dy=dy)


def nearest_entity(observation, attr: str):
    ents = _get(observation, attr, ()) or ()
    if not ents:
        return None
    pos = _get(observation, "position")
    px, py = float(pos[0]), float(pos[1])
    best = None
    for e in ents:
        ex, ey = float(_get(e, "x")), float(_get(e, "y"))
        d = math.hypot(ex - px, ey - py)
        if best is None or d < best[2]:
            best = (ex, ey, d)
    return best


def nearest_resource(observation):
    """Return (x, y, distance) of the nearest visible resource, or None."""
    return nearest_entity(observation, "visible_resources")


def _point_segment_distance(px, py, ax, ay, bx, by) -> float:
    """Distance from point (px,py) to segment (ax,ay)-(bx,by)."""
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = max(0.0, min(1.0, t))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def _path_blocked(observation, rx: float, ry: float, block_dist: float) -> bool:
    """True if any visible hazard lies within ``block_dist`` of the path to (rx,ry)."""
    hazards = _get(observation, "visible_hazards", ()) or ()
    pos = _get(observation, "position")
    px, py = float(pos[0]), float(pos[1])
    for h in hazards:
        hx, hy = float(_get(h, "x")), float(_get(h, "y"))
        if _point_segment_distance(hx, hy, px, py, rx, ry) <= block_dist:
            return True
    return False


def apply_approach_gate(action, observation, interaction_radius: float, max_move: float,
                        mode: str = "forage", hazard_safety: float | None = None):
    """Return the (possibly substituted) action.

    mode="forage" (AG): substitute only when the agent wants to forage AND the
    nearest visible resource is beyond ``interaction_radius`` -> move toward it.

    mode="always" (AG+): move toward a visible out-of-range resource regardless of
    the agent's action, except when a visible hazard is within ``hazard_safety``.

    mode="path" (AG-path): like "always" but the guard only trips when a visible
    hazard actually lies on the straight path to the resource -- precise, so it
    does not revert to the agent just because some hazard is nearby.
    """
    near = nearest_resource(observation)
    if near is None:
        return action
    rx, ry, d = near
    if d <= interaction_radius:
        return action
    if mode == "forage":
        if _kind_value(action) != "forage":
            return action
    elif mode == "always":
        if hazard_safety is None:
            hazard_safety = 2.0 * interaction_radius
        hz = nearest_entity(observation, "visible_hazards")
        if hz is not None and hz[2] <= hazard_safety:
            return action
    elif mode == "path":
        block = interaction_radius if hazard_safety is None else hazard_safety
        if _path_blocked(observation, rx, ry, block):
            return action
    else:
        raise ValueError(f"unknown approach-gate mode {mode!r}")
    pos = _get(observation, "position")
    px, py = float(pos[0]), float(pos[1])
    step = min(max_move, d)
    ux, uy = (rx - px) / d, (ry - py) / d
    return _make_move(action, ux * step, uy * step)


class ApproachGateController:
    """Delegate every attribute to ``agent`` but post-process ``act`` with the gate."""

    def __init__(self, agent, interaction_radius: float, max_move: float,
                 mode: str = "forage", hazard_safety: float | None = None,
                 max_energy: float | None = None, energy_frac: float = 0.3,
                 fallback_act=None):
        self._agent = agent
        self._radius = float(interaction_radius)
        self._max_move = float(max_move)
        self._mode = mode
        self._hazard_safety = hazard_safety
        self._max_energy = max_energy
        self._energy_frac = float(energy_frac)
        self._fallback_act = fallback_act

    def act(self, observation):
        if self._mode == "reflex_fallback":
            # AG targeting when a resource is visible; hand control to the
            # calibrated reflex when starving with nothing in view (borrow A's
            # exploration, which the residual diagnosis showed C-TR lacks).
            near = nearest_resource(observation)
            energy = _get(observation, "energy")
            if (near is None and self._max_energy and energy is not None
                    and float(energy) < self._energy_frac * float(self._max_energy)
                    and self._fallback_act is not None):
                return self._fallback_act(observation)
            action = self._agent.act(observation)
            return apply_approach_gate(action, observation, self._radius, self._max_move,
                                       mode="forage")
        action = self._agent.act(observation)
        return apply_approach_gate(action, observation, self._radius, self._max_move,
                                   self._mode, self._hazard_safety)

    def __getattr__(self, name):
        return getattr(self._agent, name)
