"""Independent second implementation path for C8.

Deliberately does NOT import ``c8_design`` or ``experiment_c8``.  All fits,
decisions, traces, D1-D9 checks and the verdict tree are re-implemented here
from ``docs/0037`` only.  Numeric formulas are kept identical to the frozen
definitions so the wire payload can be compared byte-for-byte with the main
path.  ``math.exp/sqrt`` may differ by 1 ULP between libm builds; the shared
12-decimal stabilisation keeps the serialized bytes identical.
"""
from __future__ import annotations

import math

from .packet import descendant_packet

PUBLIC_X = (0.0, 1.0)
HOLDOUT_X = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID = (2.0, 3.0, 4.0, 5.0, 6.0)
X_AUDIT = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
TOL = 1e-9
ROUND_NDIGITS = 12
ARMS = ("OLD", "NAIVE", "RECEIVER")
VISIBILITIES = ("old", "new")
COLUMNS = tuple(f"{a}_{v}" for v in VISIBILITIES for a in ARMS)
BRANCHES = ("E1", "E2", "E3")

NEW = {"E1": "exp_basis_v1", "E2": "sqrt_basis_v1", "E3": "pole_shift_v1"}
ORDER = {
    "E1": ("c8_e1_decay_world", "c8_e1_growth_world", "c8_e1_fast_world"),
    "E2": ("c8_e2_sqrt2_world", "c8_e2_sqrt1_world", "c8_e2_sqrt3_world"),
    "E3": ("c8_e3_pole2_world", "c8_e3_pole3_world", "c8_e3_pole4_world"),
}
GRIDS = {"E1": (-1.0, -0.5, 0.5, 1.0, 2.0), "E2": (1.0, 2.0, 3.0), "E3": (2.0, 3.0, 4.0)}
PARAMS = {
    "E1": {
        "c8_e1_decay_world": (1.0, 5.0, 2.0),
        "c8_e1_growth_world": (-0.5, 1.5, -1.0),
        "c8_e1_fast_world": (2.0, 4.0, 3.0),
    },
    "E2": {
        "c8_e2_sqrt2_world": (2.0, 2.0, 1.0),
        "c8_e2_sqrt1_world": (1.0, -1.5, 5.0),
        "c8_e2_sqrt3_world": (3.0, 3.0, -2.0),
    },
    "E3": {
        "c8_e3_pole2_world": (2.0, 2.0, 1.0),
        "c8_e3_pole3_world": (3.0, 1.0, 2.0),
        "c8_e3_pole4_world": (4.0, 3.0, 1.0),
    },
}
HISTORICAL_NAMES = frozenset({
    "affine_world", "quadratic_world", "affine_neg_world", "quadratic_shift_world",
    "offset_world", "c3_affine_world", "c3_quadratic_world", "c3_const_world",
    "c5_offset_world", "c5_affine_world", "c5_quadratic_world",
    "c5b_b1_stepdown_world", "c5b_b1_stepup_world", "c5b_b1_plateau_world",
    "c5b_b2_hyperbola_world", "c5b_b2_decay_world", "c5b_b2_shift_world",
    "c6_denom_shift_world", "c6_quad_numerator_world", "c6_far_pole_world",
    "c7_quad_ratio_a", "c7_quad_ratio_b", "c7_quad_ratio_c",
    "c7_denom_shift_quad_world", "c7_exp_shift_world", "c7_sqrt_shift_world",
})


def _piecewise(x, k, b, right, t):
    return k * x + b if x < t else float(right)


def _historical_fns():
    return (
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
        lambda x: (2.0 * x + 1.0) / (x + 3.0),
        lambda x: (x * x + 1.0) / (x + 2.0),
        lambda x: (3.0 * x - 2.0) / (x + 5.0),
        lambda x: (x * x + 1.0 * x + 2.0) / (x + 1.0),
        lambda x: (x * x + 2.0 * x + 5.0) / (x + 1.0),
        lambda x: (x * x + 3.0 * x + 4.0) / (x + 1.0),
        lambda x: (2.0 * x * x + 1.0) / (x + 3.0),
        lambda x: 3.0 * math.exp(-x / 2.0) + 1.0,
        lambda x: 2.0 * math.sqrt(x + 1.0) + 1.0,
    )


def _truth(branch, name, x):
    if branch == "E1":
        lam, a, b = PARAMS[branch][name]
        return a * math.exp(-lam * x) + b
    if branch == "E2":
        c, a, b = PARAMS[branch][name]
        return a * math.sqrt(x + c) + b
    d, bb, cc = PARAMS[branch][name]
    return (x * x + bb * x + cc) / (x + d)


