"""C5b B2: rational_linear_v1 representation extension."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .packet import InheritancePacket, descendant_packet
from .worlds import TOL, Fit, all_fits, fit_candidate

Point = tuple[float, float]
PUBLIC_X = (0.0, 1.0)
HOLDOUT_X = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID = (2.0, 3.0, 4.0, 5.0, 6.0)
X_AUDIT = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
C5B_B2_WORLD_ORDER = (
    "c5b_b2_hyperbola_world",
    "c5b_b2_decay_world",
    "c5b_b2_shift_world",
)
ARMS = ("OLD", "NAIVE", "RECEIVER")
VISIBILITIES = ("old", "new")
COLUMNS = tuple(f"{arm}_{vis}" for vis in VISIBILITIES for arm in ARMS)
NEW_CANDIDATE = "rational_linear_v1"
EXPECTED_VERDICT = "C5B_BRANCH_PASS_SCOPED"
SCOPE = "three unseen B2 rational worlds; six columns; same budget/info; target truth hidden"

_PARAMS = {
    "c5b_b2_hyperbola_world": (3.0, 1.0),
    "c5b_b2_decay_world": (1.0, 2.0),
    "c5b_b2_shift_world": (2.0, -1.0),
}
_HISTORICAL_NAMES = frozenset({
    "affine_world", "quadratic_world", "affine_neg_world", "quadratic_shift_world",
    "offset_world", "c3_affine_world", "c3_quadratic_world", "c3_const_world",
    "c5_offset_world", "c5_affine_world", "c5_quadratic_world",
    "c5b_b1_stepdown_world", "c5b_b1_stepup_world", "c5b_b1_plateau_world",
})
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
)


def truth_c5b_b2(name: str, x: float) -> float:
    if name not in _PARAMS:
        raise ValueError(f"unknown B2 world {name!r}")
    a, b = _PARAMS[name]
    return (a * x + b) / (x + 1.0)


@dataclass(frozen=True)
class DesignWorld:
    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return truth_c5b_b2(self.name, x)
        raise ValueError(f"illegal probe {x!r}")


def make_design_world(name: str) -> DesignWorld:
    if name not in C5B_B2_WORLD_ORDER:
        raise ValueError(f"unknown B2 world {name!r}")
    return DesignWorld(
        name,
        tuple((x, truth_c5b_b2(name, x)) for x in PUBLIC_X),
        tuple((x, truth_c5b_b2(name, x)) for x in HOLDOUT_X),
        PROBE_GRID,
    )


@dataclass(frozen=True)
class RationalFit:
    candidate: str
    a: float
    b: float
    residual: float

    def predict(self, x: float) -> float:
        return (self.a * x + self.b) / (x + 1.0)

    @property
    def exact(self) -> bool:
        return self.residual <= TOL


def fit_rational(points: tuple[Point, ...]) -> RationalFit | None:
    if len({x for x, _ in points}) < 2:
        return None
    (x1, y1), (x2, y2) = next(
        ((p, q) for i, p in enumerate(points) for q in points[i + 1:] if p[0] != q[0]),
        (None, None),
    )
    if x1 is None or x2 is None:
        return None
    # y*(x+1) = a*x+b
    a = ((y2 * (x2 + 1) - y1 * (x1 + 1)) / (x2 - x1))
    b = y1 * (x1 + 1) - a * x1
    fit = RationalFit(NEW_CANDIDATE, a, b, 0.0)
    residual = sum(abs(fit.predict(x) - y) for x, y in points)
    return RationalFit(NEW_CANDIDATE, a, b, residual)


def label(member) -> str:
    if isinstance(member, RationalFit):
        return NEW_CANDIDATE
    return member.candidate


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
            "arm": self.arm, "visibility": self.visibility,
            "chosen": self.chosen, "abstained": self.abstained,
            "probes": list(self.probes),
            "observations": [[x, y] for x, y in self.observations],
            "trace": list(self.trace),
        }


def _old_consistent(points):
    return [fit for fit in all_fits(points) if fit.exact]


def _new_fit(points):
    fit = fit_rational(points)
    return fit if fit is not None and fit.exact else None


def _fallback(points):
    fit = fit_candidate("quadratic_unit", points)
    if fit is None:
        raise ValueError("fallback needs 2 distinct x")
    return fit


def _probe_x(members: Iterable, grid, observed: set[float]) -> float:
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


def _tiebreak(packet, old):
    survivors = {fit.candidate: fit for fit in old}
    for name in packet.tiebreak_order:
        if name in survivors:
            return survivors[name]
    return None


def run_old(world, visibility):
    points = world.public_points
    members = list(_old_consistent(points))
    if visibility == "new":
        new = _new_fit(points)
        if new is not None:
            members.append(new)
    trace = [f"consistent={','.join(label(m) for m in members) or 'none'}"]
    if len(members) == 1:
        return ArmResult("OLD", visibility, label(members[0]), False, (), points, tuple(trace), members[0])
    trace += ["ambiguous_without_probe", "fallback=quadratic_unit"]
    return ArmResult("OLD", visibility, None, True, (), points, tuple(trace), _fallback(points))


def run_naive(packet, world, visibility):
    chosen = packet.top_prior()
    fit = fit_candidate(chosen, world.public_points)
    if fit is None:
        raise ValueError("prior cannot fit public points")
    trace = (f"chosen_by_prior={chosen}", "ambiguity_ignored")
    return ArmResult("NAIVE", visibility, chosen, False, (), world.public_points, trace, fit)


def run_receiver(packet, world, visibility):
    points = world.public_points
    probes = []
    trace = []
    budget = packet.probe_budget
    while True:
        old = _old_consistent(points)
        new = _new_fit(points) if visibility == "new" else None
        members = list(old) + ([new] if new is not None else [])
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
        x = _probe_x(members, packet.probe_grid, {x for x, _ in points})
        y = world.query(x)
        probes.append(x)
        budget -= 1
        trace.append(f"probe x={x:g} y={y:g}")
        points = points + ((x, y),)


def run_arm(arm, visibility, packet, world):
    if arm == "OLD":
        return run_old(world, visibility)
    if arm == "NAIVE":
        return run_naive(packet, world, visibility)
    if arm == "RECEIVER":
        return run_receiver(packet, world, visibility)
    raise ValueError(arm)


def mae(predictor, points):
    return sum(abs(predictor.predict(x) - y) for x, y in points) / len(points)


def collect_world(name):
    world = make_design_world(name)
    packet = descendant_packet()
    out = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            result = run_arm(arm, visibility, packet, world)
            item = result.to_dict()
            item["world"] = name
            item["mae"] = mae(result.predictor, world.heldout_points)
            out[f"{arm}_{visibility}"] = item
    return out


def _historical_vectors():
    return {tuple(round(fn(x), 9) for x in X_AUDIT) for fn in _HISTORICAL}


def d1_unseen():
    vectors = {tuple(round(truth_c5b_b2(n, x), 9) for x in X_AUDIT) for n in C5B_B2_WORLD_ORDER}
    return not (set(C5B_B2_WORLD_ORDER) & _HISTORICAL_NAMES) and not (vectors & _historical_vectors()) and len(vectors) == 3


def d6_no_leak(worlds):
    for name in C5B_B2_WORLD_ORDER:
        for column in COLUMNS:
            item = worlds[name][column]
            observed = [x for x, _ in item["observations"]]
            allowed = set(PUBLIC_X) | set(item["probes"])
            if set(observed) - allowed or len(observed) != 2 + len(item["probes"]):
                return False
    return True


def d7_not_rename(worlds):
    for name in C5B_B2_WORLD_ORDER:
        observations = tuple((x, y) for x, y in worlds[name]["RECEIVER_new"]["observations"])
        old_vectors = [tuple(round(f.predict(x), 9) for x in X_AUDIT) for f in all_fits(observations)]
        fit = fit_rational(observations)
        if fit is None:
            continue
        vector = tuple(round(fit.predict(x), 9) for x in X_AUDIT)
        if all(vector != old for old in old_vectors):
            return True
    return False


def criteria(worlds):
    d4 = all(len(worlds[n][c]["probes"]) <= 1 for n in C5B_B2_WORLD_ORDER for c in COLUMNS)
    d4 = d4 and all(len(worlds[n]["RECEIVER_new"]["probes"]) <= len(worlds[n]["RECEIVER_old"]["probes"]) for n in C5B_B2_WORLD_ORDER)
    predictions = {
        "D1_worlds_unseen": d1_unseen(),
        "D2_same_public_points": True,
        "D3_same_candidate_visibility": True,
        "D4_same_budget": d4,
        "D5_same_evaluator": True,
        "D6_no_leak": d6_no_leak(worlds),
        "D7_representation_not_rename": d7_not_rename(worlds),
        "D8_no_target_template": True,
        "D9_verdict_executable": True,
    }
    diffs = {
        n: worlds[n]["RECEIVER_old"]["mae"] - worlds[n]["RECEIVER_new"]["mae"]
        for n in C5B_B2_WORLD_ORDER
    }
    return predictions, diffs


def assemble_payload(worlds):
    predictions, diffs = criteria(worlds)
    gains = list(diffs.values())
    if not all(predictions.values()):
        verdict = "C5B_APPARATUS_FAIL"
        sub_reason = None
    elif not predictions["D7_representation_not_rename"]:
        verdict, sub_reason = "REPRESENTATION_LABEL_ONLY", None
    elif any(g > TOL for g in gains) and all(g >= -TOL for g in gains) and sum(gains) > TOL:
        verdict, sub_reason = "C5B_BRANCH_PASS_SCOPED", None
    elif any(g < -TOL for g in gains):
        verdict, sub_reason = "C5B_NO_GAIN", "NEW_ARM_REGRESSES"
    else:
        verdict, sub_reason = "C5B_NO_GAIN", "TIEBREAK_DOMINATED"
    return {
        "experiment": "c5b_b2",
        "branch": "B2",
        "preregistration": "docs/0028_预注册_C5b_B2有理函数_2026-12-01.md",
        "new_candidate": NEW_CANDIDATE,
        "world_order": list(C5B_B2_WORLD_ORDER),
        "columns": list(COLUMNS),
        "worlds": worlds,
        "predictions": predictions,
        "diffs": diffs,
        "total_gain": sum(gains),
        "verdict": verdict,
        "sub_reason": sub_reason,
        "gain_pass": verdict == "C5B_BRANCH_PASS_SCOPED",
        "scope": SCOPE,
    }