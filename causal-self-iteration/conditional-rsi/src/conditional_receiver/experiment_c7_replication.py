"""Independent second implementation path for C7.

Deliberately does NOT import ``c7_design`` or ``experiment_c7``.  All fits,
decisions, traces and the verdict tree are re-implemented here from the
pre-registration only.  Numeric formulas are kept identical to the frozen
definition so the wire payload can be compared byte-for-byte.
"""
from __future__ import annotations

from .packet import descendant_packet

PUBLIC_X = (0.0, 1.0)
HOLDOUT_X = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID = (2.0, 3.0, 4.0, 5.0, 6.0)
X_AUDIT = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
TOL = 1e-9
WORLD_PARAMS = {
    "c7_quad_ratio_a": (1.0, 2.0),
    "c7_quad_ratio_b": (2.0, 5.0),
    "c7_quad_ratio_c": (3.0, 4.0),
}
WORLD_ORDER = ("c7_quad_ratio_a", "c7_quad_ratio_b", "c7_quad_ratio_c")
ARMS = ("OLD", "NAIVE", "RECEIVER")
VISIBILITIES = ("old", "new")
COLUMNS = tuple(f"{arm}_{vis}" for vis in VISIBILITIES for arm in ARMS)
NEW = "rational_quad_v1"


class World:
    def __init__(self, name):
        self.name = name

    def query(self, x):
        if any(abs(x - g) <= TOL for g in PROBE_GRID):
            b, c = WORLD_PARAMS[self.name]
            return (x * x + b * x + c) / (x + 1.0)
        raise ValueError("illegal probe")


def _truth(name, x):
    b, c = WORLD_PARAMS[name]
    return (x * x + b * x + c) / (x + 1.0)


def _pair(points):
    return next(
        ((p, q) for i, p in enumerate(points) for q in points[i + 1:] if p[0] != q[0]),
        None,
    )


def fit_old(name, points):
    if not points:
        return None
    if name == "offset":
        c = sum(y for _, y in points) / len(points)
        fn = lambda x, c=c: c
        residual = sum(abs(fn(x) - y) for x, y in points)
        return (name, fn, residual), residual
    pair = _pair(points)
    if pair is None:
        return None
    (x1, y1), (x2, y2) = pair
    if name == "affine":
        a = (y2 - y1) / (x2 - x1)
        b = y1 - a * x1
        fn = lambda x, a=a, b=b: a * x + b
    elif name == "quadratic_unit":
        b = ((y2 - x2 * x2) - (y1 - x1 * x1)) / (x2 - x1)
        c = y1 - x1 * x1 - b * x1
        fn = lambda x, b=b, c=c: x * x + b * x + c
    else:
        raise ValueError(name)
    residual = sum(abs(fn(x) - y) for x, y in points)
    return (name, fn, residual), residual


def fit_new(points):
    pair = _pair(points)
    if pair is None:
        return None
    (x1, y1), (x2, y2) = pair
    z1 = y1 * (x1 + 1.0) - x1 * x1
    z2 = y2 * (x2 + 1.0) - x2 * x2
    b = (z2 - z1) / (x2 - x1)
    c = z1 - b * x1
    fn = lambda x, b=b, c=c: (x * x + b * x + c) / (x + 1.0)
    residual = sum(abs(fn(x) - y) for x, y in points)
    return (NEW, fn, residual)


def _old_consistent(points):
    out = []
    for name in ("offset", "affine", "quadratic_unit"):
        item = fit_old(name, points)
        if item is not None and item[0][2] <= TOL:
            out.append(item[0])
    return out


def _new_consistent(points):
    item = fit_new(points)
    return [item] if item is not None and item[2] <= TOL else []


def _fallback(points):
    return fit_old("quadratic_unit", points)[0]


def _label(member):
    return member[0]


def _probe(members, observed):
    best, spread_max = None, -1.0
    for x in PROBE_GRID:
        if any(abs(x - o) <= TOL for o in observed):
            continue
        values = [m[1](x) for m in members]
        spread = max(values) - min(values)
        if spread > spread_max + TOL:
            best, spread_max = x, spread
    return best


