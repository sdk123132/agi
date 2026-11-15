"""docs/1207: harvest-leg visit-ORDER 2-opt geometric probe.

W8 audit (inbox/glm_audit_closed_evidence_20261114.md §2.3) notes that docs/1015
W1 only closed the *revisit* dimension (bites/res, revisit_moves), NOT the
*visit-order* dimension (reordering distinct resources). This probe measures the
geometric upper bound on order savings: actual first-bite visit sequence path
length vs 2-opt-reordered path length, in move-step units.

Measurement only. No candidate, no criterion change, no src/ edit, no new band
(reuses docs/1015 offsets 0 and 3400000). v014 arm only.

Run: .venv/Scripts/python.exe scripts/_harvest_order_2opt.py --offset N
"""
import sys, json, math, time, argparse, random
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
COND = "p_body"
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
HARVEST = ("target_chain", "gamble_entity", "move_full")


def path_len(points):
    return sum(math.hypot(points[i+1][0]-points[i][0],
                          points[i+1][1]-points[i][1])
               for i in range(len(points)-1))


def two_opt(points, max_iter=200):
    """Open-path 2-opt: fix points[0] (start), reorder the rest to shorten.
    Returns best length found (local optimum, not guaranteed global)."""
    best = list(points)
    bl = path_len(best)
    n = len(best)
    if n < 4:
        return bl
    for _ in range(max_iter):
        improved = False
        for i in range(1, n-1):
            for j in range(i+1, n):
                cand = best[:i] + best[i:j+1][::-1] + best[j+1:]
                cl = path_len(cand)
                if cl < bl - 1e-12:
                    best, bl = cand, cl
                    improved = True
        if not improved:
            break
    return bl


def run(task):
    seed, offset = task
    cfg = perturbed_world(COND, seed + offset)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **V014)
    ag.reset(); obs = env.reset()
    res_pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    start_pos = tuple(cfg.initial_position)
    visit_seq = []          # first-bite order of distinct resources
    seen = set()
    moves_harvest = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        f = ag.last_focus or {}
        branch = f.get("branch", "?")
        if a.kind is ActionType.MOVE and branch in HARVEST:
            moves_harvest += 1
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        eid = r.info.get("consumed_resource_id")
        g = r.info.get("energy_gained", 0.0) or 0.0
        if eid and g > 0 and eid not in seen:
            seen.add(eid)
            visit_seq.append(eid)
    # geometric order saving (upper bound, ideal straight-line moves)
    pts = [start_pos] + [res_pos[e] for e in visit_seq if e in res_pos]
    k = len(visit_seq)
    covered = sum(1 for e in visit_seq if e in res_pos)
    if k >= 2 and covered == k:
        L_actual = path_len(pts)
        L_2opt = two_opt(pts)
        saving = max(0.0, L_actual - L_2opt)
        saving_steps = saving / cfg.max_move_distance
        valid = True
    else:
        L_actual = L_2opt = saving = saving_steps = 0.0
        valid = False
    return dict(seed=seed, offset=offset, surv=int(bool(obs.alive)),
                death_step=obs.step, moves_harvest=moves_harvest,
                n_resources_bitten=k, visit_seq=visit_seq,
                coord_covered=covered, valid=valid,
                L_actual=L_actual, L_2opt=L_2opt,
                saving=saving, saving_steps=saving_steps)


def boot_ci(vals, n_boot=2000, seed=1207):
    if not vals:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(vals)
    means = []
    for _ in range(n_boot):
        s = sum(vals[rng.randrange(n)] for _ in range(n)) / n
        means.append(s)
    means.sort()
    return (means[int(0.025*n_boot)], means[int(0.975*n_boot)])


def verdict_band(rows):
    valid = [r for r in rows if r["valid"]]
    n = len(rows)
    a2_frac = len(valid)/n if n else 0.0
    mean_mh = sum(r["moves_harvest"] for r in rows)/n if n else 0.0
    out = dict(n=n, n_valid=len(valid), a2_frac=a2_frac, mean_moves_harvest=mean_mh)
    if a2_frac < 0.50:
        out["verdict"] = "V4_floor"
        out["mean_saving_steps"] = 0.0
        out["ci"] = [0.0, 0.0]
        return out
    vals = [r["saving_steps"] for r in valid]
    mean = sum(vals)/len(vals)
    lo, hi = boot_ci(vals)
    out["mean_saving_steps"] = mean
    out["ci"] = [lo, hi]
    sv = sorted(vals)
    out["p90_saving_steps"] = sv[int(0.90*(len(sv)-1))]
    out["max_saving_steps"] = max(vals)
    if mean >= 5.0 and lo > 0.0:
        out["verdict"] = "V1_order_headroom_geometric_ub"
    elif mean < 5.0 and hi < 5.0:
        out["verdict"] = "V2_order_no_headroom"
    else:
        out["verdict"] = "V3_indeterminate"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    seeds = list(SEED_BANDS[COND])
    tasks = [(s, args.offset) for s in seeds]
    t0 = time.time()
    with Pool(args.workers) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda x: x["seed"])
    band = verdict_band(rows)
    # A1 self-check vs docs/1015
    ref = {0: 74.925, 3400000: 75.050}.get(args.offset)
    a1 = abs(band["mean_moves_harvest"] - ref) <= 0.001 if ref is not None else None
    band["A1_ref"] = ref
    band["A1_pass"] = a1
    out = dict(cond=COND, offset=args.offset, arm="v014",
               harvest_branches=HARVEST, band=band, per_life=rows)
    dst = ROOT / f"results/harvest_order_2opt_off{args.offset}.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"harvest_order_2opt offset={args.offset} ({time.time()-t0:.1f}s)")
    print(f"  n={band['n']} valid={band['n_valid']} A2_frac={band['a2_frac']:.3f}")
    print(f"  mean_moves_harvest={band['mean_moves_harvest']:.4f} A1_ref={ref} A1_pass={a1}")
    print(f"  mean_saving_steps={band['mean_saving_steps']:.4f} CI={band['ci']}")
    print(f"  p90={band.get('p90_saving_steps',0):.4f} max={band.get('max_saving_steps',0):.4f}")
    print(f"  VERDICT={band['verdict']}")
    print("Saved ->", dst)


if __name__ == "__main__":
    main()