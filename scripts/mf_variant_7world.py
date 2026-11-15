"""docs/1011: marginal_frontier — complete marginal pricing on the frontier sweep.

Baseline v0.14 = marginal_pricing + frontier_pick="cells" (adopted, sum 3.5625).
Candidate v0.15 adds marginal_frontier=True: price the frontier sweep VALUE at
the move surcharge (move_energy_cost*price_scale), the same marginal rule the
harvest chain (:1307) and gamble tier (:1754) already use but the frontier branch
(:1577) overlooked. Default-off; the v0.14 column must reproduce
curiosity_v014_formal.json bit-for-bit (hard rule 5).

Run:
  .venv/Scripts/python.exe scripts/mf_variant_7world.py --only p_body   # smoke
  .venv/Scripts/python.exe scripts/mf_variant_7world.py                 # 7-world registered
  .venv/Scripts/python.exe scripts/mf_variant_7world.py --offset 3200000  # independent band
"""
from __future__ import annotations
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
ARMS = {
    "v014": dict(plan=True, marginal_pricing=True, frontier_pick="cells"),
    "v015": dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                 marginal_frontier=True),
    "v015_value": dict(plan=True, marginal_pricing=True, frontier_pick="value",
                       marginal_frontier=True),
}
CENSUS_KEYS = ("forage", "rest", "rest_hold", "target_frontier", "target_chain",
               "plan_frontier", "plan_chain", "gamble_entity")


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS[arm])
    ag.reset(); obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs); r = env.step(a)
        ag.learn_step(a, r.info, r.observation); obs = r.observation
    disc = (ag.discovered / ag.n_resources) if ag.n_resources else 0.0
    return {"cond": cond, "seed": seed, "arm": arm,
            "surv": int(bool(obs.alive)), "steps": obs.step,
            "disc": disc, "census": dict(ag.census)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--only", default=None, help="single condition (smoke)")
    ap.add_argument("--arms", default="v014,v015")
    args = ap.parse_args()
    conds = [args.only] if args.only else list(CONDS)
    arms = args.arms.split(",")
    tasks = [(c, s + args.offset, a) for a in arms for c in conds for s in SEED_BANDS[c]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))  # deterministic

    agg = {}
    for c in conds:
        agg[c] = {}
        for a in arms:
            sub = [r for r in rows if r["cond"] == c and r["arm"] == a]
            n = len(sub)
            surv = sum(r["surv"] for r in sub)
            agg[c][a] = {
                "surv": surv, "n": n, "rate": surv / n,
                "mean_steps": sum(r["steps"] for r in sub) / n,
                "mean_disc": sum(r["disc"] for r in sub) / n,
                "census": {k: sum(r["census"].get(k, 0) for r in sub) for k in CENSUS_KEYS},
            }

    # paired flips vs the first arm (baseline)
    base = arms[0]
    flips = {}
    for c in conds:
        flips[c] = {}
        by_seed = {a: {r["seed"]: r["surv"] for r in rows
                       if r["cond"] == c and r["arm"] == a} for a in arms}
        for a in arms[1:]:
            up = sum(1 for s in by_seed[base]
                     if by_seed[a][s] > by_seed[base][s])
            dn = sum(1 for s in by_seed[base]
                     if by_seed[a][s] < by_seed[base][s])
            flips[c][a] = {"up": up, "down": dn}

    print(f"offset={args.offset} arms={arms} conds={conds} ({time.time()-t0:.1f}s)")
    hdr = f"{'cond':20s}" + "".join(f"{a:>12s}" for a in arms)
    print(hdr); print("-" * len(hdr))
    sums = {a: 0.0 for a in arms}
    for c in conds:
        line = f"{c:20s}"
        for a in arms:
            r = agg[c][a]["rate"]; sums[a] += r
            line += f"{r:>12.3f}"
        print(line)
    print("-" * len(hdr))
    print(f"{'SUM':20s}" + "".join(f"{sums[a]:>12.4f}" for a in arms))
    if args.only:
        c = args.only
        for a in arms:
            d = agg[c][a]
            print(f"\n[{a}] {c}: surv={d['surv']}/{d['n']} "
                  f"mean_steps={d['mean_steps']:.1f} disc={d['mean_disc']:.3f}")
            print("  census:", {k: d["census"][k] for k in CENSUS_KEYS})
        print("  flips vs", base, ":", flips[c])

    tag = f"_{args.only}" if args.only else ""
    out = ROOT / "results" / f"mf_7world_off{args.offset}{tag}.json"
    out.write_text(json.dumps({"offset": args.offset, "arms": arms,
                               "kwargs": {a: ARMS[a] for a in arms},
                               "conds": agg, "sums": sums, "flips": flips},
                              indent=2), encoding="utf-8")
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()