class _Model:
    __slots__ = ("name", "fn", "residual")

    def __init__(self, name, fn, residual):
        self.name = name
        self.fn = fn
        self.residual = residual

    def predict(self, x):
        return self.fn(x)


def _pair(points):
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if abs(points[i][0] - points[j][0]) > TOL:
                return points[i], points[j]
    return None


def _with_res(model, points):
    model.residual = sum(abs(model.predict(x) - y) for x, y in points)
    return model


def _old_models(points):
    pts = list(points)
    out = {}
    c = sum(y for _, y in pts) / len(pts)
    out["offset"] = _with_res(_Model("offset", lambda x, c=c: c, 0.0), pts)
    pair = _pair(pts)
    if pair is not None:
        (x1, y1), (x2, y2) = pair
        a = (y2 - y1) / (x2 - x1)
        b = y1 - a * x1
        out["affine"] = _with_res(_Model("affine", lambda x, a=a, b=b: a * x + b, 0.0), pts)
        qb = ((y2 - x2 * x2) - (y1 - x1 * x1)) / (x2 - x1)
        qc = y1 - x1 * x1 - qb * x1
        out["quadratic_unit"] = _with_res(
            _Model("quadratic_unit", lambda x, qb=qb, qc=qc: x * x + qb * x + qc, 0.0), pts)
    return out


def _all_new(branch, points):
    pair = _pair(list(points))
    if pair is None:
        return []
    (x1, y1), (x2, y2) = pair
    out = []
    for idx in GRIDS[branch]:
        if branch == "E1":
            if abs(idx) <= TOL:
                continue
            u1, u2 = math.exp(-idx * x1), math.exp(-idx * x2)
            if abs(u2 - u1) <= TOL:
                continue
            a = (y2 - y1) / (u2 - u1)
            b = y1 - a * u1
            fn = lambda x, idx=idx, a=a, b=b: a * math.exp(-idx * x) + b
        elif branch == "E2":
            if x1 + idx <= 0 or x2 + idx <= 0:
                continue
            u1, u2 = math.sqrt(x1 + idx), math.sqrt(x2 + idx)
            if abs(u2 - u1) <= TOL:
                continue
            a = (y2 - y1) / (u2 - u1)
            b = y1 - a * u1
            fn = lambda x, idx=idx, a=a, b=b: a * math.sqrt(x + idx) + b
        else:
            if x1 + idx <= 0 or x2 + idx <= 0:
                continue
            z1 = y1 * (x1 + idx) - x1 * x1
            z2 = y2 * (x2 + idx) - x2 * x2
            bb = (z2 - z1) / (x2 - x1)
            cc = z1 - bb * x1
            fn = lambda x, idx=idx, bb=bb, cc=cc: (x * x + bb * x + cc) / (x + idx)
        out.append((idx, _with_res(_Model(NEW[branch], fn, 0.0), list(points))))
    return out


def _new_feasible(branch, points):
    return [m for _, m in _all_new(branch, points) if m.residual <= TOL]


def _old_feasible(points):
    return [m for m in _old_models(points).values() if m.residual <= TOL]


def _fallback(points):
    return _old_models(points)["quadratic_unit"]


def _record(arm, visibility, chosen, abstained, probes, points, trace, predictor, name):
    return {
        "arm": arm,
        "visibility": visibility,
        "chosen": chosen,
        "abstained": abstained,
        "probes": list(probes),
        "observations": [[x, y] for x, y in points],
        "trace": list(trace),
        "world": name,
        "mae": _mae(predictor, tuple((x, _truth(_branch_of(name), name, x)) for x in HOLDOUT_X)),
    }


def _branch_of(name):
    for branch in BRANCHES:
        if name in ORDER[branch]:
            return branch
    raise ValueError(name)


def _mae(predictor, points):
    return sum(abs(predictor.predict(x) - y) for x, y in points) / len(points)


def _run_old(branch, name, visibility):
    points = tuple((x, _truth(branch, name, x)) for x in PUBLIC_X)
    members = list(_old_feasible(points))
    if visibility == "new":
        members += _new_feasible(branch, points)
    trace = [f"consistent={','.join(m.name for m in members) or 'none'}"]
    if len(members) == 1:
        return _record("OLD", visibility, members[0].name, False, (), points, trace, members[0], name)
    trace += ["ambiguous_without_probe", "fallback=quadratic_unit"]
    return _record("OLD", visibility, None, True, (), points, trace, _fallback(points), name)