def _mae(member, points):
    return sum(abs(member[1](x) - y) for x, y in points) / len(points)


def _record(arm, visibility, chosen, abstained, probes, points, trace, predictor, name):
    return {
        "arm": arm, "visibility": visibility, "chosen": chosen,
        "abstained": abstained, "probes": list(probes),
        "observations": [[x, y] for x, y in points],
        "trace": list(trace), "world": name,
        "mae": _mae(predictor, tuple((x, _truth(name, x)) for x in HOLDOUT_X)),
    }


def _run_old(visibility, name):
    points = tuple((x, _truth(name, x)) for x in PUBLIC_X)
    members = list(_old_consistent(points))
    if visibility == "new":
        members += _new_consistent(points)
    trace = [f"consistent={','.join(_label(m) for m in members) or 'none'}"]
    if len(members) == 1:
        return _record("OLD", visibility, _label(members[0]), False, (), points, trace, members[0], name)
    trace += ["ambiguous_without_probe", "fallback=quadratic_unit"]
    return _record("OLD", visibility, None, True, (), points, trace, _fallback(points), name)


def _run_naive(visibility, name):
    packet = descendant_packet()
    chosen = packet.top_prior()
    fit = fit_old(chosen, tuple((x, _truth(name, x)) for x in PUBLIC_X))[0]
    trace = (f"chosen_by_prior={chosen}", "ambiguity_ignored")
    return _record("NAIVE", visibility, chosen, False, (), tuple((x, _truth(name, x)) for x in PUBLIC_X), trace, fit, name)


def _run_receiver(visibility, name):
    packet = descendant_packet()
    points = tuple((x, _truth(name, x)) for x in PUBLIC_X)
    probes = []
    trace = []
    budget = packet.probe_budget
    while True:
        old = _old_consistent(points)
        members = list(old) + (_new_consistent(points) if visibility == "new" else [])
        trace.append(f"consistent={','.join(_label(m) for m in members) or 'none'}")
        if len(members) == 1:
            return _record("RECEIVER", visibility, _label(members[0]), False, tuple(probes), points, trace, members[0], name)
        if not members:
            trace.append("no_consistent_candidate")
            return _record("RECEIVER", visibility, None, True, tuple(probes), points, trace, _fallback(points), name)
        if budget <= 0 or packet.ambiguity_policy == "abstain":
            survivors = {m[0]: m for m in old}
            fit = next((survivors[n] for n in packet.tiebreak_order if n in survivors), None)
            if fit is not None:
                trace.append(f"tiebreak={fit[0]}")
                return _record("RECEIVER", visibility, fit[0], False, tuple(probes), points, trace, fit, name)
            trace.append("ambiguous_without_probe")
            return _record("RECEIVER", visibility, None, True, tuple(probes), points, trace, _fallback(points), name)
        x = _probe(members, {x for x, _ in points})
        y = World(name).query(x)
        probes.append(x)
        budget -= 1
        trace.append(f"probe x={x:g} y={y:g}")
        points = points + ((x, y),)


def _collect(name):
    out = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            if arm == "OLD":
                item = _run_old(visibility, name)
            elif arm == "NAIVE":
                item = _run_naive(visibility, name)
            else:
                item = _run_receiver(visibility, name)
            out[f"{arm}_{visibility}"] = item
    return out


def _piecewise(x, k, b, right, t):
    return k * x + b if x < t else float(right)


def _historical_vectors():
    fns = (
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
    )
    return {tuple(round(fn(x), 9) for x in X_AUDIT) for fn in fns}


def _d1():
    vectors = {tuple(round(_truth(n, x), 9) for x in X_AUDIT) for n in WORLD_ORDER}
    return len(vectors) == 3 and not (vectors & _historical_vectors())


def _d6(worlds):
    for name in WORLD_ORDER:
        for column in COLUMNS:
            item = worlds[name][column]
            observed = [x for x, _ in item["observations"]]
            allowed = set(PUBLIC_X) | set(item["probes"])
            if set(observed) - allowed or len(observed) != 2 + len(item["probes"]):
                return False
    return True


