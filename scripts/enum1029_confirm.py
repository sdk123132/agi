"""docs/1029: blind-band replication of the docs/1027 confirmed configs.

3 arms (REF = v0.15 explicit config; fpnearest_mp0_pl1_sc95_ds0;
fprate_mp0_pl1_sc95_ds0) x 7 worlds x 80 seeds x 5 fresh bands
(offsets 4500000/4600000/4700000/4800000/4900000, verified unclaimed in
docs/1029 section 3). Engine pattern identical to scripts/enum1026_run.py
(itself a verified copy of hf_adop1022_run.py). The enum1026 scripts are NOT
modified.

Gates per band per arm (docs/1029 section 4, Fraction-judged):
  G1  p_body paired diff bootstrap 95% CI low > 0 (B=10000,
      random.Random(20261112), percentile sorted[int(round(q*(B-1)))])
  G2  7-world band sum >= REF band sum - 1/10

Aggregation (docs/1029 section 5): G1&G2 in >=3/5 bands AND G2 in 5/5
  -> multiband_confirmed; 1-2 -> mixed_bands; 0 -> confirmation_collapsed.

Run: .venv/Scripts/python.exe scripts/enum1029_confirm.py
"""
import sys, json, time, random
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
BANDS = (4500000, 4600000, 4700000, 4800000, 4900000)
ARMS = {
    "fpcells_mp1_pl1_sc95_ds0": dict(plan=True, marginal_pricing=True,
                                     frontier_pick="cells", sweep_cutoff=0.95,
                                     deep_sweep=False, harvest_first=True),
    "fpnearest_mp0_pl1_sc95_ds0": dict(plan=True, marginal_pricing=False,
                                       frontier_pick="nearest",
                                       sweep_cutoff=0.95, deep_sweep=False,
                                       harvest_first=True),
    "fprate_mp0_pl1_sc95_ds0": dict(plan=True, marginal_pricing=False,
                                    frontier_pick="rate", sweep_cutoff=0.95,
                                    deep_sweep=False, harvest_first=True),
}
CANDS = ("fpnearest_mp0_pl1_sc95_ds0", "fprate_mp0_pl1_sc95_ds0")
REF = "fpcells_mp1_pl1_sc95_ds0"
HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")


def band_seeds(o):
    return {"clean": range(o, o + 80),
            "p_resource_layout": range(o + 500, o + 580),
            "p_dynamics": range(o + 600, o + 680),
            "p_vision": range(o + 700, o + 780),
            "p_hazard": range(o + 800, o + 880),
            "p_body": range(o + 900, o + 980),
            "p_scarcity": range(o + 50000, o + 50080)}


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
    mv = {b: 0 for b in ("harvest", "explore", "other", "spawn")}
    cells = {b: 0 for b in mv}
    disc = {b: 0 for b in mv}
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
        lg = "spawn" if prev_branch == "spawn" else (
            "harvest" if prev_branch in HARVEST else
            "explore" if prev_branch in EXPLORE else "other")
        cells[lg] += len(ag.obs_cells) - prev_cells
        disc[lg] += ag.discovered - prev_disc
        prev_cells, prev_disc = len(ag.obs_cells), ag.discovered
        branch = (ag.last_focus or {}).get("branch", "?")
        if a.kind is ActionType.MOVE:
            bl = "spawn" if branch == "spawn" else (
                "harvest" if branch in HARVEST else
                "explore" if branch in EXPLORE else "other")
            mv[bl] += 1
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
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step, end_energy=obs.energy,
                moves_total=sum(mv.values()), moves_harvest=mv["harvest"],
                moves_explore=mv["explore"], bites=bites, gained=gained,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                discovered=ag.discovered,
                blocks=ag.census.get("harvest_first_block", 0),
                headroom_violation=headroom_violation,
                closure_cells=int(sum(cells.values()) == len(ag.obs_cells)),
                closure_disc=int(sum(disc.values()) == ag.discovered))


def paired_ci(diffs, n, b=10000, seed=20261112):
    rng = random.Random(seed)
    stats = []
    for _ in range(b):
        s = 0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        stats.append(Fraction(s, n))
    stats.sort()
    return (stats[int(round(0.025 * (b - 1)))],
            stats[int(round(0.975 * (b - 1)))])


def frac_str(x):
    f = Fraction(x).limit_denominator(10 ** 6)
    return f"{f.numerator}/{f.denominator}" if f.denominator != 1 else str(f.numerator)


