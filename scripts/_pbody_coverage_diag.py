"""p_body coverage diagnostic (measurement, not a candidate).

Question docs/1012 left open: the info gap is +0.425, but *which* information
failure is it?  Three candidates that imply different algorithms:
  (a) map never covered      -> systematic coverage path is the lever
  (b) map covered but late   -> timing / commitment is the lever
  (c) map covered, food known, energy still lost -> routing or tank-cap waste

Arms: v0.14 normal vs v0.14 fullinfo (docs/1012 injection), p_body 80 registered
seeds.  Per-life traces: coverage trajectory, discovery, meals, tank waste,
action census, move distance.

Plus a pure-geometry probe (no episodes, no energy): how many move steps does a
lawnmower sweep need to observe all 400 cells at sensor_radius 4, versus the
agent's own greedy rule (12 nearest frontier cells, pick max new_cells)?

Run: .venv/Scripts/python.exe scripts/_pbody_coverage_diag.py
"""
import sys, json, math, time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
COND = "p_body"
CHECKPOINTS = (25, 50, 100, 150, 200, 250)


def inject_fullinfo(ag, cfg):
    for r in cfg.resources:
        ag.ents[r.entity_id] = {"x": r.x, "y": r.y, "n": 100,
                                "rem": float(r.energy), "seen": 0, "misses": 0}
    ag.discovered = len(cfg.resources)
    ag.new_cells_seen = GRID_N * GRID_N
    ag.obs_cells = {(i, j): 1 for i in range(GRID_N) for j in range(GRID_N)}
    ag.frontier = set()


def run(task):
    seed, arm = task
    cfg = perturbed_world(COND, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **V014)
    ag.reset()
    if arm == "fullinfo":
        inject_fullinfo(ag, cfg)
    obs = env.reset()
    cov = {}
    census = {"move": 0, "forage": 0, "rest": 0, "sense": 0}
    meals, gained, headroom_bites, dist = 0, 0.0, 0, 0.0
    first_meal = None
    prev = obs.position
    e_min = obs.energy
    disc_at = {}
    cov_at_move = {}
    n_move = 0
    MOVE_CHECKS = (25, 50, 72, 100)
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        e_before = obs.energy
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        census[a.kind.value] = census.get(a.kind.value, 0) + 1
        if a.kind is ActionType.MOVE:
            dist += math.hypot(obs.position[0] - prev[0], obs.position[1] - prev[1])
            n_move += 1
            if n_move in MOVE_CHECKS:
                cov_at_move[n_move] = len(ag.obs_cells) / (GRID_N * GRID_N)
        prev = obs.position
        g = r.info.get("energy_gained", 0.0) or 0.0
        if g > 0:
            meals += 1
            gained += g
            if first_meal is None:
                first_meal = obs.step
            if e_before >= 75.0:
                headroom_bites += 1
        e_min = min(e_min, obs.energy)
        if obs.step in CHECKPOINTS:
            cov[obs.step] = len(ag.obs_cells) / (GRID_N * GRID_N)
        d = ag.discovered
        if d not in disc_at:
            disc_at[d] = obs.step
    cov["end"] = len(ag.obs_cells) / (GRID_N * GRID_N)
    supply = sum(x.energy for x in cfg.resources)
    return dict(seed=seed, arm=arm, surv=int(bool(obs.alive)), death_step=obs.step,
                census=census, coverage=cov, meals=meals, gained=gained,
                true_waste=supply - gained, headroom_bites=headroom_bites,
                move_dist=dist, first_meal=first_meal,
                energy_min=e_min, discovered=ag.discovered,
                cov_at_move={str(k): v for k, v in cov_at_move.items()},
                cells_per_move=(len(ag.obs_cells) / n_move) if n_move else 0.0,
                disc_at={str(k): v for k, v in disc_at.items()},
                n_resources=len(cfg.resources))


