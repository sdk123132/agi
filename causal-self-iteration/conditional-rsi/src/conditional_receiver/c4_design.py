"""C4-0: freeze the cross-generation family and its pre-registered prediction table.

Frozen gate definition: docs/0013_预注册_C4_跨代承接_2026-12-01.md

This module is *design / prediction support only*.  It freezes

* three unseen C4 worlds (new parameterisations of the frozen candidate classes),
* the parent receiver (frozen source packet ``C0-source-v1``), and
* one descendant receiver (``C4-descendant-v2``: same priors, probe policy,
  budget and grid, plus one declared simplest-consistent tie-break),

and computes the predicted parent/descendant readout so that the scored
execution (C4-1) can be judged against a table fixed in advance.  It writes no
results, runs no adjudication and never touches the gate.
"""
from __future__ import annotations

from dataclasses import dataclass

from .packet import descendant_packet, source_packet
from .receiver import decision_fit, run_receiver
from .worlds import TOL

Point = tuple[float, float]

PROBE_GRID: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)
PUBLIC_X: tuple[float, ...] = (0.0, 1.0)
HOLDOUT_X: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0)

C4_WORLD_ORDER: tuple[str, ...] = (
    "c4_offset_world",
    "c4_affine_world",
    "c4_quadratic_world",
)

GENERATIONS: tuple[str, ...] = ("G0-parent", "G1-descendant")


def truth_c4(name: str, x: float) -> float:
    """Frozen truth functions for the three unseen C4 worlds."""
    if name == "c4_offset_world":
        return 3.0
    if name == "c4_affine_world":
        return -2.0 * x + 5.0
    if name == "c4_quadratic_world":
        return x * x - 2.0 * x + 3.0
    raise ValueError(f"unknown C4 world {name!r}")


@dataclass(frozen=True)
class DesignWorld:
    """Minimal world shim with the attributes the frozen receiver consumes."""

    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return truth_c4(self.name, x)
        raise ValueError(f"illegal probe x={x!r}")


def make_design_world(name: str) -> DesignWorld:
    if name not in C4_WORLD_ORDER:
        raise ValueError(f"unknown C4 world {name!r}")
    public = tuple((float(x), truth_c4(name, x)) for x in PUBLIC_X)
    heldout = tuple((float(x), truth_c4(name, x)) for x in HOLDOUT_X)
    return DesignWorld(name=name, public_points=public, heldout_points=heldout, probe_grid=PROBE_GRID)


def _mae(fit, points: tuple[Point, ...]) -> float:
    total = 0.0
    for x, y in points:
        total += abs(fit.predict(x) - y)
    return total / len(points)


def evaluate_world(name: str) -> dict:
    """Run parent (G0) and descendant (G1) receivers on one frozen C4 world."""
    world = make_design_world(name)
    decisions = {
        "PARENT": run_receiver(source_packet(), world),
        "DESCENDANT": run_receiver(descendant_packet(), world),
    }
    out: dict = {}
    for arm, decision in decisions.items():
        fit = decision_fit(decision, world)
        out[arm] = {
            "mae": _mae(fit, world.heldout_points),
            "chosen": decision.chosen,
            "abstained": decision.abstained,
            "probes": list(decision.probes),
            "trace": list(decision.trace),
        }
    return out


def predict_c4() -> dict:
    """Return the frozen, pre-registered parent/descendant readout for C4."""
    return {
        "worlds": {name: evaluate_world(name) for name in C4_WORLD_ORDER},
        "generations": list(GENERATIONS),
        "packets": {
            "PARENT": source_packet().to_dict(),
            "DESCENDANT": descendant_packet().to_dict(),
        },
    }


def criteria_c4(worlds: dict) -> dict:
    """Frozen E1-E5 readout checks (E6-E8 are process checks handled by C4-1)."""
    diffs = {
        name: worlds[name]["PARENT"]["mae"] - worlds[name]["DESCENDANT"]["mae"]
        for name in C4_WORLD_ORDER
    }
    e1 = any(diff > TOL for diff in diffs.values())
    e2 = all(diff >= -TOL for diff in diffs.values())
    e3 = any(
        diffs[name] > TOL
        and worlds[name]["DESCENDANT"]["chosen"] is not None
        and worlds[name]["DESCENDANT"]["abstained"] is False
        for name in C4_WORLD_ORDER
    )
    e4 = all(
        len(worlds[name]["PARENT"]["probes"]) <= 1
        and len(worlds[name]["DESCENDANT"]["probes"]) <= 1
        for name in C4_WORLD_ORDER
    )
    e5 = len(GENERATIONS) >= 2 and e1
    return {
        "E1_descendant_better": e1,
        "E2_all_non_negative": e2,
        "E3_quality_not_retention": e3,
        "E4_budget_info_matched": e4,
        "E5_multigen_strict": e5,
        "diffs": diffs,
        "total_diff": sum(diffs.values()),
    }