"""_audit_136_sensor_use.py — read-only audit of `self.sensor_r` and its coupling.

Question (docs/136 side-audit): the agent keeps ONE field `self.sensor_r` that is
(A) the planner's BELIEF about the sensing radius and (B) the radius
`_mark_cells` uses to write the agent's own map memory. If those are the same
field, a wrong belief does not only mis-price sweeps, it also mis-writes the
map (body bookkeeping), which is a different confound from estimation jitter.

This script does NOT run episodes. It produces:
  §1  an AST scan: every `self.sensor_r` occurrence in
      scripts/curiosity_exploration.py, with line, enclosing function,
      read/write and the source line.
  §2  the exact cell-count law of `_mark_cells` (replica of its inclusion
      test) and the per-step marking deficit for a radius error.
  §3  a deterministic coverage experiment on a generic (off-lattice) serpentine
      path at the default stride: per-step map deficit / phantom cells, the
      false frontier it creates, and the resulting bias in the planner's own
      `new_cells` estimate at line 969.
  §4  the knock-on effect on rho_hat, whose denominator is new_cells_seen.

Run:  .\\.venv\\Scripts\\python.exe scripts/_audit_136_sensor_use.py
"""
from __future__ import annotations

import ast
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "curiosity_exploration.py"
GRID_N = 20
STRIDE = 1.0          # configs.make_world default max_move_distance
TOP_K = 12            # CuriosityAgent.top_k_frontier (THETA in the runners)


# -- §1 static scan ---------------------------------------------------------
def _enclosing(tree):
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for child in ast.walk(node):
                if isinstance(child, ast.Attribute) and child.attr == "sensor_r":
                    out[id(child)] = node.name
    return out


def static_scan(path: Path):
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    tree = ast.parse(src)
    owners = _enclosing(tree)
    rows = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and node.attr == "sensor_r"):
            continue
        store = isinstance(node.ctx, (ast.Store, ast.Del))
        rows.append({
            "line": node.lineno,
            "fn": owners.get(id(node), "<module>"),
            "rw": "WRITE" if store else "read",
            "src": lines[node.lineno - 1].strip(),
        })
    rows.sort(key=lambda r: r["line"])
    return rows


# -- §2 the marking law -----------------------------------------------------
def marked_cells(px: float, py: float, r: float):
    """Exact replica of CuriosityAgent._mark_cells' inclusion test (lines 328-345)."""
    out = []
    for i in range(max(0, int(px - r)), min(GRID_N - 1, int(px + r)) + 1):
        for j in range(max(0, int(py - r)), min(GRID_N - 1, int(py + r)) + 1):
            if math.hypot(i + 0.5 - px, j + 0.5 - py) > r:
                continue
            out.append((i, j))
    return out


def mean_marked(r: float, step: float = 0.25, interior_only: bool = True) -> float:
    lo, hi = (3.5, GRID_N - 3.5) if interior_only else (0.0, float(GRID_N))
    n, tot = 0, 0
    x = lo
    while x <= hi + 1e-9:
        y = lo
        while y <= hi + 1e-9:
            tot += len(marked_cells(x, y, r))
            n += 1
            y += step
        x += step
    return tot / n


# -- §3 coverage on one deterministic path ----------------------------------
def serpentine(n_steps: int, start=(0.37, 0.43)):
    """Row-by-row sweep with a deliberately off-lattice start.

    Off-lattice matters: on cell centres every distance is sqrt(a^2+b^2), so a
    radius change inside (2.5, 2.83) is invisible and the test under-reports.
    """
    pos = [start[0], start[1]]
    d = 1.0
    path = [tuple(pos)]
    for _ in range(n_steps):
        nx = pos[0] + d * STRIDE
        if nx < 0.2 or nx > GRID_N - 0.2:
            pos[1] = min(GRID_N - 0.2, pos[1] + STRIDE)
            d = -d
        else:
            pos[0] = nx
        path.append(tuple(pos))
    return path


def _frontier_of(marked):
    fr = set()
    for (i, j) in marked:
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (i + di, j + dj)
            if 0 <= nb[0] < GRID_N and 0 <= nb[1] < GRID_N and nb not in marked:
                fr.add(nb)
    return fr


KEYS = ("mark", "seen", "missing", "phantom", "frontier", "false_frontier",
        "promiseA", "promiseB", "infoA", "infoB")


