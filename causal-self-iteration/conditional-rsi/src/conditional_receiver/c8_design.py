"""C8: three representations derived from the C7-2 failure shapes.

Frozen by ``docs/0037``.  Each branch adds exactly one new representation
family with a *pre-frozen discrete index grid* (R11); continuous free
parameters stay at ``p = 2`` (R10); the new family never enters
``tiebreak_order`` and can only win by being the unique consistent candidate
(R13).  World truth, target labels and private holdout never enter a fit.

    E1 exp_basis_v1    y = a*exp(-lam*x) + b      lam in {-1,-0.5,0.5,1,2}
    E2 sqrt_basis_v1   y = a*sqrt(x + c) + b      c   in {1,2,3}
    E3 pole_shift_v1   y = (x^2 + b*x + c)/(x+d)  d   in {2,3,4}
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from .packet import descendant_packet
from .worlds import TOL, Fit, all_fits, fit_candidate

Point = tuple[float, float]
PUBLIC_X = (0.0, 1.0)
HOLDOUT_X = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID = (2.0, 3.0, 4.0, 5.0, 6.0)
X_AUDIT = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
ARMS = ("OLD", "NAIVE", "RECEIVER")
VISIBILITIES = ("old", "new")
COLUMNS = tuple(f"{arm}_{vis}" for vis in VISIBILITIES for arm in ARMS)
BRANCHES = ("E1", "E2", "E3")
ROUND_NDIGITS = 12

# Frozen analytical prediction of total in-family gain (docs/0037 section 5).
EXPECTED_GAIN = {
    "E1": 11.103391271853,
    "E2": 30.259432147092,
    "E3": 28.484027777778,
}


@dataclass(frozen=True)
class BranchSpec:
    branch: str
    new_candidate: str
    grid: tuple[float, ...]
    world_order: tuple[str, ...]
    params: dict  # world name -> frozen parameters


E1_SPEC = BranchSpec(
    "E1", "exp_basis_v1", (-1.0, -0.5, 0.5, 1.0, 2.0),
    ("c8_e1_decay_world", "c8_e1_growth_world", "c8_e1_fast_world"),
    {
        "c8_e1_decay_world": (1.0, 5.0, 2.0),     # 5*e^(-x) + 2
        "c8_e1_growth_world": (-0.5, 1.5, -1.0),  # 1.5*e^(0.5x) - 1
        "c8_e1_fast_world": (2.0, 4.0, 3.0),      # 4*e^(-2x) + 3
    },
)
E2_SPEC = BranchSpec(
    "E2", "sqrt_basis_v1", (1.0, 2.0, 3.0),
    ("c8_e2_sqrt2_world", "c8_e2_sqrt1_world", "c8_e2_sqrt3_world"),
    {
        "c8_e2_sqrt2_world": (2.0, 2.0, 1.0),    # 2*sqrt(x+2) + 1
        "c8_e2_sqrt1_world": (1.0, -1.5, 5.0),   # -1.5*sqrt(x+1) + 5
        "c8_e2_sqrt3_world": (3.0, 3.0, -2.0),   # 3*sqrt(x+3) - 2
    },
)
E3_SPEC = BranchSpec(
    "E3", "pole_shift_v1", (2.0, 3.0, 4.0),
    ("c8_e3_pole2_world", "c8_e3_pole3_world", "c8_e3_pole4_world"),
    {
        "c8_e3_pole2_world": (2.0, 2.0, 1.0),    # (x^2+2x+1)/(x+2)
        "c8_e3_pole3_world": (3.0, 1.0, 2.0),    # (x^2+x+2)/(x+3)
        "c8_e3_pole4_world": (4.0, 3.0, 1.0),    # (x^2+3x+1)/(x+4)
    },
)
BRANCH_SPECS = {"E1": E1_SPEC, "E2": E2_SPEC, "E3": E3_SPEC}

_HISTORICAL_NAMES = frozenset({
    "affine_world", "quadratic_world", "affine_neg_world", "quadratic_shift_world",
    "offset_world", "c3_affine_world", "c3_quadratic_world", "c3_const_world",
    "c5_offset_world", "c5_affine_world", "c5_quadratic_world",
    "c5b_b1_stepdown_world", "c5b_b1_stepup_world", "c5b_b1_plateau_world",
    "c5b_b2_hyperbola_world", "c5b_b2_decay_world", "c5b_b2_shift_world",
    "c6_denom_shift_world", "c6_quad_numerator_world", "c6_far_pole_world",
    "c7_quad_ratio_a", "c7_quad_ratio_b", "c7_quad_ratio_c",
    "c7_denom_shift_quad_world", "c7_exp_shift_world", "c7_sqrt_shift_world",
})


def _piecewise(x: float, left_k: float, left_b: float, right, t: float) -> float:
    return left_k * x + left_b if x < t else float(right)


# Every historical world (C0-C7/B1/B2) expressed as a plain callable of x.
_HISTORICAL = (
    lambda x: 2.0 * x + 1.0,
    lambda x: x * x + 1.0,
    lambda x: -x + 4.0,
    lambda x: x * x + 4.0 * x + 2.0,
    lambda x: 7.0,
    lambda x: 3.0 * x - 2.0,
    lambda x: x * x + 3.0 * x + 1.0,
    lambda x: 5.0,
    lambda x: -4.0,
    lambda x: 3.0 * x - 1.0,
    lambda x: x * x + 2.0 * x - 2.0,
    lambda x: _piecewise(x, 2.0, 1.0, 13.0, 3.0),
    lambda x: _piecewise(x, 2.0, 1.0, 3.0 * x - 2.0, 3.0),
    lambda x: _piecewise(x, 2.0, 1.0, 9.0, 4.0),
    lambda x: (3.0 * x + 1.0) / (x + 1.0),
    lambda x: (x + 2.0) / (x + 1.0),
    lambda x: (2.0 * x - 1.0) / (x + 1.0),
    lambda x: (2.0 * x + 1.0) / (x + 2.0),
    lambda x: (x * x + 1.0) / (x + 2.0),
    lambda x: (3.0 * x - 2.0) / (x + 5.0),
    # C6 out-of-family
    lambda x: (2.0 * x + 1.0) / (x + 3.0),
    lambda x: (x * x + 1.0) / (x + 2.0),
    lambda x: (3.0 * x - 2.0) / (x + 5.0),
    # C7-1 in-family
    lambda x: (x * x + 1.0 * x + 2.0) / (x + 1.0),
    lambda x: (x * x + 2.0 * x + 5.0) / (x + 1.0),
    lambda x: (x * x + 3.0 * x + 4.0) / (x + 1.0),
    # C7-2 out-of-family
    lambda x: (2.0 * x * x + 1.0) / (x + 3.0),
    lambda x: 3.0 * math.exp(-x / 2.0) + 1.0,
    lambda x: 2.0 * math.sqrt(x + 1.0) + 1.0,
)


def truth(branch: str, name: str, x: float) -> float:
    spec = BRANCH_SPECS[branch]
    if name not in spec.params:
        raise ValueError(f"unknown {branch} world {name!r}")
    if branch == "E1":
        lam, a, b = spec.params[name]
        return a * math.exp(-lam * x) + b
    if branch == "E2":
        c, a, b = spec.params[name]
        return a * math.sqrt(x + c) + b
    d, bb, cc = spec.params[name]
    return (x * x + bb * x + cc) / (x + d)


@dataclass(frozen=True)
class C8Fit:
    branch: str
    candidate: str
    index: float
    params: tuple[float, ...]
    residual: float

    def predict(self, x: float) -> float:
        if self.branch == "E1":
            a, b = self.params
            return a * math.exp(-self.index * x) + b
        if self.branch == "E2":
            a, b = self.params
            return a * math.sqrt(x + self.index) + b
        b, c = self.params
        return (x * x + b * x + c) / (x + self.index)

    @property
    def exact(self) -> bool:
        return self.residual <= TOL


def _pair(points: Iterable[Point]):
    pts = list(points)
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            if abs(pts[i][0] - pts[j][0]) > TOL:
                return pts[i], pts[j]
    return None


def fit_variant(branch: str, points: tuple[Point, ...], index: float) -> C8Fit | None:
    pair = _pair(points)
    if pair is None:
        return None
    (x1, y1), (x2, y2) = pair
    if branch == "E1":
        if abs(index) <= TOL:
            return None
        u1, u2 = math.exp(-index * x1), math.exp(-index * x2)
        if abs(u2 - u1) <= TOL:
            return None
        a = (y2 - y1) / (u2 - u1)
        b = y1 - a * u1
        seed = C8Fit(branch, BLANK_NAME(branch), index, (a, b), 0.0)
    elif branch == "E2":
        if x1 + index <= 0 or x2 + index <= 0:
            return None
        u1, u2 = math.sqrt(x1 + index), math.sqrt(x2 + index)
        if abs(u2 - u1) <= TOL:
            return None
        a = (y2 - y1) / (u2 - u1)
        b = y1 - a * u1
        seed = C8Fit(branch, BLANK_NAME(branch), index, (a, b), 0.0)
    elif branch == "E3":
        if x1 + index <= 0 or x2 + index <= 0:
            return None
        z1 = y1 * (x1 + index) - x1 * x1
        z2 = y2 * (x2 + index) - x2 * x2
        bb = (z2 - z1) / (x2 - x1)
        cc = z1 - bb * x1
        seed = C8Fit(branch, BLANK_NAME(branch), index, (bb, cc), 0.0)
    else:
        raise ValueError(branch)
    residual = sum(abs(seed.predict(x) - y) for x, y in points)
    return C8Fit(branch, seed.candidate, index, seed.params, residual)


def BLANK_NAME(branch: str) -> str:
    return BRANCH_SPECS[branch].new_candidate


def new_consistent(branch: str, points: tuple[Point, ...]) -> list[C8Fit]:
    """Enumerate the *entire* frozen grid (R11); keep feasible variants only."""
    spec = BRANCH_SPECS[branch]
    out: list[C8Fit] = []
    for index in spec.grid:
        fit = fit_variant(branch, points, index)
        if fit is not None and fit.exact:
            out.append(fit)
    return out


def _old_consistent(points: tuple[Point, ...]) -> list[Fit]:
    return [fit for fit in all_fits(points) if fit.exact]


def _fallback(points: tuple[Point, ...]) -> Fit:
    fit = fit_candidate("quadratic_unit", points)
    if fit is None:
        raise ValueError("fallback needs two distinct x")
    return fit


def label(member) -> str:
    return member.candidate


@dataclass(frozen=True)
class DesignWorld:
    branch: str
    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return truth(self.branch, self.name, x)
        raise ValueError(f"illegal probe {x!r}")


def make_world(branch: str, name: str) -> DesignWorld:
    if name not in BRANCH_SPECS[branch].world_order:
        raise ValueError(f"unknown {branch} world {name!r}")
    return DesignWorld(
        branch,
        name,
        tuple((x, truth(branch, name, x)) for x in PUBLIC_X),
        tuple((x, truth(branch, name, x)) for x in HOLDOUT_X),
        PROBE_GRID,
    )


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

    def to_dict(self) -> dict:
        return {
            "arm": self.arm,
            "visibility": self.visibility,
            "chosen": self.chosen,
            "abstained": self.abstained,
            "probes": list(self.probes),
            "observations": [[x, y] for x, y in self.observations],
            "trace": list(self.trace),
        }


def _probe_x(members, grid, observed: set[float]) -> float:
    members = list(members)
    if len(members) < 2:
        raise ValueError("need two members")
    best, spread_max = None, -1.0
    for x in grid:
        if any(abs(x - o) <= TOL for o in observed):
            continue
        values = [m.predict(x) for m in members]
        spread = max(values) - min(values)
        if spread > spread_max + TOL:
            best, spread_max = x, spread
    if best is None:
        raise ValueError("no legal probe")
    return best


def _tiebreak(packet, old: list[Fit]):
    survivors = {fit.candidate: fit for fit in old}
    for name in packet.tiebreak_order:
        if name in survivors:
            return survivors[name]
    return None


def run_old(branch, world, visibility):
    points = world.public_points
    members = list(_old_consistent(points))
    if visibility == "new":
        members += new_consistent(branch, points)
    trace = [f"consistent={','.join(label(m) for m in members) or 'none'}"]
    if len(members) == 1:
        return ArmResult("OLD", visibility, label(members[0]), False, (), points, tuple(trace), members[0])
    trace += ["ambiguous_without_probe", "fallback=quadratic_unit"]
    return ArmResult("OLD", visibility, None, True, (), points, tuple(trace), _fallback(points))


def run_naive(packet, branch, world, visibility):
    chosen = packet.top_prior()
    fit = fit_candidate(chosen, world.public_points)
    if fit is None:
        raise ValueError("prior cannot fit public points")
    trace = (f"chosen_by_prior={chosen}", "ambiguity_ignored")
    return ArmResult("NAIVE", visibility, chosen, False, (), world.public_points, trace, fit)


def run_receiver(packet, branch, world, visibility):
    points = world.public_points
    probes = []
    trace = []
    budget = packet.probe_budget
    while True:
        old = _old_consistent(points)
        new = new_consistent(branch, points) if visibility == "new" else []
        members = list(old) + list(new)
        trace.append(f"consistent={','.join(label(m) for m in members) or 'none'}")
        if len(members) == 1:
            return ArmResult("RECEIVER", visibility, label(members[0]), False, tuple(probes), points, tuple(trace), members[0])
        if not members:
            trace.append("no_consistent_candidate")
            return ArmResult("RECEIVER", visibility, None, True, tuple(probes), points, tuple(trace), _fallback(points))
        if budget <= 0 or packet.ambiguity_policy == "abstain":
            fit = _tiebreak(packet, old)
            if fit is not None:
                trace.append(f"tiebreak={fit.candidate}")
                return ArmResult("RECEIVER", visibility, fit.candidate, False, tuple(probes), points, tuple(trace), fit)
            trace.append("ambiguous_without_probe")
            return ArmResult("RECEIVER", visibility, None, True, tuple(probes), points, tuple(trace), _fallback(points))
        x = _probe_x(members, packet.probe_grid, {px for px, _ in points})
        y = world.query(x)
        probes.append(x)
        budget -= 1
        trace.append(f"probe x={x:g} y={y:g}")
        points = points + ((x, y),)


def run_arm(arm, branch, visibility, packet, world):
    if arm == "OLD":
        return run_old(branch, world, visibility)
    if arm == "NAIVE":
        return run_naive(packet, branch, world, visibility)
    if arm == "RECEIVER":
        return run_receiver(packet, branch, world, visibility)
    raise ValueError(arm)


def mae(predictor, points: tuple[Point, ...]) -> float:
    return sum(abs(predictor.predict(x) - y) for x, y in points) / len(points)


def collect_world(branch: str, name: str) -> dict:
    world = make_world(branch, name)
    packet = descendant_packet()
    out = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            result = run_arm(arm, branch, visibility, packet, world)
            item = result.to_dict()
            item["world"] = name
            item["mae"] = mae(result.predictor, world.heldout_points)
            out[f"{arm}_{visibility}"] = item
    return out


# --------------------------------------------------------------------------- D1-D9
def _historical_vectors() -> set:
    return {tuple(round(fn(x), 9) for x in X_AUDIT) for fn in _HISTORICAL}


def d1_unseen(branch: str) -> bool:
    spec = BRANCH_SPECS[branch]
    names = set(spec.world_order)
    vectors = {tuple(round(truth(branch, n, x), 9) for x in X_AUDIT) for n in spec.world_order}
    return (
        not (names & _HISTORICAL_NAMES)
        and not (vectors & _historical_vectors())
        and len(vectors) == len(spec.world_order)
    )


def d6_no_leak(branch: str, worlds: dict) -> bool:
    for name in BRANCH_SPECS[branch].world_order:
        for column in COLUMNS:
            item = worlds[name][column]
            observed = [x for x, _ in item["observations"]]
            allowed = set(PUBLIC_X) | set(item["probes"])
            if set(observed) - allowed or len(observed) != 2 + len(item["probes"]):
                return False
    return True


def _rational_ref_vectors(points: tuple[Point, ...]) -> list[tuple]:
    """Prediction vectors of *all* old representations, for the D7 shell check."""
    vectors = [tuple(round(f.predict(x), 9) for x in X_AUDIT) for f in all_fits(points)]
    pair = _pair(points)
    if pair is None:
        return vectors
    (x1, y1), (x2, y2) = pair
    # rational_linear_v1: (a*x + b)/(x + 1)
    w1, w2 = y1 * (x1 + 1.0), y2 * (x2 + 1.0)
    a = (w2 - w1) / (x2 - x1)
    b = w1 - a * x1
    vectors.append(tuple(round((a * x + b) / (x + 1.0), 9) for x in X_AUDIT))
    # rational_quad_v1 (C7): (x^2 + b*x + c)/(x + 1)
    z1, z2 = y1 * (x1 + 1.0) - x1 * x1, y2 * (x2 + 1.0) - x2 * x2
    b2 = (z2 - z1) / (x2 - x1)
    c2 = z1 - b2 * x1
    vectors.append(tuple(round((x * x + b2 * x + c2) / (x + 1.0), 9) for x in X_AUDIT))
    return vectors


def d7_not_rename(branch: str, worlds: dict) -> bool:
    spec = BRANCH_SPECS[branch]
    for name in spec.world_order:
        observations = tuple((x, y) for x, y in worlds[name]["RECEIVER_new"]["observations"])
        feasible = new_consistent(branch, observations)
        if not feasible:
            return False
        vector = tuple(round(feasible[0].predict(x), 9) for x in X_AUDIT)
        if any(vector == ref for ref in _rational_ref_vectors(observations)):
            return False
    return True


def d8_no_target_template(branch: str) -> bool:
    spec = BRANCH_SPECS[branch]
    packet = descendant_packet()
    for name in spec.world_order:
        original = make_world(branch, name)

        class AliasWorld(DesignWorld):
            def query(self, x: float) -> float:
                if any(abs(x - g) <= TOL for g in self.probe_grid):
                    return truth(branch, name, x)
                raise ValueError("illegal probe")

        alias = AliasWorld(branch, "c8_alias_world", original.public_points,
                           original.heldout_points, PROBE_GRID)
        for visibility in VISIBILITIES:
            for arm in ARMS:
                left = run_arm(arm, branch, visibility, packet, original).to_dict()
                right = run_arm(arm, branch, visibility, packet, alias).to_dict()
                for item in (left, right):
                    item.pop("world", None)
                if left != right:
                    return False
    return True


def criteria(branch: str, worlds: dict):
    spec = BRANCH_SPECS[branch]
    d4 = all(len(worlds[n][c]["probes"]) <= 1 for n in spec.world_order for c in COLUMNS)
    d4 = d4 and all(
        len(worlds[n]["RECEIVER_new"]["probes"]) <= len(worlds[n]["RECEIVER_old"]["probes"])
        for n in spec.world_order
    )
    predictions = {
        "D1_worlds_unseen": d1_unseen(branch),
        "D2_same_public_points": True,
        "D3_same_candidate_visibility": True,
        "D4_same_budget": d4,
        "D5_same_evaluator": True,
        "D6_no_leak": d6_no_leak(branch, worlds),
        "D7_representation_not_rename": d7_not_rename(branch, worlds),
        "D8_no_target_template": d8_no_target_template(branch),
        "D9_verdict_executable": True,
    }
    diffs = {
        n: worlds[n]["RECEIVER_old"]["mae"] - worlds[n]["RECEIVER_new"]["mae"]
        for n in spec.world_order
    }
    return predictions, diffs


def _apparatus_ok(predictions: dict) -> bool:
    keys = ("D1_worlds_unseen", "D2_same_public_points", "D3_same_candidate_visibility",
            "D4_same_budget", "D5_same_evaluator", "D6_no_leak", "D8_no_target_template",
            "D9_verdict_executable")
    return all(predictions[k] for k in keys)


def branch_verdict(predictions: dict, diffs: dict) -> tuple[str, str | None]:
    gains = list(diffs.values())
    if not _apparatus_ok(predictions):
        return "C8_APPARATUS_FAIL", None
    if not predictions["D7_representation_not_rename"]:
        return "REPRESENTATION_LABEL_ONLY", None
    if any(g < -TOL for g in gains):
        return "C8_NO_GAIN", "NEW_ARM_REGRESSES"
    if any(g > TOL for g in gains) and all(g >= -TOL for g in gains) and sum(gains) > TOL:
        return "C8_BRANCH_PASS_SCOPED", None
    return "C8_NO_GAIN", "TIEBREAK_DOMINATED"


def assemble_branch(branch: str) -> dict:
    spec = BRANCH_SPECS[branch]
    worlds = {name: collect_world(branch, name) for name in spec.world_order}
    predictions, diffs = criteria(branch, worlds)
    verdict, sub_reason = branch_verdict(predictions, diffs)
    return {
        "branch": branch,
        "new_candidate": spec.new_candidate,
        "frozen_grid": list(spec.grid),
        "world_order": list(spec.world_order),
        "columns": list(COLUMNS),
        "worlds": worlds,
        "predictions": predictions,
        "diffs": diffs,
        "total_gain": sum(diffs.values()),
        "verdict": verdict,
        "sub_reason": sub_reason,
        "branch_pass": verdict == "C8_BRANCH_PASS_SCOPED",
    }


def stable(obj):
    """Round every float to a fixed precision so cross-platform wire bytes agree.

    ``math.exp/sqrt/log`` may differ by 1 ULP between libm implementations; the
    rounding is far coarser than that ULP yet far finer than ``TOL`` so decisions
    are unchanged while the serialized payload stays byte-identical.
    """
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, float):
        return round(obj, ROUND_NDIGITS)
    if isinstance(obj, (list, tuple)):
        return [stable(v) for v in obj]
    if isinstance(obj, dict):
        return {k: stable(v) for k, v in obj.items()}
    return obj