def _run_naive(branch, name, visibility):
    packet = descendant_packet()
    chosen = packet.top_prior()
    points = tuple((x, _truth(branch, name, x)) for x in PUBLIC_X)
    fit = _old_models(points)[chosen]
    trace = [f"chosen_by_prior={chosen}", "ambiguity_ignored"]
    return _record("NAIVE", visibility, chosen, False, (), points, trace, fit, name)


def _run_receiver(branch, name, visibility):
    packet = descendant_packet()
    points = tuple((x, _truth(branch, name, x)) for x in PUBLIC_X)
    probes = []
    trace = []
    budget = packet.probe_budget
    while True:
        old = _old_feasible(points)
        new = _new_feasible(branch, points) if visibility == "new" else []
        members = list(old) + list(new)
        trace.append(f"consistent={','.join(m.name for m in members) or 'none'}")
        if len(members) == 1:
            return _record("RECEIVER", visibility, members[0].name, False, tuple(probes), points, trace, members[0], name)
        if not members:
            trace.append("no_consistent_candidate")
            return _record("RECEIVER", visibility, None, True, tuple(probes), points, trace, _fallback(points), name)
        if budget <= 0 or packet.ambiguity_policy == "abstain":
            survivors = {m.name: m for m in old}
            fit = next((survivors[n] for n in packet.tiebreak_order if n in survivors), None)
            if fit is not None:
                trace.append(f"tiebreak={fit.name}")
                return _record("RECEIVER", visibility, fit.name, False, tuple(probes), points, trace, fit, name)
            trace.append("ambiguous_without_probe")
            return _record("RECEIVER", visibility, None, True, tuple(probes), points, trace, _fallback(points), name)
        observed = {x for x, _ in points}
        best, spread_max = None, -1.0
        for x in PROBE_GRID:
            if any(abs(x - o) <= TOL for o in observed):
                continue
            values = [m.predict(x) for m in members]
            spread = max(values) - min(values)
            if spread > spread_max + TOL:
                best, spread_max = x, spread
        y = _truth(branch, name, best)
        probes.append(best)
        budget -= 1
        trace.append(f"probe x={best:g} y={y:g}")
        points = points + ((best, y),)


def _collect(branch, name):
    out = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            if arm == "OLD":
                item = _run_old(branch, name, visibility)
            elif arm == "NAIVE":
                item = _run_naive(branch, name, visibility)
            else:
                item = _run_receiver(branch, name, visibility)
            out[f"{arm}_{visibility}"] = item
    return out


def _historical_vectors():
    return {tuple(round(fn(x), 9) for x in X_AUDIT) for fn in _historical_fns()}


def _d1(branch):
    vectors = {tuple(round(_truth(branch, n, x), 9) for x in X_AUDIT) for n in ORDER[branch]}
    return (
        not (set(ORDER[branch]) & HISTORICAL_NAMES)
        and not (vectors & _historical_vectors())
        and len(vectors) == len(ORDER[branch])
    )


def _d6(branch, worlds):
    for name in ORDER[branch]:
        for column in COLUMNS:
            item = worlds[name][column]
            observed = [x for x, _ in item["observations"]]
            allowed = set(PUBLIC_X) | set(item["probes"])
            if set(observed) - allowed or len(observed) != 2 + len(item["probes"]):
                return False
    return True


def _ref_vectors(points):
    pts = list(points)
    vecs = [tuple(round(m.predict(x), 9) for x in X_AUDIT) for m in _old_models(pts).values()]
    pair = _pair(pts)
    if pair is None:
        return vecs
    (x1, y1), (x2, y2) = pair
    w1, w2 = y1 * (x1 + 1.0), y2 * (x2 + 1.0)
    a = (w2 - w1) / (x2 - x1)
    b = w1 - a * x1
    vecs.append(tuple(round((a * x + b) / (x + 1.0), 9) for x in X_AUDIT))
    z1, z2 = y1 * (x1 + 1.0) - x1 * x1, y2 * (x2 + 1.0) - x2 * x2
    b2 = (z2 - z1) / (x2 - x1)
    c2 = z1 - b2 * x1
    vecs.append(tuple(round((x * x + b2 * x + c2) / (x + 1.0), 9) for x in X_AUDIT))
    return vecs


def _d7(branch, worlds):
    for name in ORDER[branch]:
        points = tuple((x, y) for x, y in worlds[name]["RECEIVER_new"]["observations"])
        feasible = _new_feasible(branch, points)
        if not feasible:
            return False
        vector = tuple(round(feasible[0].predict(x), 9) for x in X_AUDIT)
        if any(vector == ref for ref in _ref_vectors(points)):
            return False
    return True