def coverage(r_true: float, r_belief, n_steps: int = 300):
    """Walk one path; average the map and valuation state per window.

    A = the code as written: map from r_belief, `new_cells` counted with r_belief.
    B = the minimal fix: map from r_true (body), `new_cells` still counted with
        the belief radius.
    info = cells a visit would really reveal (`within r_true` and not yet seen).
    ``r_belief`` may be a float or a callable(step_index) -> float.
    """
    path = serpentine(n_steps)
    seen, marked = set(), set()
    windows = {"all": {k: 0.0 for k in KEYS},
               "early": {k: 0.0 for k in KEYS},
               "late": {k: 0.0 for k in KEYS}}
    counts = {"all": 0, "early": 0, "late": 0}
    snapshots = {}
    for idx, (px, py) in enumerate(path):
        rb = r_belief(idx) if callable(r_belief) else r_belief
        seen |= set(marked_cells(px, py, r_true))
        marked |= set(marked_cells(px, py, rb))
        fr_a = _frontier_of(marked)
        fr_b = _frontier_of(seen)
        near_a = sorted(fr_a, key=lambda c: math.hypot(c[0] + .5 - px, c[1] + .5 - py))[:TOP_K]
        near_b = sorted(fr_b, key=lambda c: math.hypot(c[0] + .5 - px, c[1] + .5 - py))[:TOP_K]
        pa = pb = ia = ib = 0.0
        for (i, j) in near_a:
            cx, cy = i + 0.5, j + 0.5
            pa += sum(1 for c in marked_cells(cx, cy, rb) if c not in marked)
            ia += sum(1 for c in marked_cells(cx, cy, r_true) if c not in seen)
        for (i, j) in near_b:
            cx, cy = i + 0.5, j + 0.5
            pb += sum(1 for c in marked_cells(cx, cy, rb) if c not in seen)
            ib += sum(1 for c in marked_cells(cx, cy, r_true) if c not in seen)
        na, nb = max(1, len(near_a)), max(1, len(near_b))
        row = {"mark": len(marked), "seen": len(seen),
               "missing": len(seen - marked), "phantom": len(marked - seen),
               "frontier": len(fr_a), "false_frontier": len(fr_a & seen),
               "promiseA": pa / na, "promiseB": pb / nb,
               "infoA": ia / na, "infoB": ib / nb}
        tags = ["all", "early" if idx < 40 else "late"]
        for tag in tags:
            for k, v in row.items():
                windows[tag][k] += v
            counts[tag] += 1
        if idx in (6, 10, 40, 100, 299):
            snapshots[idx] = dict(row)
    out = {}
    for tag, acc in windows.items():
        n = max(1, counts[tag])
        o = {k: v / n for k, v in acc.items()}
        o["steps"] = n
        o["missing_frac_of_seen"] = o["missing"] / max(1e-9, o["seen"])
        o["phantom_frac_of_marked"] = o["phantom"] / max(1e-9, o["mark"])
        o["false_frontier_frac"] = o["false_frontier"] / max(1e-9, o["frontier"])
        o["ratioA"] = o["promiseA"] / o["infoA"] if o["infoA"] > 1e-9 else float("nan")
        o["ratioB"] = o["promiseB"] / o["infoB"] if o["infoB"] > 1e-9 else float("nan")
        out[tag] = o
    return out, snapshots


