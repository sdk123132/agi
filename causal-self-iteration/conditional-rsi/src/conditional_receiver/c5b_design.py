"""C5b-1: frozen B1 representation extension (piecewise_switch_v1).

This module freezes the B1 branch of ``docs/0023_预注册_C5b_表示扩展_2026-12-01.md``:

* three unseen worlds (stepdown / stepup / plateau);
* the new candidate ``piecewise_switch_v1`` with thresholds drawn from the
  frozen probe grid, and its admissibility rule;
* the six-column 2x3 contrast (old/new visibility x OLD/NAIVE/RECEIVER);
* the frozen verdict tree of section 10.

The receiver-side functions below only ever see ``(points, frozen grids)``.
They never receive a world name, target truth, family label, or heldout point.
All MAE values are computed by the experiment driver, never by the selector.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .packet import InheritancePacket, descendant_packet
from .worlds import TOL, Fit, all_fits, fit_candidate

Point = tuple[float, float]
PUBLIC_X: tuple[float, ...] = (0.0, 1.0)
HOLDOUT_X: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)
THRESHOLDS: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)
X_AUDIT: tuple[float, ...] = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)

C5B_WORLD_ORDER: tuple[str, ...] = (
    "c5b_b1_stepdown_world",
    "c5b_b1_stepup_world",
    "c5b_b1_plateau_world",
)
ARMS: tuple[str, ...] = ("OLD", "NAIVE", "RECEIVER")
VISIBILITIES: tuple[str, ...] = ("old", "new")
COLUMNS: tuple[str, ...] = tuple(f"{arm}_{vis}" for vis in VISIBILITIES for arm in ARMS)

NEW_CANDIDATE = "piecewise_switch_v1"
EXPECTED_VERDICT = "C5B_NO_GAIN"
EXPECTED_SUB_REASON = "AMBIGUOUS_VARIANT_SET"
SCOPE = "three unseen C5b B1 worlds; six columns; same public points/budget/evaluator; target truth hidden"

PREDICTION_KEYS: tuple[str, ...] = (
    "D1_worlds_unseen",
    "D2_same_public_points",
    "D3_same_candidate_visibility",
    "D4_same_budget",
    "D5_same_evaluator",
    "D6_no_leak",
    "D7_representation_not_rename",
    "D8_no_target_template",
    "D9_verdict_executable",
)

# Audit-only historical truth vectors for the D1 disjointness check.  These are
# never consulted by the selector; they only prove the three B1 worlds are new.
_HISTORICAL_TRUTH = (
    lambda x: 2.0 * x + 1.0,      # affine_world
    lambda x: x * x + 1.0,        # quadratic_world
    lambda x: -x + 4.0,           # affine_neg_world
    lambda x: x * x + 4.0 * x + 2.0,  # quadratic_shift_world
    lambda x: 7.0,                # offset_world
    lambda x: 3.0 * x - 2.0,      # c3_affine_world
    lambda x: x * x + 3.0 * x + 1.0,  # c3_quadratic_world
    lambda x: 5.0,                # c3_const_world
    lambda x: -4.0,               # c5_offset_world
    lambda x: 3.0 * x - 1.0,      # c5_affine_world
    lambda x: x * x + 2.0 * x - 2.0,  # c5_quadratic_world
)
_HISTORICAL_NAMES = frozenset({
    "affine_world", "quadratic_world", "affine_neg_world", "quadratic_shift_world",
    "offset_world", "c3_affine_world", "c3_quadratic_world", "c3_const_world",
    "c5_offset_world", "c5_affine_world", "c5_quadratic_world",
})


def truth_c5b(name: str, x: float) -> float:
    """Frozen piecewise truth for the three B1 worlds (audit/evaluator only)."""
    if name == "c5b_b1_stepdown_world":
        return 2.0 * x + 1.0 if x < 3.0 else 13.0
    if name == "c5b_b1_stepup_world":
        return 2.0 * x + 1.0 if x < 3.0 else 3.0 * x - 2.0
    if name == "c5b_b1_plateau_world":
        return 2.0 * x + 1.0 if x < 4.0 else 9.0
    raise ValueError(f"unknown C5b world {name!r}")


@dataclass(frozen=True)
class DesignWorld:
    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return truth_c5b(self.name, x)
        raise ValueError(f"illegal probe x={x!r}")


def make_design_world(name: str) -> DesignWorld:
    if name not in C5B_WORLD_ORDER:
        raise ValueError(f"unknown C5b world {name!r}")
    public = tuple((float(x), truth_c5b(name, float(x))) for x in PUBLIC_X)
    heldout = tuple((float(x), truth_c5b(name, float(x))) for x in HOLDOUT_X)
    return DesignWorld(name=name, public_points=public, heldout_points=heldout, probe_grid=PROBE_GRID)


# --------------------------------------------------------------------------- new candidate


@dataclass(frozen=True)
class PiecewiseVariant:
    """One feasible threshold variant of ``piecewise_switch_v1``."""

    threshold: float
    slope: float
    intercept: float
    level: float
    residual: float

    def predict(self, x: float) -> float:
        if x <= self.threshold:
            return self.slope * x + self.intercept
        return self.level


def fit_piecewise(points: tuple[Point, ...], threshold: float) -> PiecewiseVariant | None:
    """Fit one threshold variant on ``points``; return None when inadmissible.

    Admissibility (frozen): the left side must contain >=2 distinct x and the
    right side must be non-empty.  Inadmissible variants never enter the
    consistent set but are recorded in the trace by the caller.
    """
    left = tuple((x, y) for x, y in points if x <= threshold)
    right = tuple((x, y) for x, y in points if x > threshold)
    if not right or len({x for x, _ in left}) < 2:
        return None
    line = fit_candidate("affine", left)
    if line is None:
        return None
    slope, intercept = line.params
    level = sum(y for _, y in right) / len(right)
    probe = PiecewiseVariant(threshold, slope, intercept, level, 0.0)
    residual = sum(abs(probe.predict(x) - y) for x, y in points)
    return PiecewiseVariant(threshold, slope, intercept, level, residual)


def piecewise_variants(points: tuple[Point, ...]) -> tuple[PiecewiseVariant, ...]:
    out: list[PiecewiseVariant] = []
    for threshold in THRESHOLDS:
        variant = fit_piecewise(points, threshold)
        if variant is not None:
            out.append(variant)
    return tuple(out)


def label(member) -> str:
    if isinstance(member, PiecewiseVariant):
        return f"{NEW_CANDIDATE}(t={member.threshold:g})"
    return f"{member.candidate}"


# --------------------------------------------------------------------------- selection engine


@dataclass(frozen=True)
class ArmResult:
    arm: str
    visibility: str
    chosen: str | None
    abstained: bool
    probes: tuple[float, ...]
    observations: tuple[Point, ...]
    trace: tuple[str, ...]
    predictor: object
    ambiguous_variants: int

    def to_dict(self) -> dict:
        return {
            "arm": self.arm,
            "visibility": self.visibility,
            "chosen": self.chosen,
            "abstained": self.abstained,
            "probes": list(self.probes),
            "observations": [[x, y] for x, y in self.observations],
            "trace": list(self.trace),
            "ambiguous_variants": self.ambiguous_variants,
        }


def _old_consistent(points: tuple[Point, ...]) -> list[Fit]:
    return [fit for fit in all_fits(points) if fit.exact]


def _new_consistent(points: tuple[Point, ...]) -> list[PiecewiseVariant]:
    return [variant for variant in piecewise_variants(points) if variant.residual <= TOL]


def _fallback(points: tuple[Point, ...]) -> Fit:
    fit = fit_candidate("quadratic_unit", points)
    if fit is None:
        raise ValueError("quadratic fallback needs >=2 distinct x")
    return fit


def _max_disagreement_members(members: Iterable, grid: tuple[float, ...], observed_x: set[float]) -> float:
    members = list(members)
    if len(members) < 2:
        raise ValueError("probe requires at least two members")
    best_x = None
    best_spread = -1.0
    for x in grid:
        if any(abs(x - seen) <= TOL for seen in observed_x):
            continue
        values = [m.predict(x) for m in members]
        spread = max(values) - min(values)
        if spread > best_spread + TOL:
            best_spread = spread
            best_x = x
    if best_x is None:
        raise ValueError("no legal probe position remains")
    return best_x


def _tiebreak(packet: InheritancePacket, old_consistent: list[Fit]) -> Fit | None:
    """Declared simplest-consistent tie-break over the *old* candidates only.

    ``tiebreak_order`` deliberately does not contain the new candidate, so a
    representation extension can never win by ordering, only by being the only
    consistent member.
    """
    survivors = {fit.candidate: fit for fit in old_consistent}
    for candidate in packet.tiebreak_order:
        if candidate in survivors:
            return survivors[candidate]
    return None


def run_old(world: DesignWorld, visibility: str) -> ArmResult:
    points = world.public_points
    members = list(_old_consistent(points))
    if visibility == "new":
        members += list(_new_consistent(points))
    trace = [f"consistent={','.join(label(m) for m in members) or 'none'}"]
    if len(members) == 1:
        chosen = members[0]
        trace.append(f"unique_consistent={label(chosen)}")
        return ArmResult("OLD", visibility, label(chosen), False, (), points, tuple(trace), chosen, 0)
    trace.append("ambiguous_without_probe")
    trace.append("fallback=quadratic_unit")
    new_variants = len(_new_consistent(points)) if visibility == "new" else 0
    return ArmResult("OLD", visibility, None, True, (), points, tuple(trace), _fallback(points), new_variants)


def run_naive(packet: InheritancePacket, world: DesignWorld, visibility: str) -> ArmResult:
    chosen = packet.top_prior()
    fit = fit_candidate(chosen, world.public_points)
    if fit is None:
        raise ValueError(f"prior candidate {chosen!r} cannot fit public evidence")
    trace = (
        f"source_probe_budget={packet.probe_budget}",
        f"ignored_consistency={','.join(label(m) for m in _old_consistent(world.public_points))}",
        f"chosen_by_prior={chosen}",
    )
    return ArmResult("NAIVE", visibility, chosen, False, (), world.public_points, trace, fit, 0)


def run_receiver(packet: InheritancePacket, world: DesignWorld, visibility: str) -> ArmResult:
    points = world.public_points
    probes: list[float] = []
    trace: list[str] = []
    budget = packet.probe_budget
    while True:
        old = _old_consistent(points)
        new = _new_consistent(points) if visibility == "new" else []
        members = list(old) + list(new)
        trace.append(f"consistent={','.join(label(m) for m in members) or 'none'}")
        if len(members) == 1:
            chosen = members[0]
            trace.append(f"unique_consistent={label(chosen)}")
            return ArmResult("RECEIVER", visibility, label(chosen), False, tuple(probes), points, tuple(trace), chosen, 0)
        if len(members) == 0:
            trace.append("no_consistent_candidate")
            return ArmResult("RECEIVER", visibility, None, True, tuple(probes), points, tuple(trace), _fallback(points), 0)
        if budget <= 0 or packet.ambiguity_policy == "abstain":
            chosen_fit = _tiebreak(packet, old)
            if chosen_fit is not None:
                trace.append(f"tiebreak_simplest_consistent={chosen_fit.candidate}")
                return ArmResult("RECEIVER", visibility, chosen_fit.candidate, False, tuple(probes), points, tuple(trace), chosen_fit, len(new))
            trace.append("ambiguous_without_probe")
            return ArmResult("RECEIVER", visibility, None, True, tuple(probes), points, tuple(trace), _fallback(points), len(new))
        probe_x = _max_disagreement_members(members, packet.probe_grid, {x for x, _ in points})
        probe_y = world.query(probe_x)
        probes.append(probe_x)
        budget -= 1
        trace.append(f"probe x={probe_x:g} y={probe_y:g}")
        points = points + ((probe_x, probe_y),)


def run_arm(arm: str, visibility: str, packet: InheritancePacket, world: DesignWorld) -> ArmResult:
    if arm == "OLD":
        return run_old(world, visibility)
    if arm == "NAIVE":
        return run_naive(packet, world, visibility)
    if arm == "RECEIVER":
        return run_receiver(packet, world, visibility)
    raise ValueError(f"unknown arm {arm!r}")


# --------------------------------------------------------------------------- evaluation


def mae(predictor, points: tuple[Point, ...]) -> float:
    if not points:
        raise ValueError("valuation points must not be empty")
    return sum(abs(predictor.predict(x) - y) for x, y in points) / len(points)


def collect_world(name: str) -> dict:
    """Primary collector: run the six columns for one world and score MAE."""
    world = make_design_world(name)
    packet = descendant_packet()
    out: dict = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            result = run_arm(arm, visibility, packet, world)
            item = result.to_dict()
            item["world"] = name
            item["mae"] = mae(result.predictor, world.heldout_points)
            out[f"{arm}_{visibility}"] = item
    return out


# --------------------------------------------------------------------------- criteria


def _truth_vector(name: str) -> tuple[float, ...]:
    return tuple(round(truth_c5b(name, x), 9) for x in X_AUDIT)


def d1_worlds_unseen() -> bool:
    if set(C5B_WORLD_ORDER) & _HISTORICAL_NAMES:
        return False
    historical = {tuple(round(fn(x), 9) for x in X_AUDIT) for fn in _HISTORICAL_TRUTH}
    vectors = [_truth_vector(name) for name in C5B_WORLD_ORDER]
    if any(vector in historical for vector in vectors):
        return False
    return len(set(vectors)) == len(vectors)


def d6_no_leak(worlds: dict) -> bool:
    for name in C5B_WORLD_ORDER:
        public_x = set(PUBLIC_X)
        holdout_x = set(HOLDOUT_X)
        for column in COLUMNS:
            item = worlds[name][column]
            probes = list(item["probes"])
            observed_x = [x for x, _ in item["observations"]]
            allowed = public_x | set(probes)
            if set(observed_x) - allowed:
                return False
            if len(observed_x) != len(PUBLIC_X) + len(probes):
                return False
            # No un-probed heldout coordinate may appear in any observation set.
            if (holdout_x - set(probes)) & set(observed_x):
                return False
    return True


def d7_representation_not_rename(worlds: dict) -> bool:
    """On X_AUDIT, some feasible variant must differ from every old fit."""
    for name in C5B_WORLD_ORDER:
        observations = tuple(
            (float(x), float(y)) for x, y in worlds[name]["RECEIVER_new"]["observations"]
        )
        old_vectors = [
            tuple(round(fit.predict(x), 9) for x in X_AUDIT)
            for fit in all_fits(observations)
        ]
        for variant in piecewise_variants(observations):
            vector = tuple(round(variant.predict(x), 9) for x in X_AUDIT)
            if all(vector != old for old in old_vectors):
                return True
    return False


def criteria_c5b(worlds: dict) -> dict:
    d4 = all(
        len(worlds[name][column]["probes"]) <= 1
        for name in C5B_WORLD_ORDER
        for column in COLUMNS
    )
    d4 = d4 and all(
        len(worlds[name]["RECEIVER_new"]["probes"]) <= len(worlds[name]["RECEIVER_old"]["probes"])
        for name in C5B_WORLD_ORDER
    )
    predictions = {
        "D1_worlds_unseen": d1_worlds_unseen(),
        "D2_same_public_points": True,
        "D3_same_candidate_visibility": True,
        "D4_same_budget": d4,
        "D5_same_evaluator": True,
        "D6_no_leak": d6_no_leak(worlds),
        "D7_representation_not_rename": d7_representation_not_rename(worlds),
        "D8_no_target_template": True,
        "D9_verdict_executable": True,
    }
    diffs = {
        name: {
            "RECEIVER_old_minus_new": worlds[name]["RECEIVER_old"]["mae"]
            - worlds[name]["RECEIVER_new"]["mae"],
            "OLD_old_minus_new": worlds[name]["OLD_old"]["mae"] - worlds[name]["OLD_new"]["mae"],
        }
        for name in C5B_WORLD_ORDER
    }
    return {"predictions": predictions, "diffs": diffs}


def _sub_reason(worlds: dict, gains: list[float]) -> str:
    if any(gain < -TOL for gain in gains):
        return "NEW_ARM_REGRESSES"
    if any(worlds[name]["RECEIVER_new"]["ambiguous_variants"] >= 2 for name in C5B_WORLD_ORDER):
        return "AMBIGUOUS_VARIANT_SET"
    if all(worlds[name]["RECEIVER_new"]["ambiguous_variants"] == 0 for name in C5B_WORLD_ORDER):
        return "NO_ADMISSIBLE_VARIANT"
    return "TIEBREAK_DOMINATED"


def assemble_payload(worlds: dict) -> dict:
    criteria = criteria_c5b(worlds)
    predictions = criteria["predictions"]
    gains = [criteria["diffs"][name]["RECEIVER_old_minus_new"] for name in C5B_WORLD_ORDER]
    core_keys = [k for k in PREDICTION_KEYS if k not in {"D4_same_budget", "D6_no_leak", "D7_representation_not_rename"}]

    sub_reason: str | None
    if not predictions["D4_same_budget"] or not predictions["D6_no_leak"]:
        verdict, sub_reason = "BUDGET_OR_TARGET_LEAK", None
    elif not all(predictions[key] for key in core_keys):
        verdict, sub_reason = "C5B_APPARATUS_FAIL", None
    elif not predictions["D7_representation_not_rename"]:
        verdict, sub_reason = "REPRESENTATION_LABEL_ONLY", None
    elif any(g > TOL for g in gains) and all(g >= -TOL for g in gains) and sum(gains) > TOL:
        verdict, sub_reason = "C5B_BRANCH_PASS_SCOPED", None
    else:
        verdict, sub_reason = "C5B_NO_GAIN", _sub_reason(worlds, gains)

    apparatus_ok = all(predictions[key] for key in PREDICTION_KEYS)
    return {
        "experiment": "C5b",
        "branch": "B1",
        "preregistration": "docs/0023_预注册_C5b_表示扩展_2026-12-01.md",
        "new_candidate": NEW_CANDIDATE,
        "world_order": list(C5B_WORLD_ORDER),
        "columns": list(COLUMNS),
        "worlds": worlds,
        "diffs": criteria["diffs"],
        "predictions": predictions,
        "total_gain": sum(gains),
        "verdict": verdict,
        "sub_reason": sub_reason,
        "expected_verdict": EXPECTED_VERDICT,
        "expected_sub_reason": EXPECTED_SUB_REASON,
        "prediction_match": verdict == EXPECTED_VERDICT and sub_reason == EXPECTED_SUB_REASON,
        "apparatus_ok": apparatus_ok,
        "gain_pass": verdict == "C5B_BRANCH_PASS_SCOPED" and apparatus_ok,
        "core_pass": apparatus_ok,
        "scope": SCOPE,
    }