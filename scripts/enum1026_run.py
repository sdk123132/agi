"""docs/1026: full flag-space enumeration for the p_body survival ceiling.

Engine copied line-for-line from scripts/hf_adop1022_run.py (docs/1022-verified,
F0b lineage, smoke-verified bitwise against the docs/1019 archive) with minimal
edits: the arm kwargs come from scripts/enum1026_grid.py (256 arms, docs/1026
section 2.1), plus a deep_sweep census counter. The original scripts are NOT
modified. Modes:

  --smoke    256 arms x p_body registered seeds {900, 901} (512 lives, zero new
             band consumption). Gates: invariants + reference arm bitwise vs
             docs/1019 archive + deep_sweep wiring (docs/1021 lesson 4).
  --c0       C0a: reference arm on registered p_body band 900-979 vs
             results/harvest_first_confirm_off0.json (arm harvest_first).
             C0b: reference arm on p_body 4100900-4100979 vs tonight's
             results/hf_adop1022_band_r1.json (arm v015). Bitwise, 11 fields.
  --stage1   256 arms x p_body {900-979 registered (reuse) + 4300000-4300159
             new} = 61,440 lives. Survivors are judged by scripts/enum1026_judge.py.
  --stage2   survivor arms + reference arm x 7 worlds x 80 seeds on the
             +4300000 band remainder (docs/1026 section 3 table).

Run: .venv/Scripts/python.exe scripts/enum1026_run.py --smoke
     .venv/Scripts/python.exe scripts/enum1026_run.py --c0
     .venv/Scripts/python.exe scripts/enum1026_run.py --stage1
     .venv/Scripts/python.exe scripts/enum1026_run.py --stage2 --survivors a,b,c
"""
import sys, json, time, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

from scripts.enum1026_grid import build, REF

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
GRID = {a["name"]: a["kwargs"] for a in build()}
STAGE2_SEEDS = {
    "clean": range(4300200, 4300280),
    "p_resource_layout": range(4300300, 4300380),
    "p_dynamics": range(4300400, 4300480),
    "p_vision": range(4300500, 4300580),
    "p_hazard": range(4300600, 4300680),
    "p_body": range(4300700, 4300780),
    "p_scarcity": range(4350000, 4350080),
}
STAGE1_SEEDS = list(range(900, 980)) + list(range(4300000, 4300160))
SMOKE_SEEDS = (900, 901)
# fields that must match the archives life-for-life in the smoke / C0
SMOKE_FIELDS = ("surv", "death_step", "end_energy", "moves_total",
                "moves_harvest", "moves_explore", "bites", "gained",
                "coverage_end", "discovered", "blocks")


HARVEST = ("target_chain", "gamble_entity", "move_full")
EXPLORE = ("target_frontier", "deep_sweep", "escape", "self_pred_follow")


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
    passive = float(cfg.passive_energy_cost)
    move = float(cfg.move_energy_cost)
    cap = float(cfg.max_energy)
    meal = float(cfg.forage_energy_gain)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **GRID[arm])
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
            hr = cap - max(0.0, e_before - passive)
            if g > min(meal, hr) + 1e-9:
                headroom_violation += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        prev_branch = branch
    out = dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
               death_step=obs.step, end_energy=obs.energy,
               moves_total=sum(mv.values()),
               moves_harvest=mv["harvest"], moves_explore=mv["explore"],
               bites=bites, gained=gained,
               coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
               discovered=ag.discovered,
               blocks=ag.census.get("harvest_first_block", 0),
               deep_sweep_cnt=ag.census.get("deep_sweep", 0),
               headroom_violation=headroom_violation,
               cells_by_leg=cells, disc_by_leg=disc, moves_by_leg=mv,
               closure_cells=int(sum(cells.values()) == len(ag.obs_cells)),
               closure_disc=int(sum(disc.values()) == ag.discovered))
    return out


