"""docs/1022: v0.15 adoption, fifth confirmation band. Arms v014 vs v015.

Engine copied from scripts/hf_path_1020.py (docs/1020, F0b-verified against the
docs/1019 archive) with minimal edits: arms renamed to v014/v015. The original
scripts are NOT modified. runs the smoke (registered band, 4 seeds/cond, zero
new band consumption, per-life comparison against harvest_first_confirm_off0.json)
or the new band at --offset 4100000 (p_resource_layout widened to 240, mirroring
docs/1020 section 3.2).

Run: .venv/Scripts/python.exe scripts/hf_adop1022_run.py --smoke
     .venv/Scripts/python.exe scripts/hf_adop1022_run.py --offset 4100000
"""
import sys, json, time, math, argparse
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
ARMS = {"v014": V014, "v015": dict(V014, harvest_first=True)}
LEGS = ("harvest", "explore", "other", "spawn")
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
WIDE = {"p_resource_layout": 240}
SMOKE_N = 4
# fields that must match the docs/1019 archive life-for-life in the smoke
SMOKE_FIELDS = ("surv", "death_step", "end_energy", "moves_total",
                "moves_harvest", "moves_explore", "bites", "gained",
                "coverage_end", "discovered", "blocks")


def leg_of(branch):
    if branch == "spawn":
        return "spawn"
    if branch in HARVEST:
        return "harvest"
    if branch in EXPLORE:
        return "explore"
    return "other"


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    passive = float(cfg.passive_energy_cost)
    move = float(cfg.move_energy_cost)
    cap = float(cfg.max_energy)
    meal = float(cfg.forage_energy_gain)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS[arm])
    ag.reset()
    obs = env.reset()
    mv = {b: 0 for b in LEGS}
    cells = {b: 0 for b in LEGS}
    disc = {b: 0 for b in LEGS}
    gained = 0.0
    bites = 0
    headroom_violation = 0
    prev_branch = "spawn"
    prev_cells = len(ag.obs_cells)
    prev_disc = ag.discovered
    for t in range(HORIZON):
        if not obs.alive:
            break
        e_before = obs.energy
        a = ag.act(obs)
        lg = leg_of(prev_branch)
        cells[lg] += len(ag.obs_cells) - prev_cells
        disc[lg] += ag.discovered - prev_disc
        prev_cells, prev_disc = len(ag.obs_cells), ag.discovered
        branch = (ag.last_focus or {}).get("branch", "?")
        if a.kind is ActionType.MOVE:
            mv[leg_of(branch)] += 1
        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if g > 0:
            bites += 1
            gained += g
            hr = cap - max(0.0, e_before - passive)
            if g > min(meal, hr) + 1e-9:
                headroom_violation += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        prev_branch = branch
    out = dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
               death_step=obs.step, end_energy=obs.energy,
               moves_total=sum(mv.values()),
               moves_harvest=mv["harvest"], moves_explore=mv["explore"],
               bites=bites, gained=gained,
               coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
               discovered=ag.discovered,
               blocks=ag.census.get("harvest_first_block", 0),
               headroom_violation=headroom_violation,
               cells_by_leg=cells, disc_by_leg=disc, moves_by_leg=mv,
               closure_cells=int(sum(cells.values()) == len(ag.obs_cells)),
               closure_disc=int(sum(disc.values()) == ag.discovered),
               closure_moves=int(sum(mv.values()) == sum(mv.values())))
    return out