# ---- pure geometry: cost of covering the map, no energy, no episodes --------
def mark(observed, pos, r):
    added = 0
    for i in range(max(0, int(pos[0] - r)), min(GRID_N - 1, int(pos[0] + r)) + 1):
        for j in range(max(0, int(pos[1] - r)), min(GRID_N - 1, int(pos[1] + r)) + 1):
            if math.hypot(i + 0.5 - pos[0], j + 0.5 - pos[1]) <= r and (i, j) not in observed:
                observed.add((i, j)); added += 1
    return added


def new_cells_at(pos, observed, r):
    return sum(1 for i in range(max(0, int(pos[0] - r)), min(GRID_N - 1, int(pos[0] + r)) + 1)
               for j in range(max(0, int(pos[1] - r)), min(GRID_N - 1, int(pos[1] + r)) + 1)
               if (i, j) not in observed
               and math.hypot(i + 0.5 - pos[0], j + 0.5 - pos[1]) <= r)


def frontier_of(observed):
    f = set()
    for (i, j) in observed:
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (i + di, j + dj)
            if 0 <= nb[0] < GRID_N and 0 <= nb[1] < GRID_N and nb not in observed:
                f.add(nb)
    return f


def geom_greedy(stride, r, top_k=12, max_steps=600, rule="cells"):
    """Mirror the agent's rule: `top_k` nearest frontier cells, pick max
    new_cells (rule="cells") or max new_cells/(steps+1) (rule="rate")."""
    pos = (2.0, 2.0)
    observed = set(); mark(observed, pos, r)
    traj = [len(observed)]
    for _ in range(max_steps):
        if len(observed) >= GRID_N * GRID_N:
            break
        f = sorted(frontier_of(observed),
                   key=lambda c: math.hypot(c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1]))[:top_k]
        if not f:
            break
        if rule == "rate":
            def score(c):
                d = math.hypot(c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1])
                return new_cells_at((c[0] + 0.5, c[1] + 0.5), observed, r) / (math.ceil(d / stride) + 1.0)
        else:
            def score(c):
                return new_cells_at((c[0] + 0.5, c[1] + 0.5), observed, r)
        best = max(f, key=score)
        tgt = (best[0] + 0.5, best[1] + 0.5)
        d = math.hypot(tgt[0] - pos[0], tgt[1] - pos[1])
        if d <= stride:
            pos = tgt
        else:
            pos = (pos[0] + (tgt[0] - pos[0]) * stride / d,
                   pos[1] + (tgt[1] - pos[1]) * stride / d)
        mark(observed, pos, r)
        traj.append(len(observed))
    return traj


def geom_lawnmower(stride, r, spacing=None, max_steps=600):
    """Standard boustrophedon sweep: parallel lanes spaced <= 2r, alternating
    direction.  Coverage-path planning prior art, not a new invention."""
    if spacing is None:
        spacing = 2 * r - 1.0
    pos = [2.0, 2.0]
    observed = set(); mark(observed, tuple(pos), r)
    traj = [len(observed)]
    lanes = []
    y = r - 2.0
    while y < GRID_N + r:
        lanes.append(y); y += spacing
    step = 0
    for k, ly in enumerate(lanes):
        xs = [0.5, GRID_N - 0.5] if k % 2 == 0 else [GRID_N - 0.5, 0.5]
        for tx in xs:
            tgt = (tx, ly)
            while step < max_steps:
                d = math.hypot(tgt[0] - pos[0], tgt[1] - pos[1])
                if d <= stride:
                    pos = [tgt[0], tgt[1]]
                else:
                    pos = [pos[0] + (tgt[0] - pos[0]) * stride / d,
                           pos[1] + (tgt[1] - pos[1]) * stride / d]
                mark(observed, tuple(pos), r)
                traj.append(len(observed)); step += 1
                if d <= stride:
                    break
        if len(observed) >= GRID_N * GRID_N:
            break
    return traj


