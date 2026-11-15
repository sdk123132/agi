"""docs/1016: explore_reserve two-band test + C6 mutation check.

Arms on 7 registered conditions x 80 seeds x 300 steps:
  v014    : plan + marginal_pricing + frontier_pick="cells"   (recommended baseline)
  reserve : v014 + explore_reserve=True                       (candidate)
  v011    : CuriosityAgent defaults, registered band only     (C5 anchor)

C6 mutation arms run on p_body only: reserve_scale=10 (reserve far too much ->
exploration should almost always be blocked, coverage must drop) and
reserve_scale=0 (reserve nothing -> gate should almost never fire).

Hard rule 1: the baseline is never silently changed; explore_reserve defaults
to False. Hard rule 5: rows are sorted by (cond, seed, arm) before reduction.

Run: .venv/Scripts/python.exe scripts/reserve_7world.py --offset 0
     .venv/Scripts/python.exe scripts/reserve_7world.py --offset 3500000
"""
import sys, json, math, time, argparse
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
ARMS = {"v014": V014, "reserve": dict(V014, explore_reserve=True)}
# docs/1017: the gate may only ration against an existing harvest alternative.
ARMS_CHAIN = {"v014": V014,
              "reserve_chain": dict(V014, explore_reserve=True,
                                    reserve_requires_chain=True)}
MUT = {"reserve_x10": dict(V014, explore_reserve=True, reserve_scale=10.0),
       "reserve_x0": dict(V014, explore_reserve=True, reserve_scale=0.0)}
MUT_CHAIN = {
    "reserve_chain_x10": dict(V014, explore_reserve=True,
                              reserve_requires_chain=True, reserve_scale=10.0),
    "reserve_chain_x0": dict(V014, explore_reserve=True,
                             reserve_requires_chain=True, reserve_scale=0.0)}
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")


def run(task):
    cond, seed, arm = task
    kw = None
    for table in (ARMS, ARMS_CHAIN, MUT, MUT_CHAIN):
        if arm in table:
            kw = table[arm]
            break
    if kw is None:
        kw = {}
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **kw)
    ag.reset(); obs = env.reset()
    mv = {}
    gained = 0.0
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
        gained += r.info.get("energy_gained", 0.0) or 0.0
    tr = ag.reserve_trace
    blocked = ag.census.get("reserve_block", 0)
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step,
                moves_total=sum(mv.values()),
                moves_harvest=sum(mv.get(b, 0) for b in HARVEST),
                moves_explore=sum(mv.get(b, 0) for b in EXPLORE),
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                gained=gained, discovered=ag.discovered,
                gate_evals=len(tr), gate_blocks=blocked,
                gate_block_frac=(blocked / len(tr)) if tr else 0.0,
                surplus_mean=(sum(s for s, _ in tr) / len(tr)) if tr else None,
                surplus_min=min((s for s, _ in tr), default=None))


SCALARS = ("moves_total", "moves_harvest", "moves_explore", "coverage_end",
           "gained", "discovered", "death_step", "gate_evals", "gate_blocks",
           "gate_block_frac")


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
        sm = [r["surplus_mean"] for r in rs if r["surplus_mean"] is not None]
        d["mean_surplus"] = (sum(sm) / len(sm)) if sm else None
        out[a] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--requires-chain", action="store_true",
                    help="docs/1017 corrected form: gate only rations against "
                         "an existing harvest option")
    args = ap.parse_args()
    off = args.offset
    table = ARMS_CHAIN if args.requires_chain else ARMS
    mut_table = MUT_CHAIN if args.requires_chain else MUT
    cand = "reserve_chain" if args.requires_chain else "reserve"
    arms = list(table) + (["v011"] if off == 0 else [])
    tasks = [(c, s + off, a) for a in arms for c in CONDS for s in SEED_BANDS[c]]
    tasks += [("p_body", s + off, a) for a in mut_table
              for s in SEED_BANDS["p_body"]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))

    per_cond = {}
    print(f"7x80 {cand} offset={off} ({time.time()-t0:.1f}s)")
    print(f"{'cond':20s}" + "".join(f"{a:>16s}" for a in arms))
    sums = {a: 0.0 for a in arms}
    for c in CONDS:
        d = agg([r for r in rows if r["cond"] == c], arms)
        per_cond[c] = d
        for a in arms:
            sums[a] += d[a]["rate"]
        print(f"{c:20s}" + "".join(f"{d[a]['rate']:>16.3f}" for a in arms))
    print("-" * (20 + 16 * len(arms)))
    print(f"{'SUM':20s}" + "".join(f"{sums[a]:>16.4f}" for a in arms))

    print("-- p_body mechanism (C4) --")
    for a in arms:
        d = per_cond["p_body"][a]
        print(f"  {a:14s} surv {d['surv']:2d} moves {d['mean_moves_total']:7.3f} "
              f"harvest {d['mean_moves_harvest']:7.3f} "
              f"explore {d['mean_moves_explore']:7.3f} "
              f"cov {d['mean_coverage_end']:.4f} "
              f"gate {d['mean_gate_blocks']:6.2f}/{d['mean_gate_evals']:6.2f} "
              f"surplus {d['mean_surplus']}")

    pb = per_cond["p_body"][cand]
    a1 = pb["mean_moves_total"] > 20 and pb["mean_gate_block_frac"] < 0.95
    a2 = pb["mean_gate_evals"] > 5
    print(f"-- degeneracy gate (docs/1017 §2.1) -- A1={'PASS' if a1 else 'FAIL'} "
          f"A2={'PASS' if a2 else 'FAIL'}")

    print("-- C6 mutation (p_body) --")
    mut = agg([r for r in rows if r["cond"] == "p_body"], list(mut_table))
    hi, lo = cand + "_x10", cand + "_x0"
    for a, d in mut.items():
        print(f"  {a:20s} surv {d['surv']:2d} cov {d['mean_coverage_end']:.4f} "
              f"explore {d['mean_moves_explore']:7.3f} "
              f"block_frac {d['mean_gate_block_frac']:.4f}")
    c6 = {
        "x10_blocks_more": mut[hi]["mean_gate_block_frac"]
                           > pb["mean_gate_block_frac"],
        "x10_coverage_lower": mut[hi]["mean_coverage_end"]
                              < pb["mean_coverage_end"] - 0.02,
        "x0_blocks_less": mut[lo]["mean_gate_block_frac"]
                          < pb["mean_gate_block_frac"],
    }
    c6["C6_discriminative"] = all(c6.values())
    print("  C6:", json.dumps(c6))

    tag = "reserve_chain" if args.requires_chain else "reserve"
    dst = ROOT / f"results/{tag}_7world_off{off}.json"
    dst.write_text(json.dumps({"offset": off, "arms": arms, "kwargs": table,
                               "mutation_kwargs": mut_table, "conds": per_cond,
                               "sums": sums, "p_body_mutation": mut,
                               "A1_non_degenerate": a1, "A2_gate_evaluated": a2,
                               "C6": c6, "per_life": rows}, indent=2),
                   encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()