"""docs/1030: deep_sweep rescue round -- main candidate v0.15+ds1 on two fresh
independent bands.

Engine copied line-for-line from scripts/enum1026_run.py (itself a verified
copy of hf_adop1022_run.py; keeps the deep_sweep census counter and the leg
fields). The enum1026/enum1029 scripts are NOT modified. Minimal edits: fixed
5-arm set (docs/1030 section 1), 7-world standard layout with p_body widened
to 240 seeds (mirrors docs/1020/1022 WIDE convention), band offsets
+4400000 / +5000000 parameterized.

Modes:
  --smoke   7 arms x 7 worlds x registered p_body seeds {900, 901} (98 lives,
            zero new band consumption). Gates: invariants + REF bitwise vs
            docs/1019 archive + deep_sweep wiring (docs/1030 section 3.1).
  --c0      C0a: REF on registered p_body 900-979 vs
            results/harvest_first_confirm_off0.json (arm harvest_first).
            C0b: REF on p_body 4100900-4100979 vs tonight's
            results/hf_adop1022_band_r1.json (arm v015). Bitwise, 11 fields
            (docs/1030 section 3.2, mirrors enum1026_c0).
  --main    5 arms x 7 worlds x (80 or 240) x 2 bands = 7,200 lives
            (docs/1030 section 4). Gates are judged by scripts/ds1030_judge.py.

Run: .venv/Scripts/python.exe scripts/ds1030_run.py --smoke
     .venv/Scripts/python.exe scripts/ds1030_run.py --c0
     .venv/Scripts/python.exe scripts/ds1030_run.py --main
"""
import sys, json, time, argparse
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world, SEED_BANDS

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
BANDS = (4400000, 5000000)
WIDE = {"p_body": 240}  # docs/1030 section 2, mirrors docs/1020/1022

REF = "fpcells_mp1_pl1_sc95_ds0"
MAIN = "fpcells_mp1_pl1_sc95_ds1"
SIDE1 = "fpnearest_mp0_pl1_sc95_ds1"
SIDE2 = "fprate_mp0_pl1_sc95_ds1"
REC014 = "v014"
ARMS = {
    REF: dict(plan=True, marginal_pricing=True, frontier_pick="cells",
              sweep_cutoff=0.95, deep_sweep=False, harvest_first=True),
    MAIN: dict(plan=True, marginal_pricing=True, frontier_pick="cells",
               sweep_cutoff=0.95, deep_sweep=True, harvest_first=True),
    SIDE1: dict(plan=True, marginal_pricing=False, frontier_pick="nearest",
                sweep_cutoff=0.95, deep_sweep=True, harvest_first=True),
    SIDE2: dict(plan=True, marginal_pricing=False, frontier_pick="rate",
                sweep_cutoff=0.95, deep_sweep=True, harvest_first=True),
    REC014: dict(plan=True, marginal_pricing=True, frontier_pick="cells"),
}
SMOKE_TWINS = {
    "fpnearest_mp0_pl1_sc95_ds0": dict(plan=True, marginal_pricing=False,
                                       frontier_pick="nearest",
                                       sweep_cutoff=0.95, deep_sweep=False,
                                       harvest_first=True),
    "fprate_mp0_pl1_sc95_ds0": dict(plan=True, marginal_pricing=False,
                                    frontier_pick="rate", sweep_cutoff=0.95,
                                    deep_sweep=False, harvest_first=True),
}
DS_TWINS = {MAIN: REF, SIDE1: "fpnearest_mp0_pl1_sc95_ds0",
            SIDE2: "fprate_mp0_pl1_sc95_ds0"}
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
    kw = dict(ARMS.get(arm) or SMOKE_TWINS[arm])
    cfg = perturbed_world(cond, seed)
    passive = float(cfg.passive_energy_cost)
    move = float(cfg.move_energy_cost)
    cap = float(cfg.max_energy)
    meal = float(cfg.forage_energy_gain)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **kw)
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