def match_field(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) < 1e-12
    return a == b


def compare_archive(rows, archive_rows, arm_map):
    """arm_map: my arm name -> archive arm name. Returns mismatch list."""
    old = {(r["cond"], r["seed"], r["arm"]): r for r in archive_rows}
    bad, n = [], 0
    for r in rows:
        k = (r["cond"], r["seed"], arm_map[r["arm"]])
        o = old.get(k)
        if o is None:
            bad.append(f"{k}|missing_in_archive"); continue
        n += 1
        for f in SMOKE_FIELDS:
            if not match_field(r[f], o[f]):
                bad.append(f"{k}|{f}|{r[f]}!={o[f]}")
    return n, bad


def dump(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    print("Saved ->", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--c0", action="store_true")
    ap.add_argument("--stage1", action="store_true")
    ap.add_argument("--stage2", action="store_true")
    ap.add_argument("--survivors", type=str, default="")
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    t0 = time.time()
    suffix = args.out or ""

    if args.smoke:
        tasks = [( "p_body", s, a["name"]) for a in build() for s in SMOKE_SEEDS]
        with Pool(3) as pool:
            rows = pool.map(run, tasks, chunksize=4)
        rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
        inv = {
            "lives": len(rows),
            "closure_cells_all": all(r["closure_cells"] for r in rows),
            "closure_disc_all": all(r["closure_disc"] for r in rows),
            "headroom_violations": sum(r["headroom_violation"] for r in rows),
        }
        arch = json.loads((ROOT / "results/harvest_first_confirm_off0.json")
                          .read_text(encoding="utf-8"))["per_life"]
        n_cmp, bad = compare_archive(
            [r for r in rows if r["arm"] == REF and r["seed"] in SMOKE_SEEDS],
            arch, {REF: "harvest_first"})
        ds_arms = [r for r in rows if r["arm"].endswith("_ds1")]
        ds_dose_arms = 0
        for a in set(r["arm"] for r in ds_arms):
            mine = [r for r in ds_arms if r["arm"] == a]
            twin = [r for r in rows if r["arm"] == a[:-3] + "ds0"
                    and r["seed"] == mine[0]["seed"]]
            t0r = twin[0] if twin else None
            m0 = mine[0]
            if t0r is not None and (any(r["deep_sweep_cnt"] > 0 for r in mine)
                                    or (m0["surv"], m0["death_step"], m0["moves_total"])
                                       != (t0r["surv"], t0r["death_step"],
                                           t0r["moves_total"])):
                ds_dose_arms += 1
        res = {
            "mode": "smoke", "doc": "docs/1026", "seeds": list(SMOKE_SEEDS),
            "invariants": inv, "ref_archive_compared": n_cmp,
            "ref_archive_mismatched": bad[:40], "n_ref_mismatch": len(bad),
            "ds_arms_with_dose": ds_dose_arms,
            "n_ds_arms": len(set(r["arm"] for r in ds_arms)),
            "pass": bool(inv["closure_cells_all"] and inv["closure_disc_all"]
                         and inv["headroom_violations"] == 0 and not bad
                         and ds_dose_arms > 0),
        }
        print(json.dumps({k: v for k, v in res.items()
                          if not k.endswith("mismatched")}))
        dump(ROOT / f"results/enum1026_smoke{suffix}.json", res)
        return 0 if res["pass"] else 1

    if args.c0:
        tasks = ([("p_body", s, REF) for s in range(900, 980)]
                 + [("p_body", s, REF) for s in range(4100900, 4100980)])
        with Pool(3) as pool:
            rows = pool.map(run, tasks, chunksize=4)
        rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
        a19 = json.loads((ROOT / "results/harvest_first_confirm_off0.json")
                         .read_text(encoding="utf-8"))["per_life"]
        n_a, bad_a = compare_archive([r for r in rows if r["seed"] < 4000000],
                                     a19, {REF: "harvest_first"})
        band = json.loads((ROOT / "results/hf_adop1022_band_r1.json")
                          .read_text(encoding="utf-8"))["seed_rows"]
        n_b, bad_b = compare_archive([r for r in rows if r["seed"] >= 4000000],
                                     band, {REF: "v015"})
        res = {
            "mode": "c0", "doc": "docs/1026",
            "c0a": {"n": n_a, "mismatched": bad_a[:40], "n_mismatch": len(bad_a),
                    "pass": not bad_a},
            "c0b": {"n": n_b, "mismatched": bad_b[:40], "n_mismatch": len(bad_b),
                    "pass": not bad_b},
            "pass": not bad_a and not bad_b,
        }
        print(json.dumps({k: v for k, v in res.items() if k != "c0a"}))
        print("c0a pass:", res["c0a"]["pass"], "n:", n_a)
        dump(ROOT / f"results/enum1026_c0{suffix}.json", res)
        return 0 if res["pass"] else 1

    if args.stage1:
        tasks = [("p_body", s, a["name"]) for a in build() for s in STAGE1_SEEDS]
        print(f"stage1 tasks: {len(tasks)}")
        with Pool(3) as pool:
            rows = pool.map(run, tasks, chunksize=16)
        rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
        per_arm = {}
        for a in sorted(GRID):
            rs = [r for r in rows if r["arm"] == a]
            per_arm[a] = {"n": len(rs),
                          "surv": sum(r["surv"] for r in rs),
                          "mean_death_step": (sum(r["death_step"] for r in rs)
                                              / len(rs)),
                          "blocks_total": sum(r["blocks"] for r in rs),
                          "ds_cnt_total": sum(r["deep_sweep_cnt"] for r in rs),
                          "headroom_violations":
                              sum(r["headroom_violation"] for r in rs)}
        res = {"mode": "stage1", "doc": "docs/1026", "seeds_registered": "900-979",
               "seeds_new": "4300000-4300159", "n_per_arm": 240,
               "per_arm": per_arm, "per_life": rows}
        dump(ROOT / f"results/enum1026_stage1{suffix}.json", res)
        print(f"stage1 done: {len(rows)} lives ({time.time()-t0:.0f}s)")
        for a in (REF, "fp_value_mp1_pl1_sc95_ds0", "fp_rate_mp1_pl1_sc95_ds0",
                  "fp_cells_mp1_pl0_sc95_ds0"):
            print("  ", a, per_arm[a]["surv"])
        return 0

    if args.stage2:
        survivors = [s for s in args.survivors.split(",") if s]
        assert survivors, "--stage2 needs --survivors name1,name2,..."
        arms = [REF] + [s for s in survivors if s != REF]
        tasks = [(c, s, a) for a in arms for c in CONDS for s in STAGE2_SEEDS[c]]
        print(f"stage2 tasks: {len(tasks)} ({len(arms)} arms)")
        with Pool(3) as pool:
            rows = pool.map(run, tasks, chunksize=16)
        rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
        per_arm_cond = {}
        for a in arms:
            d = {}
            for c in CONDS:
                rs = [r for r in rows if r["arm"] == a and r["cond"] == c]
                d[c] = {"n": len(rs), "surv": sum(r["surv"] for r in rs)}
            per_arm_cond[a] = d
        res = {"mode": "stage2", "doc": "docs/1026",
               "survivors": survivors, "arms": arms,
               "stage2_seeds": {c: f"{STAGE2_SEEDS[c][0]}-"
                                     f"{STAGE2_SEEDS[c][-1]}" for c in CONDS},
               "per_arm_cond": per_arm_cond, "per_life": rows}
        dump(ROOT / f"results/enum1026_stage2{suffix}.json", res)
        print(f"stage2 done: {len(rows)} lives ({time.time()-t0:.0f}s)")
        return 0

    print("nothing to do: pass --smoke / --c0 / --stage1 / --stage2")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
