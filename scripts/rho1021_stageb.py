"""docs/1021 stage B: the two isolated density channels, judged as pre-registered.

Arms (§4.2, 9+1). Bands (§4.4): registered (offset 0) and +4000000, with
p_resource_layout widened to 240 on the new band. v011 runs on the registered
band only. Pool(6), no AC922. Rows sorted (cond, seed, arm) -- hard rule 5.

Leg attribution, energy accounting and the explore-leg disc/move shape are
INHERITED from docs/1020 F2 (scripts/hf_path_1020.py:89-108), not reinvented:
_perceive runs at the TOP of act, so cells/discovered seen at step t were caused
by the action at t-1 -> attribute to the PREVIOUS branch; t=0 -> "spawn".

C0 is a hard stop: v014 must reproduce 3.5625 and v011 3.0125 bit-exactly, and
every stored per-life field of the docs/1019 archive must match. Nothing else is
interpreted until C0 passes.

Run: .venv/Scripts/python.exe scripts/rho1021_stageb.py --offset 0
     .venv/Scripts/python.exe scripts/rho1021_stageb.py --offset 4000000
"""
import sys, json, time, math, hashlib, argparse, statistics, random
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN
from scripts._pbody_fullinfo_diag import inject_fullinfo
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
V014 = dict(plan=True, marginal_pricing=True, frontier_pick="cells")
HF = dict(V014, harvest_first=True)
ARMS = {
    "v014": V014,
    "hf": HF,
    "hf_val_gf": dict(HF, frontier_rho_field=True, rho_field_fallback="gf"),
    "hf_val_ff": dict(HF, frontier_rho_field=True, rho_field_fallback="ff"),
    "hf_cells_gf": dict(HF, frontier_pick="field_cells", rho_field_fallback="gf"),
    "hf_cells_ff": dict(HF, frontier_pick="field_cells", rho_field_fallback="ff"),
    "hf_mirror": dict(HF, frontier_pick="field_cells_mirror", rho_field_fallback="gf"),
    "fullinfo": V014,
    "fullinfo_field": dict(V014, frontier_pick="field_cells", rho_field_fallback="gf"),
    "v011": {},
}
FULLINFO = ("fullinfo", "fullinfo_field")
WHETHER = ("hf_val_gf", "hf_val_ff")
WHERE = ("hf_cells_gf", "hf_cells_ff")
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")
LEGS = ("harvest", "explore", "other", "spawn")
WIDE = {"p_resource_layout": 240}
# docs/1019 stored fields that C0 must reproduce exactly.
STORED = ("moves_total", "moves_harvest", "moves_explore", "bites", "gained",
          "coverage_end", "discovered", "death_step", "end_energy")
BOOT_B = 20000
BOOT_SEED = 20261112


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
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **ARMS[arm])
    ag.reset()
    if arm in FULLINFO:
        inject_fullinfo(ag, cfg)
    obs = env.reset()

    mv = {b: 0 for b in LEGS}
    cells = {b: 0 for b in LEGS}
    disc = {b: 0 for b in LEGS}
    gained = 0.0
    bites = 0
    acts = []
    prev_branch = "spawn"
    prev_cells = len(ag.obs_cells)
    prev_disc = ag.discovered

    for t in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        acts.append((a.kind.value, a.dx, a.dy))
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
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        prev_branch = branch

    moves_total = sum(mv.values())
    return dict(
        cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
        death_step=obs.step, end_energy=obs.energy,
        moves_total=moves_total, moves_harvest=mv["harvest"],
        moves_explore=mv["explore"], bites=bites, gained=gained,
        coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
        discovered=ag.discovered,
        blocks=ag.census.get("harvest_first_block", 0),
        cells_by_leg=cells, disc_by_leg=disc, moves_by_leg=mv,
        disc_per_move_explore=(disc["explore"] / mv["explore"]
                               if mv["explore"] else None),
        action_digest=hashlib.sha256(repr(acts).encode()).hexdigest(),
        n_actions=len(acts),
        closure_cells=int(sum(cells.values()) == len(ag.obs_cells)),
        closure_disc=int(sum(disc.values()) == ag.discovered),
        closure_moves=int(sum(mv.values()) == moves_total),
    )


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def boot_mean(d, rng, B=BOOT_B):
    """Paired bootstrap of a mean: resample ONE index, take its paired delta."""
    n = len(d)
    if n == 0:
        return None
    ms = sorted(sum(rng.choices(d, k=n)) / n for _ in range(B))
    return {"mean": sum(d) / n, "ci_lo": ms[int(0.025 * B)],
            "ci_hi": ms[min(B - 1, int(0.975 * B))], "n": n}


def boot_band_sum(per_cond_deltas, rng, B=BOOT_B):
    """Band sum = sum of 7 per-world RATES. Resample seeds WITHIN each world so
    unequal n (layout widened to 240) cannot weight one world three times."""
    items = [(c, d) for c, d in per_cond_deltas.items() if d]
    if not items:
        return None
    draws = []
    for _ in range(B):
        draws.append(sum(sum(rng.choices(d, k=len(d))) / len(d) for _, d in items))
    draws.sort()
    pt = sum(sum(d) / len(d) for _, d in items)
    return {"mean": pt, "ci_lo": draws[int(0.025 * B)],
            "ci_hi": draws[min(B - 1, int(0.975 * B))],
            "n": sum(len(d) for _, d in items)}


