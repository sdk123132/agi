"""C8-0 prerequisite derivation (exploratory, not a verdict).

Replays the frozen C7 apparatus (worlds.py / c7_design.py semantics) against
the three C8 candidate families to fill the *analytical prediction table* of
docs/0037.  It writes nothing to results/; it is a derivation aid only.
"""
from __future__ import annotations

import json
import math

TOL = 1e-9
PUBLIC_X = (0.0, 1.0)
HOLDOUT_X = (2.0, 3.0, 4.0, 5.0)
PROBE_GRID = (2.0, 3.0, 4.0, 5.0, 6.0)
X_AUDIT = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)

# ---------------------------------------------------------------- world truths
def e1(x, lam, a, b):
    return a * math.exp(-lam * x) + b


def e2(x, c, a, b):
    return a * math.sqrt(x + c) + b


def e3(x, d, bb, cc):
    return (x * x + bb * x + cc) / (x + d)


E1_WORLDS = {
    "c8_e1_decay_world": (1.0, 5.0, 2.0),
    "c8_e1_growth_world": (-0.5, 1.5, -1.0),
    "c8_e1_fast_world": (2.0, 4.0, 3.0),
}
E2_WORLDS = {
    "c8_e2_sqrt2_world": (2.0, 2.0, 1.0),
    "c8_e2_sqrt1_world": (1.0, -1.5, 5.0),
    "c8_e2_sqrt3_world": (3.0, 3.0, -2.0),
}
E3_WORLDS = {
    "c8_e3_pole2_world": (2.0, 2.0, 1.0),
    "c8_e3_pole3_world": (3.0, 1.0, 2.0),
    "c8_e3_pole4_world": (4.0, 3.0, 1.0),
}

E1_LAM = (-1.0, -0.5, 0.5, 1.0, 2.0)
E2_C = (1.0, 2.0, 3.0)
E3_D = (2.0, 3.0, 4.0)


def truth_of(branch, name, x):
    if branch == "E1":
        lam, a, b = E1_WORLDS[name]
        return e1(x, lam, a, b)
    if branch == "E2":
        c, a, b = E2_WORLDS[name]
        return e2(x, c, a, b)
    d, bb, cc = E3_WORLDS[name]
    return e3(x, d, bb, cc)


# ------------------------------------------------------------ old candidates
def _two(points):
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if abs(points[i][0] - points[j][0]) > TOL:
                return points[i], points[j]
    return None


def fit_old(points):
    out = []
    (x1, y1), (x2, y2) = _two(points)
    # offset
    c = sum(y for _, y in points) / len(points)
    out.append(("offset", (c,), lambda x, p=(c,): p[0], sum(abs(c - y) for _, y in points)))
    a = (y2 - y1) / (x2 - x1)
    b = y1 - a * x1
    out.append(("affine", (a, b), lambda x, p=(a, b): p[0] * x + p[1],
                sum(abs(a * xx + b - yy) for xx, yy in points)))
    qb = ((y2 - x2 * x2) - (y1 - x1 * x1)) / (x2 - x1)
    qc = y1 - x1 * x1 - qb * x1
    out.append(("quadratic_unit", (qb, qc),
                lambda x, p=(qb, qc): x * x + p[0] * x + p[1],
                sum(abs(xx * xx + qb * xx + qc - yy) for xx, yy in points)))
    return out


# ---------------------------------------------------------------- new fits
def fit_e1(points, lam):
    (x1, y1), (x2, y2) = _two(points)
    u1, u2 = math.exp(-lam * x1), math.exp(-lam * x2)
    if abs(u2 - u1) <= TOL:
        return None
    a = (y2 - y1) / (u2 - u1)
    b = y1 - a * u1
    return ("exp_basis_v1", (lam, a, b), lambda x, p=(lam, a, b): p[1] * math.exp(-p[0] * x) + p[2],
            sum(abs(a * math.exp(-lam * xx) + b - yy) for xx, yy in points))


def fit_e2(points, c):
    (x1, y1), (x2, y2) = _two(points)
    if x1 + c <= 0 or x2 + c <= 0:
        return None
    u1, u2 = math.sqrt(x1 + c), math.sqrt(x2 + c)
    if abs(u2 - u1) <= TOL:
        return None
    a = (y2 - y1) / (u2 - u1)
    b = y1 - a * u1
    return ("sqrt_basis_v1", (c, a, b), lambda x, p=(c, a, b): p[1] * math.sqrt(x + p[0]) + p[2],
            sum(abs(a * math.sqrt(xx + c) + b - yy) for xx, yy in points))


