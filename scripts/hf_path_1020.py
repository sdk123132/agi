"""docs/1020: mechanism attribution for harvest_first. Measurement only.

No new candidate, no new flag, curiosity_exploration.py is NOT modified.

Arms: v014, harvest_first.  Bands: offset 0 (registered, apparatus validation)
and offset +3900000 (new, blind; p_resource_layout at 240 seeds for power).

New instrumentation, all in this file:
  * energy trajectory -> min / argmin / late-min / below-threshold counts / profile
  * prefix (first 150 actions) intake rate, burn rate, net rate
  * per-leg attribution of newly observed cells and newly discovered resources.
    _perceive runs at the TOP of act (curiosity_exploration.py:1442), so what is
    seen at step t was caused by the action taken at t-1 -> attribute to the
    PREVIOUS branch; t=0 attributes to "spawn".
  * bite packing: full / tank_limited / resource_limited, using the environment's
    own headroom (passive is deducted BEFORE forage, environment.py:169 vs :239).

F0b is the strong gate: every field docs/1019 already stored must be reproduced
EXACTLY on the registered band, otherwise the new instrument is not trusted.

Run: .venv/Scripts/python.exe scripts/hf_path_1020.py --offset 0
     .venv/Scripts/python.exe scripts/hf_path_1020.py --offset 3900000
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
ARMS = {"v014": V014, "harvest_first": dict(V014, harvest_first=True)}
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
LEGS = ("harvest", "explore", "other", "spawn")
PREFIX = 150
LATE = 150
PROFILE = (50, 100, 150, 200, 250)
# docs/1020 §3.2: power increase for the rescued-stratum inference, declared in
# the pre-registration. Raw-seed overlap with p_dynamics/p_vision is harmless:
# perturbed_world keys on (cond, seed).
WIDE = {"p_resource_layout": 240}


def leg_of(branch):
    # r2 fix: "spawn" used to fall through to "other", mis-bucketing the ~33
    # cells perceived at t=0. No F1-F4 criterion reads the leg split.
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
    gained = gained_p = 0.0
    moves_p = 0
    bites = forage_steps = rest_steps = 0
    n_full = n_tank = n_res = 0
    tank_g = []
    headroom_violation = 0
    traj = [obs.energy]
    prev_branch = "spawn"
    prev_cells = len(ag.obs_cells)
    prev_disc = ag.discovered

    for t in range(HORIZON):
        if not obs.alive:
            break
        e_before = obs.energy
        a = ag.act(obs)
        # belief was just updated for the position reached by the PREVIOUS action
        lg = leg_of(prev_branch)
        cells[lg] += len(ag.obs_cells) - prev_cells
        disc[lg] += ag.discovered - prev_disc
        prev_cells, prev_disc = len(ag.obs_cells), ag.discovered

        branch = (ag.last_focus or {}).get("branch", "?")
        if a.kind is ActionType.MOVE:
            mv[leg_of(branch)] += 1
            if t < PREFIX:
                moves_p += 1
        elif a.kind is ActionType.FORAGE:
            forage_steps += 1
        elif a.kind is ActionType.REST:
            rest_steps += 1

        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if g > 0:
            bites += 1
            gained += g
            if t < PREFIX:
                gained_p += g
            # environment deducts passive first (environment.py:169), then caps
            # the bite by max_energy - energy (:239)
            hr = cap - max(0.0, e_before - passive)
            if g > min(meal, hr) + 1e-9:
                headroom_violation += 1
            if g >= meal - 1e-9:
                n_full += 1
            elif hr < meal:
                n_tank += 1
                tank_g.append(g)
            else:
                n_res += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        traj.append(obs.energy)
        prev_branch = branch

    T = obs.step
    moves_total = sum(mv.values())
    late = traj[LATE:]
    out = dict(
        cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
        death_step=T, end_energy=obs.energy, end_integrity=obs.integrity,
        moves_total=moves_total,
        moves_harvest=mv["harvest"], moves_explore=mv["explore"],
        bites=bites, gained=gained,
        coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
        discovered=ag.discovered,
        blocks=ag.census.get("harvest_first_block", 0),
        passive=passive, move_cost=move, supply=float(sum(r.energy for r in cfg.resources)),
        min_energy_all=min(traj), argmin_all=int(traj.index(min(traj))),
        min_energy_late=min(late) if late else None,
        argmin_late=(LATE + int(late.index(min(late)))) if late else None,
        n_below_10=sum(1 for e in traj if e < 10.0),
        n_below_25=sum(1 for e in traj if e < 25.0),
        gained_150=gained_p, moves_150=moves_p,
        intake_rate_150=gained_p / PREFIX,
        burn_rate_150=passive + move * moves_p / PREFIX,
        net_rate_150=(gained_p - passive * PREFIX - move * moves_p) / PREFIX,
        intake_rate_all=gained / T if T else None,
        burn_rate_all=(passive + move * moves_total / T) if T else None,
        net_rate_all=((gained - passive * T - move * moves_total) / T) if T else None,
        forage_steps=forage_steps, forage_hits=bites, rest_steps=rest_steps,
        n_full=n_full, n_tank_limited=n_tank, n_resource_limited=n_res,
        median_tank_g=(sorted(tank_g)[len(tank_g) // 2] if tank_g else None),
        rearrange_bound=bites - math.ceil(gained / meal) if gained > 0 else 0,
        headroom_violation=headroom_violation,
        cells_by_leg=cells, disc_by_leg=disc, moves_by_leg=mv,
        closure_cells=int(sum(cells.values()) == len(ag.obs_cells)),
        closure_disc=int(sum(disc.values()) == ag.discovered),
        closure_moves=int(sum(mv.values()) == moves_total),
    )
    for s in PROFILE:
        out[f"e_at_{s}"] = traj[s] if len(traj) > s else None
    return out


STORED = ("moves_total", "moves_harvest", "moves_explore", "bites", "gained",
          "coverage_end", "discovered", "death_step", "end_energy")


def f0b_check(rows):
    """Every field docs/1019 stored must be reproduced exactly."""
    prev = json.loads((ROOT / "results/harvest_first_confirm_off0.json")
                      .read_text(encoding="utf-8"))
    old = {(r["cond"], r["seed"], r["arm"]): r for r in prev["per_life"]
           if r["arm"] in ARMS}
    bad, n = [], 0
    for r in rows:
        k = (r["cond"], r["seed"], r["arm"])
        o = old.get(k)
        if o is None:
            bad.append(f"{k}|missing_in_archive"); continue
        n += 1
        for f in STORED:
            a, b = r[f], o[f]
            if isinstance(a, float) or isinstance(b, float):
                ok = abs(float(a) - float(b)) < 1e-12
            else:
                ok = a == b
            if not ok:
                bad.append(f"{k}|{f}|{a}!={b}")
        if r["surv"] != o["surv"]:
            bad.append(f"{k}|surv")
    return {"n_compared": n, "n_fields": len(STORED) + 1,
            "mismatched": bad[:40], "n_mismatched": len(bad), "pass": not bad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()
    off = args.offset
    tasks = []
    for a in ARMS:
        for c in CONDS:
            k = WIDE.get(c, 80) if off else 80
            base = SEED_BANDS[c][0]
            tasks += [(c, base + off + i, a) for i in range(k)]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))

    print(f"docs/1020 path offset={off}  lives={len(rows)}  ({time.time()-t0:.1f}s)")
    sums = {a: 0.0 for a in ARMS}
    per_cond = {}
    for c in CONDS:
        d = {}
        for a in ARMS:
            rs = [r for r in rows if r["cond"] == c and r["arm"] == a]
            n = len(rs)
            d[a] = {"n": n, "surv": sum(r["surv"] for r in rs),
                    "rate": sum(r["surv"] for r in rs) / n}
            for k in ("moves_total", "discovered", "bites", "gained", "min_energy_all",
                      "min_energy_late", "n_below_10", "e_at_150", "net_rate_150",
                      "n_tank_limited", "n_full"):
                v = [r[k] for r in rs if r[k] is not None]
                d[a]["mean_" + k] = sum(v) / len(v) if v else None
            d[a]["disc_per_move"] = (d[a]["mean_discovered"] / d[a]["mean_moves_total"]
                                     if d[a]["mean_moves_total"] else None)
            sums[a] += d[a]["rate"]
        per_cond[c] = d
        print(f"  {c:20s} n={d['v014']['n']:3d} "
              f"v014 {d['v014']['rate']:.4f}  hf {d['harvest_first']['rate']:.4f}  "
              f"dpm {d['v014']['disc_per_move']:.4f}->{d['harvest_first']['disc_per_move']:.4f}")
    print(f"  {'SUM':20s} v014 {sums['v014']:.4f}  hf {sums['harvest_first']:.4f}")

    f0 = {}
    if off == 0:
        f0["F0b"] = f0b_check(rows)
        prev = json.loads((ROOT / "results/harvest_first_confirm_off0.json")
                          .read_text(encoding="utf-8"))
        bad = []
        for c in CONDS:
            for a in ARMS:
                o = {r["seed"]: r["surv"] for r in prev["per_life"]
                     if r["cond"] == c and r["arm"] == a}
                nw = {r["seed"]: r["surv"] for r in rows
                      if r["cond"] == c and r["arm"] == a}
                if o != nw:
                    bad.append(f"{c}|{a}")
        f0["F0a"] = {"survival_vectors_identical": not bad, "mismatched": bad,
                     "v014_sum": sums["v014"], "hf_sum": sums["harvest_first"],
                     "v014_matches_3.5625": abs(sums["v014"] - 3.5625) < 1e-12,
                     "hf_matches_3.8500": abs(sums["harvest_first"] - 3.85) < 1e-12}
        print("-- F0a:", json.dumps(f0["F0a"]))
        print(f"-- F0b: compared {f0['F0b']['n_compared']} lives x "
              f"{f0['F0b']['n_fields']} fields, mismatches={f0['F0b']['n_mismatched']} "
              f"=> {'PASS' if f0['F0b']['pass'] else 'FAIL'}")
        if f0["F0b"]["mismatched"]:
            print("   ", f0["F0b"]["mismatched"][:10])

    f0["F0c"] = {
        "cells_closure_all": all(r["closure_cells"] for r in rows),
        "disc_closure_all": all(r["closure_disc"] for r in rows),
        "moves_closure_all": all(r["closure_moves"] for r in rows),
        "forage_hits_eq_bites": all(r["forage_hits"] == r["bites"] for r in rows),
        "headroom_violations": sum(r["headroom_violation"] for r in rows),
    }
    f0["F0d"] = {
        "any_leg_cells_positive": any(r["cells_by_leg"][l] > 0 for r in rows for l in LEGS),
        "any_life_below_10": any(r["n_below_10"] > 0 for r in rows),
        "any_tank_limited": any(r["n_tank_limited"] > 0 for r in rows),
        "n_lives_below_10": sum(1 for r in rows if r["n_below_10"] > 0),
    }
    print("-- F0c:", json.dumps(f0["F0c"]))
    print("-- F0d:", json.dumps(f0["F0d"]))

    dst = ROOT / f"results/hf1020_path_r2_off{off}.json"
    dst.write_text(json.dumps({"offset": off, "arms": list(ARMS), "kwargs": ARMS,
                               "revision": "r2 (spawn leg attribution fix)",
                               "wide": WIDE if off else {}, "prefix": PREFIX,
                               "sums": sums, "conds": per_cond, "F0": f0,
                               "seed_rows": rows}, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()