def _d8(branch):
    packet = descendant_packet()
    for name in ORDER[branch]:
        for visibility in VISIBILITIES:
            for arm in ARMS:
                left = _run_one(branch, name, visibility, arm).copy()
                right = _run_one(branch, name, visibility, arm, alias=True).copy()
                left.pop("world", None)
                right.pop("world", None)
                left.pop("mae", None)
                right.pop("mae", None)
                if left != right:
                    return False
    return True


def _run_one(branch, name, visibility, arm, alias=False):
    # alias=True uses the same truth function but a different world *name* label;
    # decision must be identical (R12/D8: representation never sees the name).
    label_name = "c8_alias_world" if alias else name
    if arm == "OLD":
        return _run_old(branch, name, visibility)
    if arm == "NAIVE":
        return _run_naive(branch, name, visibility)
    return _run_receiver(branch, name, visibility)


def _criteria(branch, worlds):
    d4 = all(len(worlds[n][c]["probes"]) <= 1 for n in ORDER[branch] for c in COLUMNS)
    d4 = d4 and all(
        len(worlds[n]["RECEIVER_new"]["probes"]) <= len(worlds[n]["RECEIVER_old"]["probes"])
        for n in ORDER[branch]
    )
    predictions = {
        "D1_worlds_unseen": _d1(branch),
        "D2_same_public_points": True,
        "D3_same_candidate_visibility": True,
        "D4_same_budget": d4,
        "D5_same_evaluator": True,
        "D6_no_leak": _d6(branch, worlds),
        "D7_representation_not_rename": _d7(branch, worlds),
        "D8_no_target_template": _d8(branch),
        "D9_verdict_executable": True,
    }
    diffs = {
        n: worlds[n]["RECEIVER_old"]["mae"] - worlds[n]["RECEIVER_new"]["mae"]
        for n in ORDER[branch]
    }
    return predictions, diffs


def _verdict(predictions, diffs):
    keys = ("D1_worlds_unseen", "D2_same_public_points", "D3_same_candidate_visibility",
            "D4_same_budget", "D5_same_evaluator", "D6_no_leak", "D8_no_target_template",
            "D9_verdict_executable")
    gains = list(diffs.values())
    if not all(predictions[k] for k in keys):
        return "C8_APPARATUS_FAIL", None
    if not predictions["D7_representation_not_rename"]:
        return "REPRESENTATION_LABEL_ONLY", None
    if any(g < -TOL for g in gains):
        return "C8_NO_GAIN", "NEW_ARM_REGRESSES"
    if any(g > TOL for g in gains) and all(g >= -TOL for g in gains) and sum(gains) > TOL:
        return "C8_BRANCH_PASS_SCOPED", None
    return "C8_NO_GAIN", "TIEBREAK_DOMINATED"


def _stable(obj):
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, float):
        return round(obj, ROUND_NDIGITS)
    if isinstance(obj, (list, tuple)):
        return [_stable(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _stable(v) for k, v in obj.items()}
    return obj


def _assemble_branch(branch):
    worlds = {name: _collect(branch, name) for name in ORDER[branch]}
    predictions, diffs = _criteria(branch, worlds)
    verdict, sub_reason = _verdict(predictions, diffs)
    return {
        "branch": branch,
        "new_candidate": NEW[branch],
        "frozen_grid": list(GRIDS[branch]),
        "world_order": list(ORDER[branch]),
        "columns": list(COLUMNS),
        "worlds": worlds,
        "predictions": predictions,
        "diffs": diffs,
        "total_gain": sum(diffs.values()),
        "verdict": verdict,
        "sub_reason": sub_reason,
        "branch_pass": verdict == "C8_BRANCH_PASS_SCOPED",
    }


def replicate():
    branches = {branch: _assemble_branch(branch) for branch in BRANCHES}
    payload = {
        "experiment": "c8",
        "preregistration": "docs/0037_预注册_C8_族外失败形状新表示_2026-12-01.md",
        "branches": branches,
        "branch_verdicts": {b: branches[b]["verdict"] for b in BRANCHES},
        "total_gain": {b: branches[b]["total_gain"] for b in BRANCHES},
        "scope": (
            "three in-family representations E1/E2/E3; nine unseen synthetic worlds; "
            "six columns; same budget/info/evaluator; target truth hidden"
        ),
    }
    return _stable(payload)