def fit_e3(points, d):
    (x1, y1), (x2, y2) = _two(points)
    if x1 + d <= 0 or x2 + d <= 0:
        return None
    z1 = y1 * (x1 + d) - x1 * x1
    z2 = y2 * (x2 + d) - x2 * x2
    bb = (z2 - z1) / (x2 - x1)
    cc = z1 - bb * x1
    return ("pole_shift_v1", (d, bb, cc),
            lambda x, p=(d, bb, cc): (x * x + p[1] * x + p[2]) / (x + p[0]),
            sum(abs((xx * xx + bb * xx + cc) / (xx + d) - yy) for xx, yy in points))


def new_fits(branch, points):
    if branch == "E1":
        return [f for lam in E1_LAM if (f := fit_e1(points, lam)) is not None]
    if branch == "E2":
        return [f for c in E2_C if (f := fit_e2(points, c)) is not None]
    return [f for d in E3_D if (f := fit_e3(points, d)) is not None]


# ---------------------------------------------------------------- apparatus
def probe_x(members, observed_x):
    best, best_spread = None, -1.0
    for x in PROBE_GRID:
        if any(abs(x - o) <= TOL for o in observed_x):
            continue
        vals = [m[2](x) for m in members]
        spread = max(vals) - min(vals)
        if spread > best_spread + TOL:
            best, best_spread = x, spread
    return best


def run_receiver(branch, name, visibility):
    points = tuple((x, truth_of(branch, name, x)) for x in PUBLIC_X)
    probes = []
    budget = 1
    while True:
        old = [f for f in fit_old(points) if f[3] <= TOL]
        new = [f for f in new_fits(branch, points) if f[3] <= TOL] if visibility == "new" else []
        members = old + new
        if len(members) == 1:
            return {"chosen": members[0][0], "abstained": False, "probes": probes,
                    "predict": members[0][2], "trace": [f"consistent={members[0][0]}"]}
        if not members:
            fb = next(f for f in fit_old(points) if f[0] == "quadratic_unit")
            return {"chosen": None, "abstained": True, "probes": probes,
                    "predict": fb[2], "trace": ["no_consistent_candidate"]}
        if budget <= 0:
            sur = {f[0]: f for f in old}
            for cand in ("offset", "affine", "quadratic_unit"):
                if cand in sur:
                    return {"chosen": cand, "abstained": False, "probes": probes,
                            "predict": sur[cand][2], "trace": [f"tiebreak={cand}"]}
            fb = next(f for f in fit_old(points) if f[0] == "quadratic_unit")
            return {"chosen": None, "abstained": True, "probes": probes,
                    "predict": fb[2], "trace": ["ambiguous_without_probe"]}
        x = probe_x(members, {px for px, _ in points})
        y = truth_of(branch, name, x)
        probes.append(x)
        budget -= 1
        points = points + ((x, y),)


def run_old(branch, name, visibility):
    points = tuple((x, truth_of(branch, name, x)) for x in PUBLIC_X)
    members = [f for f in fit_old(points) if f[3] <= TOL]
    if visibility == "new":
        members += [f for f in new_fits(branch, points) if f[3] <= TOL]
    if len(members) == 1:
        return {"chosen": members[0][0], "abstained": False, "probes": [],
                "predict": members[0][2]}
    fb = next(f for f in fit_old(points) if f[0] == "quadratic_unit")
    return {"chosen": None, "abstained": True, "probes": [], "predict": fb[2]}


def run_naive(branch, name, visibility):
    points = tuple((x, truth_of(branch, name, x)) for x in PUBLIC_X)
    a = 3.0
    fit = next(f for f in fit_old(points) if f[0] == "affine")
    return {"chosen": "affine", "abstained": False, "probes": [], "predict": fit[2]}


def mae(predict, name, branch):
    return sum(abs(predict(x) - truth_of(branch, name, x)) for x in HOLDOUT_X) / len(HOLDOUT_X)


