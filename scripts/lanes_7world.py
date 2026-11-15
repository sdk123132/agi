"""docs/1014: boustrophedon coverage backbone vs v0.14, 7 worlds x 80 seeds.

Arms (paired, same seeds):
  v014          : plan=True, marginal_pricing=True, frontier_pick="cells"
  lanes         : v014 + frontier_pick="lanes"          (committed plan order)
  lanes_nearest : v014 + frontier_pick="lanes_nearest"  (ablation: nearest wp)
  v011          : CuriosityAgent defaults, registered band only (anchor drift)

Primary criterion is SURVIVAL (docs/1014 C1/C2), not coverage. Coverage is
recorded only as the C4 mechanism check. C6 mutation check: a deliberately
broken lane spacing (2r+2) must FAIL to reach full coverage, otherwise the
mechanism check is tautological.

Run:
  .venv/Scripts/python.exe scripts/lanes_7world.py                 # registered
  .venv/Scripts/python.exe scripts/lanes_7world.py --offset 3400000 # independent
"""
from __future__ import annotations
import argparse, json, math, sys, time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
ARMS = {
    "v014": V014,
    "lanes": dict(V014, frontier_pick="lanes"),
    "lanes_nearest": dict(V014, frontier_pick="lanes_nearest"),
}
MOVE_CHECKS = (72, 100)


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    kw = {} if arm == "v011" else ARMS[arm]
    ag = CuriosityAgent(cfg, **kw)
    ag.reset()
    obs = env.reset()
    n_move, gained = 0, 0.0
    cov_at_move = {}
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        if a.kind is ActionType.MOVE:
            n_move += 1
            if n_move in MOVE_CHECKS:
                cov_at_move[n_move] = len(ag.obs_cells) / (GRID_N * GRID_N)
        gained += r.info.get("energy_gained", 0.0) or 0.0
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step, moves=n_move,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                cov_at_move={str(k): v for k, v in cov_at_move.items()},
                cells_per_move=(len(ag.obs_cells) / n_move) if n_move else 0.0,
                gained=gained, discovered=ag.discovered)


# ---- C6: geometry probe with a mutation that MUST fail ---------------------
def geom_lawnmower(r, stride, spacing):
    pos = [2.0, 2.0]
    observed = set()

    def mark():
        for i in range(max(0, int(pos[0] - r)), min(GRID_N - 1, int(pos[0] + r)) + 1):
            for j in range(max(0, int(pos[1] - r)), min(GRID_N - 1, int(pos[1] + r)) + 1):
                if math.hypot(i + 0.5 - pos[0], j + 0.5 - pos[1]) <= r:
                    observed.add((i, j))
    mark()
    lanes, y = [], max(0.5, r - 2.0)
    while True:
        lanes.append(min(y, GRID_N - 0.5))
        if y + r >= GRID_N - 0.5:
            break
        y += spacing
    steps = 0
    for k, ly in enumerate(lanes):
        xs = [0.5, GRID_N - 0.5] if k % 2 == 0 else [GRID_N - 0.5, 0.5]
        for tx in xs:
            tgt = (tx, ly)
            while steps < 2000:
                d = math.hypot(tgt[0] - pos[0], tgt[1] - pos[1])
                if d <= stride:
                    pos = [tgt[0], tgt[1]]
                else:
                    pos = [pos[0] + (tgt[0] - pos[0]) * stride / d,
                           pos[1] + (tgt[1] - pos[1]) * stride / d]
                mark(); steps += 1
                if d <= stride:
                    break
        if len(observed) >= GRID_N * GRID_N:
            break
    return steps, len(observed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--arms", default="v014,lanes,lanes_nearest")
    args = ap.parse_args()
    off = args.offset
    arms = args.arms.split(",")
    if off == 0 and "v011" not in arms:
        arms = arms + ["v011"]      # anchor drift check, registered band only
    tasks = [(c, s + off, a) for a in arms for c in CONDS for s in SEED_BANDS[c]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda x: (x["cond"], x["seed"], x["arm"]))   # hard rule 5

    agg = {c: {a: {} for a in arms} for c in CONDS}
    for c in CONDS:
        for a in arms:
            rs = [x for x in rows if x["cond"] == c and x["arm"] == a]
            n = len(rs)
            d = {"surv": sum(x["surv"] for x in rs), "n": n,
                 "rate": sum(x["surv"] for x in rs) / n,
                 "mean_moves": sum(x["moves"] for x in rs) / n,
                 "mean_death_step": sum(x["death_step"] for x in rs) / n,
                 "mean_coverage_end": sum(x["coverage_end"] for x in rs) / n,
                 "mean_cells_per_move": sum(x["cells_per_move"] for x in rs) / n,
                 "mean_gained": sum(x["gained"] for x in rs) / n,
                 "mean_discovered": sum(x["discovered"] for x in rs) / n}
            for m in MOVE_CHECKS:
                v = [x["cov_at_move"][str(m)] for x in rs if str(m) in x["cov_at_move"]]
                d[f"cov_at_{m}_moves"] = sum(v) / len(v) if v else None
                d[f"cov_at_{m}_n"] = len(v)
            agg[c][a] = d

    sums = {a: sum(agg[c][a]["rate"] for c in CONDS) for a in arms}
    print(f"lanes 7world offset={off} arms={arms} ({time.time()-t0:.1f}s)")
    hdr = f"{'cond':20s}" + "".join(f"{a:>16s}" for a in arms)
    print(hdr); print("-" * len(hdr))
    for c in CONDS:
        print(f"{c:20s}" + "".join(f"{agg[c][a]['rate']:>16.3f}" for a in arms))
    print("-" * len(hdr))
    print(f"{'SUM':20s}" + "".join(f"{sums[a]:>16.4f}" for a in arms))
    if "v014" in arms:
        for a in arms:
            if a != "v014":
                print(f"delta {a} - v014 = {sums[a]-sums['v014']:+.4f}")

    cfg0 = perturbed_world("p_body", SEED_BANDS["p_body"][0])
    r, stride = cfg0.sensor_radius, cfg0.max_move_distance
    ok_steps, ok_cells = geom_lawnmower(r, stride, 2 * r - 1)
    bad_steps, bad_cells = geom_lawnmower(r, stride, 2 * r + 2)
    geom = {"r": r, "stride": stride,
            "spacing_2r_minus_1": {"steps": ok_steps, "cells": ok_cells,
                                   "full": ok_cells >= GRID_N * GRID_N},
            "spacing_2r_plus_2_MUTATION": {"steps": bad_steps, "cells": bad_cells,
                                           "full": bad_cells >= GRID_N * GRID_N}}
    geom["C6_mutation_fails_as_required"] = (
        geom["spacing_2r_minus_1"]["full"] and not geom["spacing_2r_plus_2_MUTATION"]["full"])
    print("C6 geometry mutation check:", json.dumps(geom))

    out = {"offset": off, "arms": arms, "kwargs": {a: ARMS.get(a, {}) for a in arms},
           "conds": agg, "sums": sums, "geometry_C6": geom, "per_life": rows}
    dst = ROOT / f"results/lanes_7world_off{off}.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()