def main():
    tasks = []
    for o in BANDS:
        seeds = band_seeds(o)
        for arm in ARMS:
            for c in CONDS:
                tasks += [(c, s, arm) for s in seeds[c]]
    t0 = time.time()
    print(f"enum1029 tasks: {len(tasks)}")
    with Pool(3) as pool:
        rows = pool.map(run, tasks, chunksize=16)
    rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
    inv = {"closure_cells_all": all(r["closure_cells"] for r in rows),
           "closure_disc_all": all(r["closure_disc"] for r in rows),
           "headroom_violations": sum(r["headroom_violation"] for r in rows)}
    per_band = {}
    for o in BANDS:
        seeds = band_seeds(o)
        rp = {r["seed"]: r["surv"] for r in rows
              if r["arm"] == REF and r["cond"] == "p_body"
              and seeds["p_body"][0] <= r["seed"] <= seeds["p_body"][-1]}
        ref_band = 0
        ref_by_cond = {}
        for c in CONDS:
            rs = [r for r in rows if r["arm"] == REF and r["cond"] == c
                  and seeds[c][0] <= r["seed"] <= seeds[c][-1]]
            assert len(rs) == 80, (o, c, len(rs))
            ref_by_cond[c] = sum(r["surv"] for r in rs)
            ref_band += sum(r["surv"] for r in rs)
        ref_band = Fraction(ref_band, 80)
        bres = {"ref": {"per_cond": ref_by_cond,
                        "band_sum_frac": frac_str(ref_band),
                        "band_sum_float": float(ref_band),
                        "g2_floor_frac": frac_str(ref_band - Fraction(1, 10))}}
        for arm in CANDS:
            bp = {r["seed"]: r["surv"] for r in rows
                  if r["arm"] == arm and r["cond"] == "p_body"
                  and seeds["p_body"][0] <= r["seed"] <= seeds["p_body"][-1]}
            assert set(bp) == set(rp) and len(bp) == 80, (o, arm)
            sd = sorted(bp)
            diffs = [bp[s] - rp[s] for s in sd]
            up = sum(1 for x in diffs if x == 1)
            down = sum(1 for x in diffs if x == -1)
            point = Fraction(sum(diffs), 80)
            lo, hi = paired_ci(diffs, 80)
            band = 0
            by_cond = {}
            for c in CONDS:
                rs = [r for r in rows if r["arm"] == arm and r["cond"] == c
                      and seeds[c][0] <= r["seed"] <= seeds[c][-1]]
                assert len(rs) == 80
                by_cond[c] = sum(r["surv"] for r in rs)
                band += sum(r["surv"] for r in rs)
            band = Fraction(band, 80)
            bres[arm] = {
                "p_body_diff_frac": frac_str(point),
                "p_body_diff_float": float(point),
                "paired_up": up, "paired_down": down,
                "ci95_low_frac": frac_str(lo), "ci95_high_frac": frac_str(hi),
                "ci95_low_float": float(lo), "ci95_high_float": float(hi),
                "g1": bool(lo > 0),
                "per_cond": by_cond,
                "band_sum_frac": frac_str(band),
                "band_sum_float": float(band),
                "g2": bool(band >= ref_band - Fraction(1, 10)),
            }
        per_band[o] = bres
    verdicts = {}
    for arm in CANDS:
        n_g1 = sum(1 for o in BANDS if per_band[o][arm]["g1"])
        n_g2 = sum(1 for o in BANDS if per_band[o][arm]["g2"])
        n_both = sum(1 for o in BANDS if per_band[o][arm]["g1"]
                     and per_band[o][arm]["g2"])
        if n_both >= 3 and n_g2 == 5:
            w = "multiband_confirmed"
        elif n_both >= 1:
            w = "mixed_bands"
        else:
            w = "confirmation_collapsed"
        verdicts[arm] = {"g1_bands": n_g1, "g2_bands": n_g2, "both_bands": n_both,
                         "verdict": w}
    out = {"doc": "docs/1029", "mode": "confirm_bands", "bands": list(BANDS),
           "arms": list(ARMS), "ref": REF, "candidates": list(CANDS),
           "invariants": inv, "per_band": per_band, "aggregation": verdicts,
           "declarations": [
               "candidates were selected on earlier bands (docs/1026/1027); "
               "these 5 bands are fully blind to that selection",
               "per-band gates identical in form to docs/1026 section 6.2",
               "multiband_confirmed still does not mean adopted (hard rule 1)",
           ]}
    dst = ROOT / "results/enum1029_bands.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"lives={len(rows)} ({time.time()-t0:.0f}s) -> {dst}")
    for o in BANDS:
        line = f"band {o}: ref {per_band[o]['ref']['band_sum_frac']}"
        for arm in CANDS:
            r = per_band[o][arm]
            line += (f" | {arm.split('_')[0][2:]} diff={r['p_body_diff_frac']}"
                     f" CI[{r['ci95_low_frac']},{r['ci95_high_frac']}]"
                     f" G1={int(r['g1'])} band={r['band_sum_frac']}"
                     f" G2={int(r['g2'])}")
        print(line)
    for arm, v in verdicts.items():
        print(arm, v)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