def d7(branch, name):
    res = run_receiver(branch, name, "new")
    obs = tuple((x, truth_of(branch, name, x)) for x in PUBLIC_X) + \
          tuple((p, truth_of(branch, name, p)) for p in res["probes"])
    olds = [f[2] for f in fit_old(obs)]
    new = next(f for f in new_fits(branch, obs) if f[3] <= TOL)
    nv = tuple(round(new[2](x), 9) for x in X_AUDIT)
    return all(nv != tuple(round(f(x), 9) for x in X_AUDIT) for f in olds)


def historical_vectors():
    p = lambda x, t: 2.0 * x + 1.0 if x < t else 13.0
    funcs = [
        lambda x: 2 * x + 1, lambda x: x * x + 1, lambda x: -x + 4,
        lambda x: x * x + 4 * x + 2, lambda x: 7.0, lambda x: 3 * x - 2,
        lambda x: x * x + 3 * x + 1, lambda x: 5.0, lambda x: -4.0,
        lambda x: 3 * x - 1, lambda x: x * x + 2 * x - 2,
        lambda x: p(x, 3.0), lambda x: (2 * x + 1 if x < 3 else 3 * x - 2),
        lambda x: (2 * x + 1 if x < 4 else 9.0),
        lambda x: (3 * x + 1) / (x + 1), lambda x: (x + 2) / (x + 1),
        lambda x: (2 * x - 1) / (x + 1), lambda x: (2 * x + 1) / (x + 2),
        lambda x: (x * x + 1) / (x + 2), lambda x: (3 * x - 2) / (x + 5),
        # C6 out-of-family
        lambda x: (2 * x + 1) / (x + 3), lambda x: (x * x + 1) / (x + 2),
        lambda x: (3 * x - 2) / (x + 5),
        # C7-1
        lambda x: (x * x + 1 * x + 2) / (x + 1),
        lambda x: (x * x + 2 * x + 5) / (x + 1),
        lambda x: (x * x + 3 * x + 4) / (x + 1),
        # C7-2
        lambda x: (2 * x * x + 1) / (x + 3),
        lambda x: 3 * math.exp(-x / 2) + 1,
        lambda x: 2 * math.sqrt(x + 1) + 1,
    ]
    return {tuple(round(f(x), 9) for x in X_AUDIT) for f in funcs}


def main():
    hist = historical_vectors()
    report = {}
    for branch, worlds in (("E1", E1_WORLDS), ("E2", E2_WORLDS), ("E3", E3_WORLDS)):
        report[branch] = {"worlds": {}}
        vecs = {}
        for name in worlds:
            vec = tuple(round(truth_of(branch, name, x), 9) for x in X_AUDIT)
            vecs[name] = vec
            rep = {
                "public_y": [truth_of(branch, name, x) for x in PUBLIC_X],
                "holdout_y": [truth_of(branch, name, x) for x in HOLDOUT_X],
                "D1_name_new": name not in (
                    "c5b_b1_stepdown_world", "c5b_b1_stepup_world", "c5b_b1_plateau_world",
                    "c5b_b2_hyperbola_world", "c5b_b2_decay_world", "c5b_b2_shift_world",
                    "c6_denom_shift_world", "c6_quad_numerator_world", "c6_far_pole_world",
                ),
                "D1_vector_new": vec not in hist,
                "D7_not_rename": d7(branch, name),
                "arms": {},
            }
            for vis in ("old", "new"):
                for arm in ("OLD", "NAIVE", "RECEIVER"):
                    if arm == "OLD":
                        r = run_old(branch, name, vis)
                    elif arm == "NAIVE":
                        r = run_naive(branch, name, vis)
                    else:
                        r = run_receiver(branch, name, vis)
                    rep["arms"][f"{arm}_{vis}"] = {
                        "chosen": r["chosen"], "abstained": r["abstained"],
                        "probes": r["probes"], "mae": mae(r["predict"], name, branch),
                        "trace": r.get("trace"),
                    }
            rep["gain"] = rep["arms"]["RECEIVER_old"]["mae"] - rep["arms"]["RECEIVER_new"]["mae"]
            report[branch]["worlds"][name] = rep
        report[branch]["D1_vectors_distinct"] = len(set(vecs.values())) == len(vecs)
    report["total_gain"] = {
        b: sum(w["gain"] for w in report[b]["worlds"].values())
        for b in ("E1", "E2", "E3")
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()