def probe_ab(kind: str, seed: int, horizon: int = 300) -> None:
    """Same world, same belief trajectory, two RECORDING radii.

    body_sensor=<prior> reproduces the pre-4:48 coupled behaviour for that arm;
    body_sensor=None records faithfully with the body truth. Only the map
    channel differs, so the delta is the contamination itself.
    """
    import sys
    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(HERE.parent / "src"))
    from scripts.curiosity_exploration import CuriosityAgent
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world

    cfg = transfer_world(kind, seed)
    truth = float(cfg.sensor_radius)
    print("  %s seed %d truth %.2f | belief prior 4.00" % (kind, seed, truth))
    keep = {5, 10, 25, 50, 100, 200}
    for body in (4.0, None):
        env = ViabilityEnv(cfg)
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                               cal_sense=True, sense_mode="fit", body_sensor=body)
        agent.reset()
        obs = env.reset()
        seen = set()
        rows = []
        for step in range(horizon):
            if not obs.alive:
                break
            action = agent.act(obs)
            px, py = obs.position
            seen |= set(marked_cells(px, py, truth))
            m = set(agent.obs_cells)
            fr = sorted(agent.frontier, key=lambda c: math.hypot(
                c[0] + .5 - px, c[1] + .5 - py))[:TOP_K]
            prom = sum(sum(1 for c in marked_cells(i + .5, j + .5, agent.sensor_r)
                           if c not in m) for (i, j) in fr)
            info = sum(sum(1 for c in marked_cells(i + .5, j + .5, truth)
                           if c not in seen) for (i, j) in fr)
            rows.append((step, agent.sensor_r, len(m), len(seen),
                         len(m - seen), len(seen - m), len(fr),
                         prom / max(1e-9, info)))
            res = env.step(action)
            agent.learn_step(action, res.info, res.observation)
            obs = res.observation
        tag = "coupled(body=%s)" % ("4.0" if body == 4.0 else "truth")
        print("   %s  (steps %d, final sensor %.2f)" % (tag, len(rows), agent.sensor_r))
        print("     step  sensor     map  seen  phantom missing   fr  promise/info")
        for r in rows:
            if r[0] in keep:
                print("     %4d  %6.3f  %6d %5d  %7d %7d %4d  %5.2f"
                      % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]))
        print("     mean over life: phantom %.1f (%.1f%% of map) | missing %.1f "
              "(%.1f%% of seen) | promise/info %.2f"
              % (sum(r[4] for r in rows) / len(rows),
                 100 * sum(r[4] / max(1, r[2]) for r in rows) / len(rows),
                 sum(r[5] for r in rows) / len(rows),
                 100 * sum(r[5] / max(1, r[3]) for r in rows) / len(rows),
                 sum(r[7] for r in rows) / len(rows)))


def rho_with(discovered: int, new_cells_seen: float, prior_counts: float = 3.0) -> float:
    """CuriosityAgent.rho_hat, line 401."""
    return (discovered + prior_counts) / (new_cells_seen + 50.0)


# -- §5 single-episode probe (opt-in: --probe) ------------------------------
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}


def probe(kind: str, seed: int, horizon: int = 300) -> None:
    """ONE read-only episode, to see the prior transient and the map error."""
    import sys
    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(HERE.parent / "src"))
    from scripts.curiosity_exploration import CuriosityAgent
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world

    cfg = transfer_world(kind, seed)
    truth = float(cfg.sensor_radius)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           cal_sense=True, sense_mode="fit")
    agent.reset()
    obs = env.reset()
    print("  %s seed %d  truth %.2f  prior 4.00" % (kind, seed, truth))
    print("   step  sensor   samples  lo     hi     map  seen_union phantom missing front false")
    first = None
    seen_union = set()
    for step in range(horizon):
        if not obs.alive:
            break
        action = agent.act(obs)
        pos = obs.position
        seen_union |= set(marked_cells(pos[0], pos[1], truth))
        map_cells = set(agent.obs_cells)
        phantom = len(map_cells - seen_union)
        missing = len(seen_union - map_cells)
        fr = agent.frontier
        false_fr = len(fr & seen_union)
        if abs(agent.sensor_r - 4.0) > 1e-9 and first is None:
            first = step
        if step < 10 or step % 25 == 0:
            print("  %5d  %6.3f  %7d  %5.2f  %5s  %4d  %9d  %7d %7d  %5d  %5d"
                  % (step, agent.sensor_r, len(agent.sense_samples), agent.sense_lo,
                     "inf" if agent.sense_hi == float("inf") else "%.2f" % agent.sense_hi,
                     len(map_cells), len(seen_union), phantom, missing,
                     len(fr), false_fr))
        res = env.step(action)
        agent.learn_step(action, res.info, res.observation)
        obs = res.observation
    print("   first estimate != 4.00 at step", first,
          "| final sensor %.3f" % agent.sensor_r)


