"""Smoke test for scripts/ctr_approach_gate.py (docs/64 draft). Stdlib only."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.ctr_approach_gate import apply_approach_gate  # noqa: E402

R = 1.0
MM = 1.0


def obs(px, py, vis):
    return {"position": [px, py], "visible_resources": vis}


def main() -> int:
    cases = []
    # 1) out-of-range forage -> move toward nearest (dist 3, step 1)
    a = apply_approach_gate({"kind": "forage"}, obs(0, 0, [{"x": 3.0, "y": 0.0}]), R, MM)
    cases.append(("out_of_range_forage_to_move",
                  a["kind"] == "move" and abs(a["dx"] - 1.0) < 1e-9 and abs(a["dy"]) < 1e-9, a))
    # 2) in-range forage -> unchanged
    a = apply_approach_gate({"kind": "forage"}, obs(0, 0, [{"x": 0.5, "y": 0.0}]), R, MM)
    cases.append(("in_range_forage_unchanged", a.get("kind") == "forage", a))
    # 3) no visible resource -> unchanged
    a = apply_approach_gate({"kind": "forage"}, obs(0, 0, []), R, MM)
    cases.append(("no_resource_unchanged", a.get("kind") == "forage", a))
    # 4) non-forage (move) -> unchanged
    a = apply_approach_gate({"kind": "move", "dx": -1.0, "dy": 0.5}, obs(0, 0, [{"x": 3.0, "y": 0.0}]), R, MM)
    cases.append(("move_unchanged", a.get("kind") == "move" and a["dx"] == -1.0, a))
    # 5) out-of-range but closer than max_move -> step == distance (diagonal)
    a = apply_approach_gate({"kind": "forage"}, obs(0, 0, [{"x": 0.6, "y": 0.8}]), 0.5, MM)
    import math
    cases.append(("step_equals_distance_when_shorter",
                  a["kind"] == "move" and abs(math.hypot(a["dx"], a["dy"]) - 1.0) < 1e-9, a))
    # 6) nearest of several chosen
    a = apply_approach_gate({"kind": "forage"}, obs(0, 0, [{"x": 5.0, "y": 0.0}, {"x": 2.0, "y": 0.0}]), R, MM)
    cases.append(("nearest_selected", a["kind"] == "move" and abs(a["dx"] - 1.0) < 1e-9, a))
    # 7) controller wrapper delegates attributes and gates actions
    from scripts.ctr_approach_gate import ApproachGateController

    class _Fake:
        name = "fake"
        version = "0"

        def reset(self):
            pass

        def act(self, observation):
            return {"kind": "forage"}

    w = ApproachGateController(_Fake(), R, MM)
    a = w.act(obs(0, 0, [{"x": 3.0, "y": 0.0}]))
    cases.append(("wrapper_gates_and_delegates",
                  a["kind"] == "move" and w.name == "fake" and w.version == "0", a))

    # 8/9) production-like frozen dataclasses (Action dataclass + enum kind, Observation)
    import dataclasses
    from enum import Enum

    class K(Enum):
        FORAGE = "forage"
        MOVE = "move"

    @dataclasses.dataclass(frozen=True)
    class A:
        kind: K
        dx: float = 0.0
        dy: float = 0.0

    @dataclasses.dataclass(frozen=True)
    class E:
        x: float
        y: float

    @dataclasses.dataclass(frozen=True)
    class O:
        position: tuple
        visible_resources: tuple

    a2 = apply_approach_gate(A(K.FORAGE), O((0.0, 0.0), (E(3.0, 0.0),)), R, MM)
    cases.append(("dataclass_out_of_range_to_move",
                  getattr(a2.kind, "value", a2.kind) == "move" and abs(a2.dx - 1.0) < 1e-9, a2))
    a3 = apply_approach_gate(A(K.FORAGE), O((0.0, 0.0), (E(0.4, 0.0),)), R, MM)
    cases.append(("dataclass_in_range_unchanged",
                  getattr(a3.kind, "value", a3.kind) == "forage", a3))

    # 10) AG+ always: override a non-approach move toward an out-of-range resource
    a = apply_approach_gate({"kind": "move", "dx": -1.0, "dy": 0.0},
                            obs(0, 0, [{"x": 3.0, "y": 0.0}]), R, MM, mode="always")
    cases.append(("agplus_always_overrides_move",
                  a["kind"] == "move" and abs(a["dx"] - 1.0) < 1e-9, a))
    # 11) AG+ always: a visible hazard within 2*r -> respect the agent's action
    o = obs(0, 0, [{"x": 3.0, "y": 0.0}])
    o["visible_hazards"] = [{"x": 0.5, "y": 0.0}]
    a = apply_approach_gate({"kind": "move", "dx": -1.0, "dy": 0.0}, o, R, MM, mode="always")
    cases.append(("agplus_hazard_guard", a["kind"] == "move" and a["dx"] == -1.0, a))
    # 12) AG+ always: in range -> unchanged
    a = apply_approach_gate({"kind": "forage"}, obs(0, 0, [{"x": 0.5, "y": 0.0}]), R, MM, mode="always")
    cases.append(("agplus_in_range_unchanged", a.get("kind") == "forage", a))

    # 13/14) reflex_fallback: starving + nothing visible -> fallback; else agent
    calls = {"n": 0}

    def fb(o):
        calls["n"] += 1
        return {"kind": "move", "dx": 9.0, "dy": 9.0}

    w = ApproachGateController(_Fake(), R, MM, mode="reflex_fallback",
                               max_energy=100.0, energy_frac=0.3, fallback_act=fb)
    a = w.act({"position": [0, 0], "visible_resources": [], "energy": 10.0})
    cases.append(("reflex_fallback_used", a.get("dx") == 9.0 and calls["n"] == 1, a))
    a = w.act({"position": [0, 0], "visible_resources": [], "energy": 90.0})
    cases.append(("reflex_fallback_not_needed",
                  a.get("kind") == "forage" and calls["n"] == 1, a))

    # 15/16) path mode: hazard off-path -> approach; hazard on-path -> respect agent
    o = obs(0, 0, [{"x": 3.0, "y": 0.0}])
    o["visible_hazards"] = [{"x": 0.0, "y": 3.0}]
    a = apply_approach_gate({"kind": "forage"}, o, R, MM, mode="path")
    cases.append(("path_offpath_approaches", a["kind"] == "move" and abs(a["dx"] - 1.0) < 1e-9, a))
    o2 = obs(0, 0, [{"x": 3.0, "y": 0.0}])
    o2["visible_hazards"] = [{"x": 1.5, "y": 0.0}]
    a = apply_approach_gate({"kind": "forage"}, o2, R, MM, mode="path")
    cases.append(("path_onpath_blocks", a.get("kind") == "forage", a))

    fails = 0
    for name, ok, a in cases:
        print(("OK  " if ok else "FAIL") + " " + name + " -> " + str(a))
        fails += 0 if ok else 1
    print(f"\n{len(cases)} cases, {fails} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
