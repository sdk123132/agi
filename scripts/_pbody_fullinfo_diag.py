"""docs/1012 diagnostic: decompose the p_body oracle gap into INFORMATION vs
PLANNING.

Three arms on 7x80 registered seeds:
  normal   : CuriosityAgent v0.14 (partial info, must explore)
  fullinfo : v0.14 but ALL true resources injected into belief at t=0 and the
             whole map marked observed (frontier empty -> never explores). This
             hands the agent the oracle's INFORMATION but keeps the agent's own
             chain-vs-frontier PLANNING.
  oracle   : floor_feasibility.oracle_episode (myopic greedy, full info).

Read-out:
  fullinfo ~= oracle  -> the gap is INFORMATION (exploration cost is structural;
                         a deeper planner over the same belief cannot close it).
  fullinfo << oracle  -> the gap is PLANNING (a rollout/search planner is worth
                         building).
  fullinfo >> oracle  -> the agent's planner beats myopic greedy given info.

Diagnostic only: fullinfo is an oracle-info cheat, NOT a deployable algorithm.
Run: .venv/Scripts/python.exe scripts/_pbody_fullinfo_diag.py
"""
import sys, json, time
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from scripts.floor_feasibility import oracle_episode
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")


def inject_fullinfo(ag, cfg):
    for r in cfg.resources:
        ag.ents[r.entity_id] = {"x": r.x, "y": r.y, "n": 100,
                                "rem": float(r.energy), "seen": 0, "misses": 0}
    ag.discovered = len(cfg.resources)
    ag.new_cells_seen = GRID_N * GRID_N
    ag.obs_cells = {(i, j): 1 for i in range(GRID_N) for j in range(GRID_N)}
    ag.frontier = set()


def run(task):
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    if arm == "oracle":
        return (cond, seed, arm, int(bool(oracle_episode(env)["survived"])), 0)
    ag = CuriosityAgent(cfg, **V014)
    ag.reset()
    if arm == "fullinfo":
        inject_fullinfo(ag, cfg)
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs); r = env.step(a)
        ag.learn_step(a, r.info, r.observation); obs = r.observation
    return (cond, seed, arm, int(bool(obs.alive)), obs.step)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0,
                    help="shift all bands for an independent replication")
    args = ap.parse_args()
    off = args.offset
    arms = ("normal", "fullinfo", "oracle")
    tasks = [(c, s + off, a) for a in arms for c in CONDS for s in SEED_BANDS[c]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    agg = {c: {a: {"surv": 0, "n": 0, "steps": 0} for a in arms} for c in CONDS}
    for c, s, a, surv, steps in rows:
        agg[c][a]["surv"] += surv
        agg[c][a]["n"] += 1
        agg[c][a]["steps"] += steps
    print(f"7x80 full-info diagnostic offset={off} ({time.time()-t0:.1f}s)")
    print(f"{'cond':20s} {'normal':>9s} {'fullinfo':>9s} {'oracle':>9s} "
          f"{'info_gap':>9s} {'plan_gap':>9s}")
    sums = {a: 0.0 for a in arms}
    out = {}
    for c in CONDS:
        r = {a: agg[c][a]["surv"] / agg[c][a]["n"] for a in arms}
        for a in arms:
            sums[a] += r[a]
        info_gap = r["fullinfo"] - r["normal"]   # gain from handing over info
        plan_gap = r["oracle"] - r["fullinfo"]    # remaining gap = planning
        out[c] = {**{a: {"rate": r[a], "surv": agg[c][a]["surv"],
                         "mean_steps": agg[c][a]["steps"] / agg[c][a]["n"]}
                     for a in arms},
                  "info_gap": info_gap, "plan_gap": plan_gap}
        print(f"{c:20s} {r['normal']:>9.3f} {r['fullinfo']:>9.3f} "
              f"{r['oracle']:>9.3f} {info_gap:>+9.3f} {plan_gap:>+9.3f}")
    print("-" * 70)
    print(f"{'SUM':20s} {sums['normal']:>9.4f} {sums['fullinfo']:>9.4f} "
          f"{sums['oracle']:>9.4f}")
    tag = f"_off{off}" if off else ""
    dst = ROOT / f"results/pbody_fullinfo_diag{tag}.json"
    dst.write_text(json.dumps({"arms": arms, "offset": off, "conds": out,
                               "sums": sums}, indent=2), encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()