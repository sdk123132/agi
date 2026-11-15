"""docs/1015: where do p_body's ~100 MOVE steps actually go?

docs/1014 C4 FAILED: the lanes flag raised p_body survival 3->9/13 and 3->11/15
on two bands, but coverage at matched move count did NOT rise (0.784 -> 0.748 /
0.785). So the docs/1013 coverage story does not explain the gain. The
survival-conditioned split (results/pbody_survival_conditioned_1014.json) says
the change is in TOTAL moves (median 110 -> 97), not in cells per move.

This script attributes every step to the decision branch that produced it and
splits the move budget into a harvest leg and an exploration leg. It reuses the
agent's own `last_focus` bookkeeping (curiosity_exploration.py:1867, docs/109
§2.2) rather than adding new instrumentation.

Measurement only. No candidate, no criterion change, no src/ edit.
Run: .venv/Scripts/python.exe scripts/_pbody_move_attribution.py [--offset N]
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
COND = "p_body"
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
ARMS = {"v014": V014,
        "lanes": dict(V014, frontier_pick="lanes"),
        "lanes_nearest": dict(V014, frontier_pick="lanes_nearest")}
# census counters that immediately precede a returned action
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")


def run(task):
    seed, arm = task
    cfg = perturbed_world(COND, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS[arm])
    ag.reset(); obs = env.reset()
    steps_by = {}       # "branch|kind" -> count
    dist_by = {}        # branch -> travelled distance
    bites = []          # (step, eid, gained, energy_before)
    res_bites = {}      # eid -> count
    bitten = set()
    revisit_moves = 0   # moves toward an already-bitten resource
    nibble_moves = 0    # moves toward food with less than one meal of tank room
    prev_pos = obs.position
    for _ in range(HORIZON):
        if not obs.alive:
            break
        e_before = obs.energy
        a = ag.act(obs)
        f = ag.last_focus or {}
        branch = f.get("branch", "?")
        tgt = f.get("target_id")
        key = branch + "|" + a.kind.value
        steps_by[key] = steps_by.get(key, 0) + 1
        if a.kind is ActionType.MOVE and tgt in bitten:
            revisit_moves += 1
        if a.kind is ActionType.MOVE and tgt and e_before > cfg.max_energy - 25.0:
            nibble_moves += 1
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        d = math.hypot(obs.position[0] - prev_pos[0], obs.position[1] - prev_pos[1])
        dist_by[branch] = dist_by.get(branch, 0.0) + d
        prev_pos = obs.position
        eid = r.info.get("consumed_resource_id")
        g = r.info.get("energy_gained", 0.0) or 0.0
        if eid and g > 0:
            bites.append((obs.step, eid, g, e_before))
            res_bites[eid] = res_bites.get(eid, 0) + 1
            bitten.add(eid)
    supply = sum(x.energy for x in cfg.resources)
    gained = sum(b[2] for b in bites)
    mv = {}
    for k, v in steps_by.items():
        b, kind = k.split("|")
        if kind == "move":
            mv[b] = mv.get(b, 0) + v
    return dict(seed=seed, arm=arm, surv=int(bool(obs.alive)), death_step=obs.step,
                steps_by=steps_by, dist_by=dist_by,
                moves_harvest=sum(mv.get(b, 0) for b in HARVEST),
                moves_explore=sum(mv.get(b, 0) for b in EXPLORE),
                moves_total=sum(mv.values()),
                rest_steps=sum(v for k, v in steps_by.items() if k.endswith("|rest")),
                forage_steps=sum(v for k, v in steps_by.items()
                                 if k.endswith("|forage")),
                n_bites=len(bites),
                n_full_bites=sum(1 for b in bites if b[2] >= 24.999),
                n_resources_bitten=len(res_bites),
                bites_per_resource=(len(bites) / len(res_bites)) if res_bites else 0.0,
                gained=gained, true_waste=supply - gained,
                revisit_moves=revisit_moves, nibble_moves=nibble_moves,
                dist_harvest=sum(dist_by.get(b, 0.0) for b in HARVEST),
                dist_explore=sum(dist_by.get(b, 0.0) for b in EXPLORE),
                mean_e_before_bite=(sum(b[3] for b in bites) / len(bites)) if bites else 0.0,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N))


SCALARS = ("moves_harvest", "moves_explore", "moves_total", "rest_steps",
           "forage_steps", "n_bites", "n_full_bites", "n_resources_bitten",
           "bites_per_resource", "gained", "true_waste", "revisit_moves",
           "nibble_moves", "dist_harvest", "dist_explore", "mean_e_before_bite",
           "coverage_end", "death_step")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()
    tasks = [(s + args.offset, a) for a in ARMS for s in SEED_BANDS[COND]]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda x: (x["arm"], x["seed"]))
    out = {}
    for arm in ARMS:
        rs = [x for x in rows if x["arm"] == arm]
        n = len(rs)
        d = {"n": n, "surv": sum(x["surv"] for x in rs)}
        for k in SCALARS:
            d["mean_" + k] = sum(x[k] for x in rs) / n
        keys = sorted({k for x in rs for k in x["steps_by"]})
        d["steps_by_branch"] = {
            k: sum(x["steps_by"].get(k, 0) for x in rs) / n for k in keys}
        sv = [x for x in rs if x["surv"]]
        d["survivors"] = {
            "n": len(sv),
            **{("mean_" + k): (sum(x[k] for x in sv) / len(sv)) if sv else None
               for k in SCALARS}}
        out[arm] = d
    print(f"p_body move attribution offset={args.offset} ({time.time()-t0:.1f}s)")
    print(f"{'quantity':26s}" + "".join(f"{a:>16s}" for a in ARMS))
    for k in SCALARS:
        print(f"{k:26s}" + "".join(f"{out[a]['mean_'+k]:>16.3f}" for a in ARMS))
    print("-- survivors only --")
    for k in ("moves_harvest", "moves_explore", "moves_total", "gained",
              "n_bites", "bites_per_resource", "revisit_moves"):
        print(f"{k:26s}" + "".join(
            f"{(out[a]['survivors']['mean_'+k] or 0.0):>16.3f}" for a in ARMS))
    print("-- steps by branch|kind --")
    allk = sorted({k for a in ARMS for k in out[a]["steps_by_branch"]})
    for k in allk:
        print(f"{k:26s}" + "".join(
            f"{out[a]['steps_by_branch'].get(k, 0.0):>16.3f}" for a in ARMS))
    dst = ROOT / f"results/pbody_move_attribution_off{args.offset}.json"
    dst.write_text(json.dumps({"cond": COND, "offset": args.offset,
                               "harvest_branches": HARVEST,
                               "explore_branches": EXPLORE,
                               "arms": out, "per_life": rows}, indent=2),
                   encoding="utf-8")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()