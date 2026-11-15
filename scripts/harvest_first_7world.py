"""docs/1018: harvest_first (zero-parameter exploit-before-explore), two bands.

Arms on 7 registered conditions x 80 seeds x 300 steps:
  v014          : plan + marginal_pricing + frontier_pick="cells"  (baseline)
  harvest_first : v014 + harvest_first=True                        (candidate)
  explore_first : v014 + explore_first=True                        (C6 mirror arm)
  v011          : CuriosityAgent defaults, registered band only     (A3 anchor)

The candidate is the zero-parameter limit of docs/1017's fitted reserve_scale=10
arm, which reached p_body 21/80 and 22/80 but cannot be adopted. C6 here is the
reverse-direction policy's survival gap, not coverage (docs/1017 §6.5 lesson).

Hard rule 1: both flags default to False. Hard rule 5: rows sorted by
(cond, seed, arm) before reduction.

Run: .venv/Scripts/python.exe scripts/harvest_first_7world.py --offset 0
     .venv/Scripts/python.exe scripts/harvest_first_7world.py --offset 3700000
"""
import sys, json, time, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
ARMS = {"v014": V014,
        "harvest_first": dict(V014, harvest_first=True),
        "explore_first": dict(V014, explore_first=True)}
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
CAND, BASE, MIRROR = "harvest_first", "v014", "explore_first"


def run(task):
    cond, seed, arm = task
    kw = ARMS.get(arm, {})
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **kw)
    ag.reset(); obs = env.reset()
    mv = {}
    gained = 0.0
    bites = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        f = ag.last_focus or {}
        if a.kind.value == "move":
            b = f.get("branch", "?")
            mv[b] = mv.get(b, 0) + 1
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        g = r.info.get("energy_gained", 0.0) or 0.0
        gained += g
        if g > 0:
            bites += 1
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step,
                moves_total=sum(mv.values()),
                moves_harvest=sum(mv.get(b, 0) for b in HARVEST),
                moves_explore=sum(mv.get(b, 0) for b in EXPLORE),
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                gained=gained, discovered=ag.discovered, bites=bites,
                blocks=ag.census.get(arm + "_block", 0))


SCALARS = ("moves_total", "moves_harvest", "moves_explore", "coverage_end",
           "gained", "discovered", "bites", "death_step", "blocks")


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
            d["mean_" + k] = sum(r[k] for r in rs) / n
        out[a] = d
    return out


def flips(rows, cond, arm_a, arm_b):
    """paired up/down counts: arm_a survives where arm_b does not, and vice versa."""
    va = {r["seed"]: r["surv"] for r in rows
          if r["cond"] == cond and r["arm"] == arm_a}
    vb = {r["seed"]: r["surv"] for r in rows
          if r["cond"] == cond and r["arm"] == arm_b}
    up = sum(1 for s in va if va[s] > vb.get(s, 0))
    down = sum(1 for s in va if va[s] < vb.get(s, 0))
    return up, down


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()
    off = args.offset
    arms = list(ARMS) + (["v011"] if off == 0 else [])
    tasks = [(c, s + off, a) for a in arms for c in CONDS for s in SEED_BANDS[c]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))

    per_cond = {}
    sums = {a: 0.0 for a in arms}
    print(f"7x80 harvest_first offset={off} ({time.time()-t0:.1f}s)")
    print(f"{'cond':20s}" + "".join(f"{a:>16s}" for a in arms))
    for c in CONDS:
        d = agg([r for r in rows if r["cond"] == c], arms)
        per_cond[c] = d
        for a in arms:
            sums[a] += d[a]["rate"]
        print(f"{c:20s}" + "".join(f"{d[a]['rate']:>16.3f}" for a in arms))
    print("-" * (20 + 16 * len(arms)))
    print(f"{'SUM':20s}" + "".join(f"{sums[a]:>16.4f}" for a in arms))

    print("-- p_body mechanism (A1/C4) --")
    for a in arms:
        d = per_cond["p_body"][a]
        print(f"  {a:14s} surv {d['surv']:2d} moves {d['mean_moves_total']:7.3f} "
              f"harvest {d['mean_moves_harvest']:7.3f} "
              f"explore {d['mean_moves_explore']:7.3f} "
              f"cov {d['mean_coverage_end']:.4f} blocks {d['mean_blocks']:6.2f} "
              f"bites {d['mean_bites']:6.2f} gained {d['mean_gained']:7.2f}")

    pb, bb, mb = (per_cond["p_body"][a] for a in (CAND, BASE, MIRROR))
    a1 = (pb["mean_moves_total"] > 20 and pb["mean_blocks"] > 0
          and pb["mean_moves_explore"] > 1)
    va = [r["surv"] for r in rows if r["cond"] == "p_body" and r["arm"] == CAND]
    vb = [r["surv"] for r in rows if r["cond"] == "p_body" and r["arm"] == BASE]
    a2 = va != vb
    up, down = flips(rows, "p_body", CAND, BASE)
    d_explore = pb["mean_moves_explore"] - bb["mean_moves_explore"]
    d_total = pb["mean_moves_total"] - bb["mean_moves_total"]
    c4 = (-d_explore >= 6.0) and (d_total < 0)
    c6_gap = pb["rate"] - mb["rate"]
    regressions = [{"cond": c, "delta": round(per_cond[c][CAND]["rate"]
                                             - per_cond[c][BASE]["rate"], 4)}
                   for c in CONDS
                   if per_cond[c][CAND]["rate"] - per_cond[c][BASE]["rate"] <= -0.050]
    checks = {
        "A1_non_degenerate": a1,
        "A2_distinguishable": a2,
        "C1_sum_ge_baseline": sums[CAND] >= sums[BASE],
        "C2_p_body_gain": pb["surv"] > bb["surv"],
        "C2_flips_up_gt_down": up > down,
        "C4_explore_down_ge_6_and_total_down": c4,
        "C6_mirror_gap_ge_0.050": c6_gap >= 0.050,
        "C7_p_body_ge_0.20": pb["rate"] >= 0.20,
    }
    print(f"-- paired flips p_body {CAND} vs {BASE}: up={up} down={down}")
    print(f"-- d_explore={d_explore:+.3f} d_total={d_total:+.3f} "
          f"C6 gap={c6_gap:+.4f} regressions={regressions}")
    print("-- checks:", json.dumps(checks, indent=2))

    dst = ROOT / f"results/harvest_first_7world_off{off}.json"
    dst.write_text(json.dumps({"offset": off, "arms": arms, "kwargs": ARMS,
                               "conds": per_cond, "sums": sums,
                               "p_body_flips": {"up": up, "down": down},
                               "delta_explore_moves": d_explore,
                               "delta_total_moves": d_total,
                               "C6_mirror_gap": c6_gap,
                               "C3_regressions": regressions,
                               "checks": checks, "per_life": rows}, indent=2),
                   encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()