def mcnemar(b, c):
    """Exact two-sided McNemar on discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def c0_check(rows, off):
    """Hard stop. Registered band only; every stored field must match."""
    out = {"applicable": off == 0}
    if off != 0:
        return out
    sums = {}
    for a in ("v014", "v011"):
        rs = [r for r in rows if r["arm"] == a]
        sums[a] = sum(r["surv"] for r in rs) / 80.0
    out["v014_sum"] = sums["v014"]
    out["v011_sum"] = sums["v011"]
    out["v014_bit_exact"] = sums["v014"] == 3.5625
    out["v011_bit_exact"] = sums["v011"] == 3.0125
    prev = json.loads((ROOT / "results/harvest_first_confirm_off0.json")
                      .read_text(encoding="utf-8"))
    old = {(r["cond"], r["seed"], r["arm"]): r for r in prev["per_life"]}
    amap = {"v014": "v014", "hf": "harvest_first", "v011": "v011",
            "fullinfo": "fullinfo"}
    bad, n = [], 0
    for r in rows:
        if r["arm"] not in amap:
            continue
        o = old.get((r["cond"], r["seed"], amap[r["arm"]]))
        if o is None:
            bad.append(f"{r['cond']}|{r['seed']}|{r['arm']}|missing"); continue
        n += 1
        for f in STORED:
            a, b = r[f], o[f]
            ok = (abs(float(a) - float(b)) < 1e-12
                  if isinstance(a, float) or isinstance(b, float) else a == b)
            if not ok:
                bad.append(f"{r['cond']}|{r['seed']}|{r['arm']}|{f}|{a}!={b}")
        if r["surv"] != o["surv"]:
            bad.append(f"{r['cond']}|{r['seed']}|{r['arm']}|surv")
    out["n_compared"] = n
    out["n_mismatched"] = len(bad)
    out["mismatched"] = bad[:40]
    out["per_life_exact"] = not bad
    out["pass"] = bool(out["v014_bit_exact"] and out["v011_bit_exact"]
                       and out["per_life_exact"])
    return out


def identity_check(rows, a, b):
    """Structural bit-equality, per life. Not a statistical test."""
    A = {(r["cond"], r["seed"]): r for r in rows if r["arm"] == a}
    B = {(r["cond"], r["seed"]): r for r in rows if r["arm"] == b}
    keys = sorted(set(A) & set(B))
    bad = [k for k in keys
           if A[k]["action_digest"] != B[k]["action_digest"]
           or A[k]["surv"] != B[k]["surv"]
           or A[k]["n_actions"] != B[k]["n_actions"]
           or abs(A[k]["end_energy"] - B[k]["end_energy"]) > 1e-12]
    return {"n": len(keys), "n_differing": len(bad),
            "differing": [list(k) for k in bad[:20]], "pass": not bad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--rerun", action="store_true",
                    help="repeat the registered band for the zero-drift check")
    ap.add_argument("--tag", default="", help="suffix for the output file")
    args = ap.parse_args()
    off = args.offset
    arms = [a for a in ARMS if not (a == "v011" and off != 0)]
    tasks = []
    for a in arms:
        for c in CONDS:
            k = WIDE.get(c, 80) if off else 80
            base = SEED_BANDS[c][0]
            tasks += [(c, base + off + i, a) for i in range(k)]
    t0 = time.time()
    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
    el = time.time() - t0
    print(f"docs/1021 stage B offset={off} lives={len(rows)} ({el:.1f}s)")

    # Apparatus guard (AGENTS.md「全零警觉」). The spawn leg can only carry the
    # initial sensor disk (~49 cells at r=4.0). r1 of this runner omitted
    # `prev_branch = branch`, so EVERY cell landed in "spawn" and the explore leg
    # read a flat 0.0000 -- closure still passed, because the totals were right.
    spawn_max = max(r["cells_by_leg"]["spawn"] for r in rows)
    apparatus = {"max_spawn_leg_cells": spawn_max, "spawn_leg_bound": 64,
                 "leg_attribution_ok": spawn_max <= 64,
                 "explore_leg_nonzero_lives": sum(
                     1 for r in rows if r["cells_by_leg"]["explore"] > 0)}
    print("apparatus:", json.dumps(apparatus))

    c0 = c0_check(rows, off)
    print("C0:", json.dumps({k: v for k, v in c0.items() if k != "mismatched"}))
    if off == 0 and not c0["pass"]:
        print("C0 FAILED -- stopping, no interpretation, write an audit.")
        p = ROOT / "results/rho1021_stageB_c0fail.json"
        p.write_text(json.dumps(dict(offset=off, C0=c0, per_life=rows),
                                indent=1, ensure_ascii=False), encoding="utf-8")
        print("wrote", p)
        return

    per, sums = {}, {}
    for c in CONDS:
        per[c] = {}
        for a in arms:
            rs = [r for r in rows if r["cond"] == c and r["arm"] == a]
            n = len(rs)
            d = {"n": n, "surv": sum(r["surv"] for r in rs),
                 "rate": sum(r["surv"] for r in rs) / n}
            for k in ("moves_total", "moves_explore", "moves_harvest", "discovered",
                      "bites", "gained", "coverage_end", "blocks", "end_energy"):
                d["mean_" + k] = mean([r[k] for r in rs])
            d["disc_per_move_explore"] = mean([r["disc_per_move_explore"] for r in rs])
            d["disc_explore"] = mean([r["disc_by_leg"]["explore"] for r in rs])
            d["cells_explore"] = mean([r["cells_by_leg"]["explore"] for r in rs])
            per[c][a] = d
        print(f"  {c:18s} n={per[c]['hf']['n']:3d} "
              + "  ".join(f"{a}={per[c][a]['rate']:.4f}" for a in
                          ("v014", "hf", "hf_cells_gf", "hf_cells_ff", "hf_mirror")))
    for a in arms:
        sums[a] = sum(per[c][a]["rate"] for c in CONDS)
    print("  SUM " + "  ".join(f"{a}={sums[a]:.4f}" for a in arms))

    # C1/C2/C3: paired against hf, per channel, never spliced (§4.3).
    rng = random.Random(BOOT_SEED)
    stats = {}
    for a in arms:
        if a in ("hf", "v011"):
            continue
        st, pcd = {}, {}
        for c in CONDS:
            H = {r["seed"]: r for r in rows if r["cond"] == c and r["arm"] == "hf"}
            A = {r["seed"]: r for r in rows if r["cond"] == c and r["arm"] == a}
            seeds = sorted(set(H) & set(A))
            d = [float(A[s]["surv"] - H[s]["surv"]) for s in seeds]
            pcd[c] = d
            b = sum(1 for s in seeds if A[s]["surv"] == 1 and H[s]["surv"] == 0)
            cc = sum(1 for s in seeds if A[s]["surv"] == 0 and H[s]["surv"] == 1)
            st[c] = {"delta_rate": sum(d) / len(d) if d else None,
                     "boot": boot_mean(d, rng),
                     "b_arm_wins": b, "c_hf_wins": cc, "mcnemar_p": mcnemar(b, cc)}
        st["ALL"] = {"delta_sum": sums[a] - sums["hf"],
                     "boot": boot_band_sum(pcd, rng)}
        stats[a] = st

    ident = {
        "C7_fullinfo_field_vs_fullinfo": identity_check(rows, "fullinfo_field", "fullinfo"),
        "hf_val_gf_vs_hf": identity_check(rows, "hf_val_gf", "hf"),
        "hf_val_ff_vs_hf": identity_check(rows, "hf_val_ff", "hf"),
    }
    closure = {"cells": sum(r["closure_cells"] for r in rows),
               "disc": sum(r["closure_disc"] for r in rows),
               "moves": sum(r["closure_moves"] for r in rows), "n": len(rows)}

    out = dict(doc="docs/1021", stage="B", date="2026-11-12", offset=off,
               rerun=bool(args.rerun), elapsed_s=el, conds=list(CONDS),
               arms={a: ARMS[a] for a in arms}, wide=WIDE if off else {},
               C0=c0, sums=sums, per_cond=per, stats_vs_hf=stats,
               identity=ident, closure=closure, apparatus=apparatus,
               revision="r2",
               r1_disclosure=(
                   "r1 (results/rho1021_stageB_off0.json, _off4000000.json, "
                   "_off0_rerun.json) omitted `prev_branch = branch`, so all "
                   "newly observed cells and discoveries were attributed to the "
                   "spawn leg and every explore/harvest leg read 0.0000. The "
                   "closure checks passed because the totals were correct. "
                   "Affected fields: cells_by_leg, disc_by_leg, disc_explore, "
                   "cells_explore, disc_per_move_explore, and therefore C4 only. "
                   "surv / rates / moves_by_leg / C0 / C1 / C2 / C3 / C5 / C6 / C7 "
                   "are unaffected. r1 artifacts are kept unmodified (results/ is "
                   "append-only); r2 is authoritative for C4."),
               bootstrap=dict(B=BOOT_B, seed=BOOT_SEED,
                              method="paired: resample one seed index within each "
                                     "world, take its (arm - hf) delta; band sum = "
                                     "sum of 7 per-world rates, stratified so the "
                                     "widened layout band cannot weight 3x"),
               bands_consumed=([off] if off else []),
               engine_modified=True,
               engine_edits="docs/1021 §4.1 only",
               dose_artifact="results/rho1021_dose.json",
               stageA_artifact="results/rho1021_stageA_r3.json",
               per_life=rows)
    tag = ("_rerun" if args.rerun else "") + args.tag
    p = ROOT / f"results/rho1021_stageB_off{off}_r2{tag}.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", p)
    for k, v in ident.items():
        print(f"  {k}: n={v['n']} differing={v['n_differing']} pass={v['pass']}")


if __name__ == "__main__":
    main()