def steps_to(traj, frac):
    need = frac * GRID_N * GRID_N
    for i, c in enumerate(traj):
        if c >= need:
            return i
    return None


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()
    off = args.offset
    cfg0 = perturbed_world(COND, SEED_BANDS[COND][0])
    stride = cfg0.max_move_distance
    r = cfg0.sensor_radius
    tasks = [(s + off, a) for a in ("normal", "fullinfo") for s in SEED_BANDS[COND]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda x: (x["arm"], x["seed"]))

    def agg(arm):
        rs = [x for x in rows if x["arm"] == arm]
        n = len(rs)
        out = {"n": n, "surv": sum(x["surv"] for x in rs),
               "mean_death_step": sum(x["death_step"] for x in rs) / n}
        for k in ("move", "forage", "rest", "sense"):
            out["mean_" + k] = sum(x["census"].get(k, 0) for x in rs) / n
        for k in ("meals", "gained", "true_waste", "headroom_bites", "move_dist",
                  "discovered", "cells_per_move"):
            out["mean_" + k] = sum(x[k] for x in rs) / n
        out["coverage_at_move"] = {
            str(m): (sum(x["cov_at_move"][str(m)] for x in rs if str(m) in x["cov_at_move"])
                     / max(1, sum(1 for x in rs if str(m) in x["cov_at_move"])))
            for m in (25, 50, 72, 100)}
        out["coverage_at_move_n"] = {
            str(m): sum(1 for x in rs if str(m) in x["cov_at_move"]) for m in (25, 50, 72, 100)}
        out["mean_energy_min"] = sum(x["energy_min"] for x in rs) / n
        fm = [x["first_meal"] for x in rs if x["first_meal"] is not None]
        out["mean_first_meal"] = sum(fm) / len(fm) if fm else None
        out["coverage"] = {str(c): sum(x["coverage"].get(c, x["coverage"]["end"]) for x in rs) / n
                           for c in CHECKPOINTS}
        out["coverage"]["end"] = sum(x["coverage"]["end"] for x in rs) / n
        # step at which the map first reached 90% / 100% (None = never)
        for frac, key in ((0.9, "step_cov90"), (1.0, "step_cov100")):
            vals = []
            for x in rs:
                hit = None
                for c in CHECKPOINTS:
                    if x["coverage"].get(c, 0) >= frac:
                        hit = c; break
                vals.append(hit)
            out[key + "_median"] = sorted(v for v in vals if v is not None)[len(vals) // 2] \
                if any(v is not None for v in vals) else None
            out[key + "_never"] = sum(1 for v in vals if v is None)
        out["disc20_step_median"] = None
        v = [x["disc_at"].get("20") for x in rs if x["disc_at"].get("20") is not None]
        if v:
            out["disc20_step_median"] = sorted(v)[len(v) // 2]
        out["disc20_never"] = n - len(v)
        return out

    summary = {a: agg(a) for a in ("normal", "fullinfo")}

    def rec(traj):
        return {"steps_to_90": steps_to(traj, 0.9), "steps_to_100": steps_to(traj, 1.0),
                "final_cells": traj[-1], "len": len(traj),
                "cells_per_step": round(traj[-1] / max(1, len(traj) - 1), 3)}

    geom = {"stride": stride, "cells": GRID_N * GRID_N, "by_radius": {}}
    for rad in (r, 2.5):
        g = {"lawnmower": rec(geom_lawnmower(stride, rad))}
        for k in (12, 48, 400):
            g[f"greedy_cells_top{k}"] = rec(geom_greedy(stride, rad, top_k=k))
        for k in (12, 400):
            g[f"greedy_rate_top{k}"] = rec(geom_greedy(stride, rad, top_k=k, rule="rate"))
        geom["by_radius"][str(rad)] = g
    print(f"p_body coverage diag offset={off} ({time.time()-t0:.1f}s)")
    print(json.dumps({"summary": summary, "geometry": geom}, indent=2))
    tag = f"_off{off}" if off else ""
    # r1 kept untouched (results/ is append-only); r2 corrects the waste metric
    # and adds the coverage-per-move + geometry enumeration.
    dst = ROOT / f"results/pbody_coverage_diag{tag}_r2.json"
    dst.write_text(json.dumps({"cond": COND, "offset": off, "summary": summary,
                               "geometry": geom, "per_life": rows}, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()