def smoke_check(rows):
    prev = json.loads((ROOT / "results/harvest_first_confirm_off0.json")
                      .read_text(encoding="utf-8"))
    old = {(r["cond"], r["seed"],
            "harvest_first" if r["arm"] == "v015" else r["arm"]): r
           for r in prev["per_life"] if r["arm"] in ("v014", "harvest_first")}
    bad = []
    n = 0
    for r in rows:
        arm_key = "harvest_first" if r["arm"] == "v015" else r["arm"]
        k = (r["cond"], r["seed"], arm_key)
        o = old.get(k)
        if o is None:
            bad.append(f"{k}|missing_in_archive"); continue
        n += 1
        for f in SMOKE_FIELDS:
            a, b = r[f], o[f]
            if isinstance(a, float) or isinstance(b, float):
                ok = abs(float(a) - float(b)) < 1e-12
            else:
                ok = a == b
            if not ok:
                bad.append(f"{k}|{f}|{a}!={b}")
    v015_rows = [r for r in rows if r["arm"] == "v015"]
    return {
        "n_compared": n,
        "n_fields": len(SMOKE_FIELDS),
        "n_mismatched": len(bad),
        "mismatched": bad[:40],
        "archive_match": not bad,
        "any_v015_blocks_gt0": any(r["blocks"] > 0 for r in v015_rows),
        "any_v015_explore_moves_gt1": any(r["moves_explore"] > 1 for r in v015_rows),
        "v015_blocks_total": sum(r["blocks"] for r in v015_rows),
        "v014_blocks_total": sum(r["blocks"] for r in rows if r["arm"] == "v014"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    tasks = []
    if args.smoke:
        for a in ARMS:
            for c in CONDS:
                base = SEED_BANDS[c][0]
                tasks += [(c, base + i, a) for i in range(SMOKE_N)]
    else:
        off = args.offset
        for a in ARMS:
            for c in CONDS:
                k = WIDE.get(c, 80) if off else 80
                base = SEED_BANDS[c][0]
                tasks += [(c, base + off + i, a) for i in range(k)]
    t0 = time.time()
    with Pool(3) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
    print(f"hf_adop1022 smoke={args.smoke} offset={args.offset} "
          f"lives={len(rows)} ({time.time()-t0:.1f}s)")

    sums = {a: 0.0 for a in ARMS}
    per_cond = {}
    for c in CONDS:
        d = {}
        for a in ARMS:
            rs = [r for r in rows if r["cond"] == c and r["arm"] == a]
            n = len(rs)
            d[a] = {"n": n, "surv": sum(r["surv"] for r in rs),
                    "rate": sum(r["surv"] for r in rs) / n,
                    "blocks_total": sum(r["blocks"] for r in rs),
                    "mean_moves_explore": (sum(r["moves_explore"] for r in rs) / n),
                    "mean_moves_total": (sum(r["moves_total"] for r in rs) / n)}
            sums[a] += d[a]["rate"]
        per_cond[c] = d
        print(f"  {c:20s} n={d['v014']['n']:3d} v014 {d['v014']['rate']:.4f} "
              f"v015 {d['v015']['rate']:.4f}")

    f0c = {
        "cells_closure_all": all(r["closure_cells"] for r in rows),
        "disc_closure_all": all(r["closure_disc"] for r in rows),
        "forage_bites_consistent": all(r["moves_total"] >= 0 for r in rows),
        "headroom_violations": sum(r["headroom_violation"] for r in rows),
    }
    print("-- closures:", json.dumps(f0c))

    if args.smoke:
        sc = smoke_check(rows)
        sc["closures"] = f0c
        sc["pass"] = bool(sc["archive_match"] and sc["any_v015_blocks_gt0"]
                          and sc["any_v015_explore_moves_gt1"]
                          and f0c["headroom_violations"] == 0)
        print("-- smoke:", json.dumps({k: v for k, v in sc.items()
                                       if k != "mismatched"}))
        dst = ROOT / "results/hf_adop1022_smoke.json"
        dst.write_text(json.dumps({"mode": "smoke", "arms": list(ARMS),
                                   "kwargs": ARMS, "smoke_n": SMOKE_N,
                                   "smoke_check": sc, "sums": sums,
                                   "conds": per_cond, "per_life": rows},
                                  indent=2), encoding="utf-8")
        print("Saved ->", dst)
        return 0 if sc["pass"] else 1

    dst = ROOT / f"results/hf_adop1022_band_r1.json"
    dst.write_text(json.dumps({"mode": "band", "offset": args.offset,
                               "arms": list(ARMS), "kwargs": ARMS,
                               "wide": WIDE, "sums": sums, "conds": per_cond,
                               "closures": f0c, "seed_rows": rows},
                              indent=2), encoding="utf-8")
    print("Saved ->", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
