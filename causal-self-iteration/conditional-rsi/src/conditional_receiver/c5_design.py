"""C5-0: frozen four-generation design and saturation/compounding readout."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .packet import descendant_packet, source_packet
from .receiver import decision_fit, run_receiver
from .worlds import TOL

Point = tuple[float, float]
PROBE_GRID: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)
PUBLIC_X: tuple[float, ...] = (0.0, 1.0)
HOLDOUT_X: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0)

C5_WORLD_ORDER: tuple[str, ...] = (
    "c5_offset_world",
    "c5_affine_world",
    "c5_quadratic_world",
)
GENERATIONS: tuple[str, ...] = ("G0", "G1", "G2", "G3")


def truth_c5(name: str, x: float) -> float:
    if name == "c5_offset_world":
        return -4.0
    if name == "c5_affine_world":
        return 3.0 * x - 1.0
    if name == "c5_quadratic_world":
        return x * x + 2.0 * x - 2.0
    raise ValueError(f"unknown C5 world {name!r}")


@dataclass(frozen=True)
class DesignWorld:
    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return truth_c5(self.name, x)
        raise ValueError(f"illegal probe x={x!r}")


def make_design_world(name: str) -> DesignWorld:
    if name not in C5_WORLD_ORDER:
        raise ValueError(f"unknown C5 world {name!r}")
    public = tuple((float(x), truth_c5(name, x)) for x in PUBLIC_X)
    heldout = tuple((float(x), truth_c5(name, x)) for x in HOLDOUT_X)
    return DesignWorld(name=name, public_points=public, heldout_points=heldout, probe_grid=PROBE_GRID)


def generation_packet(generation: str):
    if generation == "G0":
        return source_packet()
    if generation == "G1":
        return descendant_packet()
    if generation == "G2":
        return replace(descendant_packet(), version="C5-G2-stable")
    if generation == "G3":
        return replace(descendant_packet(), version="C5-G3-stable")
    raise ValueError(f"unknown generation {generation!r}")


def _mae(fit, points: tuple[Point, ...]) -> float:
    if not points:
        raise ValueError("valuation points must not be empty")
    return sum(abs(fit.predict(x) - y) for x, y in points) / len(points)


def evaluate_world(name: str) -> dict:
    world = make_design_world(name)
    out: dict = {}
    for generation in GENERATIONS:
        decision = run_receiver(generation_packet(generation), world)
        fit = decision_fit(decision, world)
        out[generation] = {
            **decision.to_dict(),
            "world": name,
            "mae": _mae(fit, world.heldout_points),
        }
    return out


def criteria_c5(worlds: dict) -> dict:
    gen_diffs = {
        name: {
            "G0_to_G1": worlds[name]["G0"]["mae"] - worlds[name]["G1"]["mae"],
            "G1_to_G2": worlds[name]["G1"]["mae"] - worlds[name]["G2"]["mae"],
            "G2_to_G3": worlds[name]["G2"]["mae"] - worlds[name]["G3"]["mae"],
        }
        for name in C5_WORLD_ORDER
    }
    d1 = all(
        len(worlds[name][gen]["probes"]) <= 1
        for name in C5_WORLD_ORDER
        for gen in GENERATIONS
    )
    d2 = any(gen_diffs[name]["G0_to_G1"] > TOL for name in C5_WORLD_ORDER)
    d3 = all(gen_diffs[name]["G1_to_G2"] >= -TOL for name in C5_WORLD_ORDER)
    d4 = all(gen_diffs[name]["G2_to_G3"] >= -TOL for name in C5_WORLD_ORDER)
    further_gain = any(
        gen_diffs[name]["G1_to_G2"] > TOL or gen_diffs[name]["G2_to_G3"] > TOL
        for name in C5_WORLD_ORDER
    )
    d5 = not further_gain
    regression = any(
        gen_diffs[name]["G1_to_G2"] < -TOL or gen_diffs[name]["G2_to_G3"] < -TOL
        for name in C5_WORLD_ORDER
    )
    predictions = {
        "D1_budget_info_matched": d1,
        "D2_g1_improves_over_g0": d2,
        "D3_g2_not_worse_than_g1": d3,
        "D4_g3_not_worse_than_g2": d4,
        "D5_saturated_after_g1": d5,
    }
    return {
        "predictions": predictions,
        "gen_diffs": gen_diffs,
        "total_g1_gain": sum(gen_diffs[name]["G0_to_G1"] for name in C5_WORLD_ORDER),
        "total_g3_gain": sum(
            worlds[name]["G0"]["mae"] - worlds[name]["G3"]["mae"] for name in C5_WORLD_ORDER
        ),
        "further_gain": further_gain,
        "regression": regression,
    }


def predict_c5() -> dict:
    return {
        "worlds": {name: evaluate_world(name) for name in C5_WORLD_ORDER},
        "generations": list(GENERATIONS),
        "packets": {gen: generation_packet(gen).to_dict() for gen in GENERATIONS},
    }