# -- report -----------------------------------------------------------------
def main() -> None:
    import sys
    if "--probe" in sys.argv:
        for kind, seed in (("sense_short", 920000), ("sense_short", 920001),
                           ("same_density", 920000)):
            probe(kind, seed)
            print()
        return
    if "--probe-ab" in sys.argv:
        for kind, seed in (("sense_short", 920000), ("sense_short", 920001),
                           ("same_density", 920000), ("sense_long", 920000)):
            probe_ab(kind, seed)
            print()
        return
    print("== [1] every `self.sensor_r` in scripts/curiosity_exploration.py ==")
    rows = static_scan(TARGET)
    for r in rows:
        print("  L%-4d %-5s %-14s | %s" % (r["line"], r["rw"], r["fn"], r["src"]))
    print("  total:", len(rows))

    print("\n== [2] cells marked per step (mean over interior positions) ==")
    print("   r      mean_cells   pi*r^2    d/d(2.50)")
    base = mean_marked(2.50)
    for r in (2.0, 2.2, 2.43, 2.5, 2.8, 3.0, 3.23, 3.4, 3.85, 4.0, 5.07, 5.28, 6.0):
        m = mean_marked(r)
        print("  %.2f   %9.2f   %7.2f   %+9.2f (%+.0f%%)"
              % (r, m, math.pi * r * r, m - base, 100 * (m / base - 1)))

    print("\n== [3] off-lattice serpentine, stride %.1f, %d steps, per-step means =="
          % (STRIDE, 300))
    cases = [
        ("sense_short selfcal_fit 2.43 vs 2.50", 2.50, 2.43),
        ("sense_short -0.30  (2.20 vs 2.50)", 2.50, 2.20),
        ("sense_short +0.30  (2.80 vs 2.50)", 2.50, 2.80),
        ("sense_short dflt prior 4.00 vs 2.50", 2.50, 4.00),
        ("same_density fit 3.23 vs 4.00", 4.00, 3.23),
        ("same_density dflt 4.00 vs 4.00", 4.00, 4.00),
        ("sense_long   fit 5.07 vs 6.00", 6.00, 5.07),
        ("oracle (belief == truth)", 2.50, 2.50),
    ]
    for tag, rt, rb in cases:
        c, _ = coverage(rt, rb)
        print("  %-38s r_true %.2f r_belief %.2f" % (tag, rt, rb))
        for win in ("early", "late", "all"):
            w = c[win]
            print("    %-5s map %6.1f/%-6.1f missing %5.1f (%4.1f%%) phantom %5.1f (%4.1f%%) |"
                  " fr %5.1f false %4.1f%% | promise %.1f vs info %.1f = %4.2f "
                  "(fix: %.1f/%0.1f = %4.2f)"
                  % (win, w["mark"], w["seen"], w["missing"],
                     100 * w["missing_frac_of_seen"], w["phantom"],
                     100 * w["phantom_frac_of_marked"], w["frontier"],
                     100 * w["false_frontier_frac"], w["promiseA"], w["infoA"],
                     w["ratioA"], w["promiseB"], w["infoB"], w["ratioB"]))

    print("\n== [3b] prior transient: belief 4.00 for the first K steps, then 2.43 "
          "(r_true 2.50) ==")
    for k in (6, 10, 20):
        c, snaps = coverage(2.50, lambda i, k=k: 4.0 if i < k else 2.43)
        w = c["all"]
        print("  K=%-3d all: map %6.1f/%-6.1f phantom %5.1f (%4.1f%%) missing %4.1f | "
              "fr %5.1f false %4.1f%% | promise/info %4.2f"
              % (k, w["mark"], w["seen"], w["phantom"],
                 100 * w["phantom_frac_of_marked"], w["missing"], w["frontier"],
                 100 * w["false_frontier_frac"], w["ratioA"]))
        for step in (6, 10, 40, 100, 299):
            s = snaps[step]
            print("      step %3d: phantom %4d cells (%4.1f%% of map) | frontier %3d "
                  "(false %3d) | promise/info %4.2f"
                  % (step, s["phantom"], 100 * s["phantom"] / max(1, s["mark"]),
                     s["frontier"], s["false_frontier"],
                     s["promiseA"] / max(1e-9, s["infoA"])))

    print("\n== [4] rho_hat denominator (new_cells_seen) sensitivity ==")
    a = coverage(2.50, 2.50)[0]["all"]["mark"]
    b = coverage(2.50, 2.20)[0]["all"]["mark"]
    d = coverage(2.50, 2.80)[0]["all"]["mark"]
    for disc in (4, 8, 12):
        print("  discoveries=%2d  S(truth)=%.0f S(-0.30)=%.0f S(+0.30)=%.0f | "
              "rho truth %.4f  under %.4f (%.2fx)  over %.4f (%.2fx)"
              % (disc, a, b, d, rho_with(disc, a), rho_with(disc, b),
                 rho_with(disc, b) / rho_with(disc, a), rho_with(disc, d),
                 rho_with(disc, d) / rho_with(disc, a)))


if __name__ == "__main__":
    main()