def band_seeds(o):
    d = {}
    for c in CONDS:
        base = SEED_BANDS[c][0]
        k = WIDE.get(c, 80)
        d[c] = range(base + o, base + o + k)
    return d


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
    ap.add_argument("--main", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    all_arms = dict(ARMS)
    all_arms.update(SMOKE_TWINS)

    if args.smoke:
        tasks = [("p_body", s, a) for a in all_arms for s in SMOKE_SEEDS]
        tasks += [(c, s, a) for a in all_arms for c in CONDS
                  for s in SMOKE_SEEDS if c != "p_body"]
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
        # r2 fix: the docs/1019 archive holds registered-band seeds per cond
        # (clean 0-79, ..., p_body 900-979, ...), so only the p_body rows at
        # 900/901 are comparable. The r1 checker compared ALL smoke rows and
        # mislabeled 12 non-p_body lives as missing_in_archive; r1 is kept at
        # results/ds1030_smoke.json (append-only), cite r2
        # (docs/1020/1023 r1->r2 precedent).
        n_cmp, bad = compare_archive(
            [r for r in rows if r["arm"] == REF and r["cond"] == "p_body"
             and r["seed"] in SMOKE_SEEDS],
            arch, {REF: "harvest_first"})
        # deep_sweep wiring: each ds1 arm must show dose or diverge from its
        # ds0 twin on at least one of the 14 lives (docs/1030 section 3.1).
        ds_gate = {}
        for arm, twin in DS_TWINS.items():
            mine = [r for r in rows if r["arm"] == arm]
            tw = {(r["cond"], r["seed"]): r for r in rows
                  if r["arm"] == twin}
            dose = any(r["deep_sweep_cnt"] > 0 for r in mine)
            diverge = any((r["surv"], r["death_step"], r["moves_total"])
                          != (tw[(r["cond"], r["seed"])]["surv"],
                              tw[(r["cond"], r["seed"])]["death_step"],
                              tw[(r["cond"], r["seed"])]["moves_total"])
                          for r in mine)
            ds_gate[arm] = {"dose": dose, "diverge_from_twin": diverge,
                            "pass": bool(dose or diverge)}
        res = {
            "mode": "smoke", "doc": "docs/1030", "seeds": list(SMOKE_SEEDS),
            "invariants": inv, "ref_archive_compared": n_cmp,
            "ref_archive_mismatched": bad[:40], "n_ref_mismatch": len(bad),
            "ds_wiring": ds_gate,
            "pass": bool(inv["closure_cells_all"] and inv["closure_disc_all"]
                         and inv["headroom_violations"] == 0 and not bad
                         and all(v["pass"] for v in ds_gate.values())),
        }
        print(json.dumps(res))
        dump(ROOT / "results/ds1030_smoke_r2.json", res)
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
            "mode": "c0", "doc": "docs/1030",
            "c0a": {"n": n_a, "mismatched": bad_a[:40], "n_mismatch": len(bad_a),
                    "pass": not bad_a},
            "c0b": {"n": n_b, "mismatched": bad_b[:40], "n_mismatch": len(bad_b),
                    "pass": not bad_b},
            "pass": not bad_a and not bad_b,
        }
        print(json.dumps({k: v for k, v in res.items() if k != "c0a"}))
        print("c0a pass:", res["c0a"]["pass"], "n:", n_a)
        dump(ROOT / "results/ds1030_c0.json", res)
        return 0 if res["pass"] else 1

    if args.main:
        tasks = []
        for o in BANDS:
            seeds = band_seeds(o)
            for arm in ARMS:
                for c in CONDS:
                    tasks += [(c, s, arm) for s in seeds[c]]
        print(f"ds1030 main tasks: {len(tasks)}")
        with Pool(3) as pool:
            rows = pool.map(run, tasks, chunksize=16)
        rows.sort(key=lambda r: (r["cond"], r["seed"], r["arm"]))
        inv = {"closure_cells_all": all(r["closure_cells"] for r in rows),
               "closure_disc_all": all(r["closure_disc"] for r in rows),
               "headroom_violations": sum(r["headroom_violation"] for r in rows)}
        res = {"doc": "docs/1030", "mode": "main", "bands": list(BANDS),
               "arms": list(ARMS), "wide": WIDE,
               "band_seeds": {str(o): {c: [seeds[c][0], seeds[c][-1]]
                                       for c in CONDS}
                              for o in BANDS
                              for seeds in [band_seeds(o)]},
               "invariants": inv, "per_life": rows}
        dump(ROOT / "results/ds1030_main.json", res)
        print(f"main done: {len(rows)} lives ({time.time()-t0:.0f}s)")
        return 0

    print("nothing to do: pass --smoke / --c0 / --main")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
