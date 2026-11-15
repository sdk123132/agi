"""docs/1019: harvest_first third-band confirmation + same-band headroom.

Measurement only -- no new candidate, no new flag, no default change.

Arms on 7 conditions x 80 seeds x 300 steps, one band per invocation:
  v014         : plan + marginal_pricing + frontier_pick="cells"   (baseline)
  harvest_first: v014 + harvest_first=True                         (docs/1018)
  oracle       : floor_feasibility.oracle_episode (myopic, full info)
  fullinfo     : v014 + inject_fullinfo (docs/1012 diagnostic cheat)
  fullinfo_hf  : fullinfo + harvest_first=True   (D6 identity placebo)
  v011         : CuriosityAgent defaults, registered band only (D5 anchor)

inject_fullinfo is IMPORTED from docs/1012's script, not reimplemented.
oracle/fullinfo read ground truth by construction: declared diagnostics, never
deployable, never a baseline.

Hard rule 5: rows sorted by (cond, seed, arm). results/ is append-only, so this
writes harvest_first_confirm_off*.json and never touches docs/1018 artifacts.

Run: .venv/Scripts/python.exe scripts/harvest_first_confirm.py --offset 0
     .venv/Scripts/python.exe scripts/harvest_first_confirm.py --offset 3700000
     .venv/Scripts/python.exe scripts/harvest_first_confirm.py --offset 3800000
"""
import sys, json, time, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from scripts.floor_feasibility import oracle_episode
from scripts._pbody_fullinfo_diag import inject_fullinfo
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
ARMS = {"v014": V014,
        "harvest_first": dict(V014, harvest_first=True),
        "fullinfo": V014,
        "fullinfo_hf": dict(V014, harvest_first=True)}
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
CAND, BASE = "harvest_first", "v014"


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    if arm == "oracle":
        r = oracle_episode(env)
        return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(r["survived"])),
                    death_step=r["steps"], end_energy=r["energy"],
                    moves_total=None, moves_harvest=None, moves_explore=None,
                    bites=None, gained=None, coverage_end=None,
                    discovered=None, blocks=None)
    ag = CuriosityAgent(cfg, **ARMS.get(arm, {}))
    ag.reset()
    if arm in ("fullinfo", "fullinfo_hf"):
        inject_fullinfo(ag, cfg)
    obs = env.reset()
    mv = {}
    gained = 0.0
    bites = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        if a.kind is ActionType.MOVE:
            b = (ag.last_focus or {}).get("branch", "?")
            mv[b] = mv.get(b, 0) + 1
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        g = r.info.get("energy_gained", 0.0) or 0.0
        gained += g
        if g > 0:
            bites += 1
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step, end_energy=obs.energy,
                moves_total=sum(mv.values()),
                moves_harvest=sum(mv.get(b, 0) for b in HARVEST),
                moves_explore=sum(mv.get(b, 0) for b in EXPLORE),
                bites=bites, gained=gained,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                discovered=ag.discovered,
                blocks=ag.census.get("harvest_first_block", 0))


SCALARS = ("moves_total", "moves_harvest", "moves_explore", "bites", "gained",
           "coverage_end", "discovered", "blocks", "death_step", "end_energy")


def agg(rows, arms):
    out = {}
    for a in arms:
        rs = [r for r in rows if r["arm"] == a]
        if not rs:
            continue
        n = len(rs)
        d = {"n": n, "surv": sum(r["surv"] for r in rs),
             "rate": sum(r["surv"] for r in rs) / n}
        for k in SCALARS:
            vals = [r[k] for r in rs if r[k] is not None]
            d["mean_" + k] = (sum(vals) / len(vals)) if vals else None
        sv = [r for r in rs if r["surv"] == 1]
        d["n_survivors"] = len(sv)
        for k in ("moves_total", "moves_explore", "gained", "end_energy",
                  "coverage_end"):
            vals = [r[k] for r in sv if r[k] is not None]
            d["survivor_mean_" + k] = (sum(vals) / len(vals)) if vals else None
        out[a] = d
    return out


def vec(rows, cond, arm):
    return {r["seed"]: r["surv"] for r in rows
            if r["cond"] == cond and r["arm"] == arm}


