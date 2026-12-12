"""C3-0: freeze unseen C3 worlds and the pre-registered prediction table.

Frozen gate definition: docs/0009_预注册_C3_严格正迁移_2026-12-01.md.

This module is *design / prediction support only*.  It freezes three concrete,
unseen C3 world instances and the predicted per-arm readout so that the scored
execution (C3-1) can be judged against a table fixed in advance.  It writes no
results, runs no adjudication, and never touches the gate.

The three worlds are new parameterisations of the frozen candidate classes
(offset / affine / quadratic_unit); none of them was used by C0/C1/C2
(affine_world=2x+1, quadratic_world=x^2+1, affine_neg=-x+4,
quadratic_shift=x^2+4x+2, offset=7).
"""
from __future__ import annotations

from dataclasses import dataclass

from .packet import source_packet
from .receiver import Decision, run_naive, run_old, run_receiver
from .worlds import TOL, Fit, fit_candidate

Point = tuple[float, float]

PROBE_GRID: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)
PUBLIC_X: tuple[float, ...] = (0.0, 1.0)
HOLDOUT_X: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0)

C3_WORLD_ORDER: tuple[str, ...] = (
    "c3_affine_world",
    "c3_quadratic_world",
    "c3_const_world",
)


def truth_c3(name: str, x: float) -> float:
    """Frozen truth functions for the three unseen C3 worlds."""
    if name == "c3_affine_world":
        return 3.0 * x - 2.0
    if name == "c3_quadratic_world":
        return x * x + 3.0 * x + 1.0
    if name == "c3_const_world":
        return 5.0
    raise ValueError(f"unknown C3 world {name!r}")


@dataclass(frozen=True)
class DesignWorld:
    """A minimal world shim with the attributes the frozen arms consume."""

    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return truth_c3(self.name, x)
        raise ValueError(f"illegal probe x={x!r}")


def make_design_world(name: str) -> DesignWorld:
    if name not in C3_WORLD_ORDER:
        raise ValueError(f"unknown C3 world {name!r}")
    public = tuple((float(x), truth_c3(name, x)) for x in PUBLIC_X)
    heldout = tuple((float(x), truth_c3(name, x)) for x in HOLDOUT_X)
    return DesignWorld(name=name, public_points=public, heldout_points=heldout, probe_grid=PROBE_GRID)


def _evaluator_fit(decision: Decision) -> Fit:
    candidate = decision.chosen if decision.chosen is not None else "quadratic_unit"
    fit = fit_candidate(candidate, decision.observations)
    if fit is None:
        raise ValueError(f"cannot evaluate candidate {candidate!r}")
    return fit


def _mae(fit: Fit, points: tuple[Point, ...]) -> float:
    total = 0.0
    for x, y in points:
        total += abs(fit.predict(x) - y)
    return total / len(points)


def evaluate_world(name: str) -> dict:
    world = make_design_world(name)
    packet = source_packet()
    decisions = {
        "OLD": run_old(world),
        "NAIVE": run_naive(packet, world),
        "RECEIVER": run_receiver(packet, world),
    }
    out: dict = {}
    for arm, decision in decisions.items():
        fit = _evaluator_fit(decision)
        out[arm] = {
            "mae": _mae(fit, world.heldout_points),
            "chosen": decision.chosen,
            "abstained": decision.abstained,
            "probes": list(decision.probes),
        }
    return out


def predict_c3() -> dict:
    """Return the frozen, pre-registered per-arm readout for the three C3 worlds."""
    return {"worlds": {name: evaluate_world(name) for name in C3_WORLD_ORDER}}


def criteria_c3(worlds: dict) -> dict:
    """Frozen D1-D5 readout checks (D6-D8 are process checks handled by C3-1)."""
    diffs = {
        name: worlds[name]["OLD"]["mae"] - worlds[name]["RECEIVER"]["mae"]
        for name in C3_WORLD_ORDER
    }
    d1 = any(diff > TOL for diff in diffs.values())
    d2 = all(diff >= -TOL for diff in diffs.values())
    d3 = sum(diffs.values()) > 0.0
    d4 = all(
        worlds[name]["OLD"]["probes"] == []
        and len(worlds[name]["RECEIVER"]["probes"]) <= 1
        for name in C3_WORLD_ORDER
    )
    d5 = any(
        diffs[name] > TOL
        and worlds[name]["RECEIVER"]["chosen"] is not None
        and worlds[name]["RECEIVER"]["abstained"] is False
        for name in C3_WORLD_ORDER
    )
    return {
        "D1_strict_improvement": d1,
        "D2_all_non_negative": d2,
        "D3_total_positive": d3,
        "D4_budget_info_matched": d4,
        "D5_active_improvement": d5,
        "diffs": diffs,
        "total_diff": sum(diffs.values()),
    }