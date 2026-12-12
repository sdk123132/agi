"""C7-2 out-of-family audit for rational_quad_v1.

Deliberately does NOT import c7_design, experiment_c7 or
experiment_c7_replication.  Fits, probe selection, abstention and scoring are
re-implemented here from docs/0035 section 8.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_X = (0.0, 1.0)
HOLDOUT_X = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID = (2.0, 3.0, 4.0, 5.0, 6.0)
TOL = 1e-9
WORLDS = {
    "c7_denom_shift_quad_world": lambda x: (2.0 * x * x + 1.0) / (x + 3.0),
    "c7_exp_shift_world": lambda x: 3.0 * math.exp(-x / 2.0) + 1.0,
    "c7_sqrt_shift_world": lambda x: 2.0 * math.sqrt(x + 1.0) + 1.0,
}
WORLD_ORDER = tuple(WORLDS)


class World:
    def __init__(self, name):
        self.name = name

    def query(self, x):
        if any(abs(x - g) <= TOL for g in PROBE_GRID):
            return WORLDS[self.name](x)
        raise ValueError("illegal probe")


class Model:
    def __init__(self, name, predict):
        self.name = name
        self.predict = predict


def _pair(points):
    return next(
        ((a, b) for i, a in enumerate(points) for b in points[i + 1:] if abs(a[0] - b[0]) > TOL),
        None,
    )


def fit(name, points):
    if not points:
        return None
    if name == "offset":
        c = sum(y for _, y in points) / len(points)
        model = Model(name, lambda x, c=c: c)
    else:
        pair = _pair(points)
        if pair is None:
            return None
        (x1, y1), (x2, y2) = pair
        if name == "affine":
            a = (y2 - y1) / (x2 - x1)
            b = y1 - a * x1
            model = Model(name, lambda x, a=a, b=b: a * x + b)
        elif name == "quadratic_unit":
            b = ((y2 - x2 * x2) - (y1 - x1 * x1)) / (x2 - x1)
            c = y1 - x1 * x1 - b * x1
            model = Model(name, lambda x, b=b, c=c: x * x + b * x + c)
        elif name == "rational_quad":
            z1 = y1 * (x1 + 1.0) - x1 * x1
            z2 = y2 * (x2 + 1.0) - x2 * x2
            b = (z2 - z1) / (x2 - x1)
            c = z1 - b * x1
            model = Model(name, lambda x, b=b, c=c: (x * x + b * x + c) / (x + 1.0))
        else:
            raise ValueError(name)
    residual = sum(abs(model.predict(x) - y) for x, y in points)
    return model, residual


def consistent(points, candidates):
    out = []
    for name in candidates:
        item = fit(name, points)
        if item is not None and item[1] <= TOL:
            out.append(item[0])
    return out


def mae(model, world_name):
    return sum(abs(model.predict(x) - WORLDS[world_name](x)) for x in HOLDOUT_X) / len(HOLDOUT_X)


def fallback(points):
    return fit("quadratic_unit", points)[0]


def decide(world, candidates):
    points = tuple((x, WORLDS[world.name](x)) for x in PUBLIC_X)
    probes = []
    budget = 1
    while True:
        members = consistent(points, candidates)
        if len(members) == 1:
            return members[0], probes
        if not members:
            return fallback(points), probes
        if budget <= 0:
            return fallback(points), probes
        spreads = []
        for x in PROBE_GRID:
            if any(abs(x - px) <= TOL for px, _ in points):
                continue
            vals = [m.predict(x) for m in members]
            spreads.append((max(vals) - min(vals), x))
        x = max(spreads)[1] if spreads else None
        if x is None:
            return fallback(points), probes
        points = points + ((x, world.query(x)),)
        probes.append(x)
        budget -= 1


def audit():
    rows = {}
    for name in WORLD_ORDER:
        world = World(name)
        old_model, old_probes = decide(world, ("offset", "affine", "quadratic_unit"))
        new_model, new_probes = decide(world, ("offset", "affine", "quadratic_unit", "rational_quad"))
        old_mae, new_mae = mae(old_model, name), mae(new_model, name)
        rows[name] = {
            "old_mae": round(old_mae, 12),
            "new_mae": round(new_mae, 12),
            "gain": round(old_mae - new_mae, 12),
            "old_chosen": old_model.name,
            "new_chosen": new_model.name,
            "old_probes": list(old_probes),
            "new_probes": list(new_probes),
        }
    gains = [r["gain"] for r in rows.values()]
    if any(g < -TOL for g in gains):
        verdict = "C7_REGRESSES_OUT_OF_FAMILY"
    elif any(g > TOL for g in gains) and all(g >= -TOL for g in gains):
        verdict = "C7_GENERALIZES_SCOPED"
    elif all(abs(g) <= TOL for g in gains):
        verdict = "C7_GENERALIZATION_BOUNDED"
    else:
        verdict = "C7_AUDIT_APPARATUS_FAIL"
    return {
        "experiment": "C7-2",
        "independent_implementation": True,
        "new_candidate": "rational_quad_v1",
        "worlds": rows,
        "verdict": verdict,
        "scope": "three out-of-family worlds; same budget/info/evaluator",
    }


def canonical(payload):
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.exists():
        print("NOOP_EXISTS")
        return 3
    a, b = audit(), audit()
    if canonical(a) != canonical(b):
        print("NONDETERMINISTIC")
        return 1
    data = canonical(a)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(json.dumps({
        "out": str(args.out), "verdict": a["verdict"],
        "sha256": hashlib.sha256(data).hexdigest(), "worlds": a["worlds"],
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())