def flips(va, vb):
    up = sum(1 for s in va if va[s] > vb.get(s, 0))
    down = sum(1 for s in va if va[s] < vb.get(s, 0))
    return up, down


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()
    off = args.offset
    arms = list(ARMS) + ["oracle"] + (["v011"] if off == 0 else [])
    tasks = [(c, s + off, a) for a in arms for c in CONDS for s in SEED_BANDS[c]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))

    per_cond, sums = {}, {a: 0.0 for a in arms}
    print(f"7x80 confirm offset={off} ({time.time()-t0:.1f}s)")
    print(f"{'cond':20s}" + "".join(f"{a:>15s}" for a in arms))
    for c in CONDS:
        d = agg([r for r in rows if r["cond"] == c], arms)
        per_cond[c] = d
        for a in arms:
            sums[a] += d[a]["rate"]
        print(f"{c:20s}" + "".join(f"{d[a]['rate']:>15.3f}" for a in arms))
    print("-" * (20 + 15 * len(arms)))
    print(f"{'SUM':20s}" + "".join(f"{sums[a]:>15.4f}" for a in arms))

    # D6 identity placebo: fullinfo_hf must equal fullinfo life by life
    d6_bad = []
    for c in CONDS:
        a, b = vec(rows, c, "fullinfo_hf"), vec(rows, c, "fullinfo")
        if a != b:
            d6_bad.append(c)
    d6 = not d6_bad
    print(f"-- D6 identity placebo: {'PASS' if d6 else 'FAIL'} "
          f"(mismatched worlds: {d6_bad})")
    fi = per_cond["p_body"]["fullinfo"]
    print(f"   fullinfo p_body explore moves = {fi['mean_moves_explore']} "
          f"blocks = {fi['mean_blocks']} (structural reason for D6)")

    # D5 drift against the docs/1018 archive (only for the two rerun bands)
    d5 = None
    if off in (0, 3700000):
        prev = json.loads((ROOT / f"results/harvest_first_7world_off{off}.json")
                          .read_text(encoding="utf-8"))
        bad = []
        for c in CONDS:
            for a in (BASE, CAND):
                old = {r["seed"]: r["surv"] for r in prev["per_life"]
                       if r["cond"] == c and r["arm"] == a}
                if vec(rows, c, a) != old:
                    bad.append(f"{c}|{a}")
        d5 = {"survival_vectors_identical": not bad, "mismatched": bad,
              "v014_sum": sums[BASE],
              "v014_sum_matches_3.5625": (abs(sums[BASE] - 3.5625) < 1e-12)
                                         if off == 0 else None,
              "v011_sum": sums.get("v011"),
              "v011_sum_matches_3.0125": (abs(sums["v011"] - 3.0125) < 1e-12)
                                         if off == 0 else None}
        print(f"-- D5 drift: {json.dumps(d5)}")

    # D3 same-band headroom on p_body
    pb = per_cond["p_body"]
    gaps = {}
    for a in ("fullinfo", "oracle"):
        up, down = flips(vec(rows, "p_body", a), vec(rows, "p_body", CAND))
        gaps[a] = {"rate": pb[a]["rate"], "surv": pb[a]["surv"],
                   "gap_left": pb[a]["rate"] - pb[CAND]["rate"],
                   "up_for_arm": up, "down_for_arm": down}
    print(f"-- D3 p_body headroom (same band): hf {pb[CAND]['surv']}/80, "
          + json.dumps(gaps))

    # D4 loose-world attribution on p_resource_layout
    pr = per_cond["p_resource_layout"]
    e0, e1 = pr[BASE]["mean_moves_explore"], pr[CAND]["mean_moves_explore"]
    g0, g1 = pr[BASE]["mean_gained"], pr[CAND]["mean_gained"]
    dE = e1 - e0
    dG = (g1 - g0) / g0 if g0 else 0.0
    if dE <= -6 and abs(dG) <= 0.05:
        d4 = "same_travel_saving_mechanism"
    elif dG >= 0.05:
        d4 = "different_mechanism_harvest_efficiency"
    else:
        d4 = "mechanism_unexplained"
    print(f"-- D4 p_resource_layout: dExplore={dE:+.3f} dGained%={dG:+.4f} "
          f"=> {d4}")
    for a in (BASE, CAND):
        d = pr[a]
        print(f"   {a:14s} surv {d['surv']:2d} moves {d['mean_moves_total']:7.3f} "
              f"harvest {d['mean_moves_harvest']:7.3f} explore {e0 if a==BASE else e1:7.3f} "
              f"bites {d['mean_bites']:6.2f} gained {d['mean_gained']:7.2f} "
              f"cov {d['mean_coverage_end']:.4f} "
              f"survivor_endE {d['survivor_mean_end_energy']}")

    dst = ROOT / f"results/harvest_first_confirm_off{off}.json"
    dst.write_text(json.dumps({"offset": off, "arms": arms, "kwargs": ARMS,
                               "conds": per_cond, "sums": sums,
                               "D6_identity": d6, "D6_mismatched": d6_bad,
                               "D5_drift": d5, "D3_p_body_headroom": gaps,
                               "D4_p_resource_layout": {
                                   "verdict": d4, "delta_explore": dE,
                                   "delta_gained_frac": dG},
                               "per_life": rows}, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()