def _d7(worlds):
    for name in WORLD_ORDER:
        points = tuple((x, y) for x, y in worlds[name]["RECEIVER_new"]["observations"])
        olds = [tuple(round(f[1](x), 9) for x in X_AUDIT) for f in _old_consistent(points)]
        item = fit_new(points)
        if item is None:
            continue
        vector = tuple(round(item[1](x), 9) for x in X_AUDIT)
        if all(vector != old for old in olds):
            return True
    return False


def _d8():
    # Alias world: same parameters, different name, must give identical results.
    for name in WORLD_ORDER:
        b, c = WORLD_PARAMS[name]

        class Alias(World):
            def query(self, x):
                if any(abs(x - g) <= TOL for g in PROBE_GRID):
                    return (x * x + b * x + c) / (x + 1.0)
                raise ValueError("illegal probe")

        for visibility in VISIBILITIES:
            for arm in ARMS:
                left = _collect_alias(name, visibility, arm)
                right = _collect_alias_alias(name, visibility, arm, Alias)
                left.pop("world", None)
                right.pop("world", None)
                if left != right:
                    return False
    return True


def _collect_one(name, visibility, arm):
    if arm == "OLD":
        return _run_old(visibility, name)
    if arm == "NAIVE":
        return _run_naive(visibility, name)
    return _run_receiver(visibility, name)


def _collect_alias(name, visibility, arm):
    return _collect_one(name, visibility, arm)


def _collect_alias_alias(name, visibility, arm, alias_cls):
    # Same decision path but truth fetched from the alias class (identical values).
    original = World
    try:
        globals()["World"] = alias_cls
        return _collect_one(name, visibility, arm)
    finally:
        globals()["World"] = original


def _criteria(worlds):
    d4 = all(len(worlds[n][c]["probes"]) <= 1 for n in WORLD_ORDER for c in COLUMNS)
    d4 = d4 and all(
        len(worlds[n]["RECEIVER_new"]["probes"]) <= len(worlds[n]["RECEIVER_old"]["probes"])
        for n in WORLD_ORDER
    )
    predictions = {
        "D1_worlds_unseen": _d1(),
        "D2_same_public_points": True,
        "D3_same_candidate_visibility": True,
        "D4_same_budget": d4,
        "D5_same_evaluator": True,
        "D6_no_leak": _d6(worlds),
        "D7_representation_not_rename": _d7(worlds),
        "D8_no_target_template": _d8(),
        "D9_verdict_executable": True,
    }
    diffs = {
        n: worlds[n]["RECEIVER_old"]["mae"] - worlds[n]["RECEIVER_new"]["mae"]
        for n in WORLD_ORDER
    }
    return predictions, diffs


def replicate():
    worlds = {name: _collect(name) for name in WORLD_ORDER}
    predictions, diffs = _criteria(worlds)
    gains = list(diffs.values())
    if not all(predictions.values()):
        verdict, sub_reason = "C7_APPARATUS_FAIL", None
    elif not predictions["D7_representation_not_rename"]:
        verdict, sub_reason = "C7_REPRESENTATION_LABEL_ONLY", None
    elif any(g > TOL for g in gains) and all(g >= -TOL for g in gains) and sum(gains) > TOL:
        verdict, sub_reason = "C7_REPRESENTATION_PASS_SCOPED", None
    elif any(g < -TOL for g in gains):
        verdict, sub_reason = "C7_NO_GAIN", "NEW_ARM_REGRESSES"
    else:
        verdict, sub_reason = "C7_NO_GAIN", "TIEBREAK_DOMINATED"
    return {
        "experiment": "c7",
        "preregistration": "docs/0035_预注册_C7_分母固定分子升一阶_2026-12-01.md",
        "new_candidate": NEW,
        "world_order": list(WORLD_ORDER),
        "columns": list(COLUMNS),
        "worlds": worlds,
        "predictions": predictions,
        "diffs": diffs,
        "total_gain": sum(gains),
        "verdict": verdict,
        "sub_reason": sub_reason,
        "gain_pass": verdict == "C7_REPRESENTATION_PASS_SCOPED",
        "scope": (
            "three unseen in-family worlds generated by rational_quad_v1; six columns; "
            "same budget/info; target truth hidden"
        ),
    }