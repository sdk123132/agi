"""docs/1030 section 8 item 9 + section 9 S1: mechanism slice for the
deep_sweep rescue round.

Produces results/ds1030_mechanism.json with:
  1. structural_identity -- deep_sweep only fires at fallback branch 5
     (curiosity_exploration.py:1995), so a MAIN life with deep_sweep_cnt==0
     must be bit-identical to the REF twin life on every recorded field.
     Any mismatch = apparatus accident (expected 0).
  2. dose -- deep_sweep_cnt totals and fired-life counts per world per band.
  3. fired_lives -- among MAIN p_body lives where ds actually fired, the
     paired outcome vs the REF twin and what the fired steps bought/spent
     (coverage / discovered / moves / bites / gained / end_energy / death_step
     / leg splits). Unfired lives are identical by (1).
  4. enum_ds_marginal_by_cell -- S1 diagnosis: recompute the deep_sweep
     marginal (ds1 arm minus ds0 arm, same fp/mp/pl/sc cell) from the EXISTING
     results/enum1026_stage1.json per_arm data (no new worlds). docs/1027
     section 6b averaged this marginal over all 256 arms (+13.5312); the cell
     decomposition shows where it came from and whether it was ever positive
     for the strong arms.

Run: .venv/Scripts/python.exe scripts/ds1030_mechanism.py
"""
import io, json, sys
from fractions import Fraction
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BANDS = (4400000, 5000000)
REF = "fpcells_mp1_pl1_sc95_ds0"
MAIN = "fpcells_mp1_pl1_sc95_ds1"
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
FIELDS = ("surv", "death_step", "end_energy", "moves_total",
          "moves_harvest", "moves_explore", "bites", "gained",
          "coverage_end", "discovered", "blocks",
          "cells_by_leg", "disc_by_leg", "moves_by_leg")


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def ds_marginal_by_cell():
    """ds1 - ds0 within (frontier_pick, mp, plan, sc) cells, enum Stage 1."""
    art = json.load(io.open(ROOT / "results/enum1026_stage1.json",
                            encoding="utf-8"))
    pa = art["per_arm"]
    cells = {}
    import re
    for arm, d in pa.items():
        m = re.match(r"fp(\w+)_mp([01])_pl([01])_sc(\d+)_ds([01])", arm)
        if not m:
            raise AssertionError(f"unparsed arm name: {arm}")
        key = (m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)))
        cells.setdefault(key, {})[int(m.group(5))] = d["surv"]
    table = []
    for key in sorted(cells):
        fp, mp, pl, sc = key
        d = cells[key]
        if 0 not in d or 1 not in d:
            raise AssertionError(f"incomplete cell: {key} {d.keys()}")
        table.append({"frontier_pick": fp, "mp": mp, "plan": pl, "sc": sc,
                      "ds0_surv": d[0], "ds1_surv": d[1],
                      "ds_marginal": d[1] - d[0]})
    overall = sum(t["ds_marginal"] for t in table)
    n_cells = len(table)
    pos = [t for t in table if t["ds_marginal"] > 0]
    neg = [t for t in table if t["ds_marginal"] < 0]
    zero = [t for t in table if t["ds_marginal"] == 0]
    # per-frontier_pick mean marginal (over mp/pl/sc cells)
    by_fp = {}
    for t in table:
        by_fp.setdefault(t["frontier_pick"], []).append(t["ds_marginal"])
    fp_mean = {fp: {"mean_marginal": sum(v) / len(v), "n_cells": len(v),
                    "n_positive": sum(1 for x in v if x > 0)}
               for fp, v in sorted(by_fp.items())}
    # the cells that matter for this round
    focus = [t for t in table
             if (t["frontier_pick"] == "cells" and t["mp"] == 1
                 and t["sc"] == 95)
             or (t["frontier_pick"] in ("nearest", "rate") and t["mp"] == 0
                 and t["sc"] == 95)]
    # S1 split: where does the positive marginal live? Bucket cells by the
    # ds0 twin's survival (the arm's own strength on the enum band).
    buckets = {"weak_ds0_le_30": [], "mid_ds0_31_60": [], "strong_ds0_ge_61": []}
    for t in table:
        k = ("weak_ds0_le_30" if t["ds0_surv"] <= 30 else
             "mid_ds0_31_60" if t["ds0_surv"] <= 60 else "strong_ds0_ge_61")
        buckets[k].append(t["ds_marginal"])
    by_bucket = {k: {"n_cells": len(v), "mean_marginal": sum(v) / len(v),
                     "n_positive": sum(1 for x in v if x > 0)}
                 for k, v in buckets.items()}
    return {"n_cells": n_cells,
            "sum_marginal_all_cells": overall,
            "mean_marginal_all_cells": overall / n_cells,
            "n_positive_cells": len(pos), "n_negative_cells": len(neg),
            "n_zero_cells": len(zero),
            "by_frontier_pick": fp_mean,
            "by_ds0_strength_bucket": by_bucket,
            "focus_cells_sc95": focus,
            "cells_table": table,
            "note": "ds1-minus-ds0 survival within identical "
                    "(frontier_pick, marginal_pricing, plan, sweep_cutoff) "
                    "cell, p_body 240 seeds, docs/1026 Stage 1 artifact; "
                    "plan twins averaged implicitly via per-cell pairing"}


def main():
    art = json.load(io.open(ROOT / "results/ds1030_main.json",
                            encoding="utf-8"))
    rows = art["per_life"]
    assert art["invariants"]["closure_cells_all"] and \
        art["invariants"]["closure_disc_all"] and \
        art["invariants"]["headroom_violations"] == 0

    ref = {(r["cond"], r["seed"]): r for r in rows if r["arm"] == REF}
    main_rows = [r for r in rows if r["arm"] == MAIN]

    # 1. structural identity: ds_cnt==0 lives must equal REF twins everywhere
    mism, n_checked = [], 0
    for r in main_rows:
        if r["deep_sweep_cnt"] != 0:
            continue
        n_checked += 1
        o = ref[(r["cond"], r["seed"])]
        for f in FIELDS:
            if r[f] != o[f]:
                mism.append(f"{(r['cond'], r['seed'])}|{f}|"
                            f"{r[f]}!={o[f]}")
    structural = {"n_unfired_lives_checked": n_checked,
                  "n_field_mismatches": len(mism),
                  "mismatches_head": mism[:20],
                  "pass": not mism}

    # 2. dose per world per band
    dose = {}
    for o in BANDS:
        bw = {}
        for c in CONDS:
            if c == "p_scarcity":
                lo, hi = 5050000 if o == 5000000 else 4450000, None
                base = 4450000 if o == 4400000 else 5050000
                lo, hi = base, base + 79
            else:
                base_off = {"clean": 0, "p_resource_layout": 500,
                            "p_dynamics": 600, "p_vision": 700,
                            "p_hazard": 800, "p_body": 900}[c]
                lo = o + base_off
                hi = lo + (239 if c == "p_body" else 79)
            mine = [r for r in main_rows if r["cond"] == c
                    and lo <= r["seed"] <= hi]
            twin = [r for r in rows if r["arm"] == REF and r["cond"] == c
                    and lo <= r["seed"] <= hi]
            bw[c] = {"n_lives": len(mine),
                     "ds_cnt_total": sum(r["deep_sweep_cnt"] for r in mine),
                     "lives_fired": sum(1 for r in mine
                                        if r["deep_sweep_cnt"] > 0),
                     "ref_ds_cnt_total": sum(r["deep_sweep_cnt"]
                                             for r in twin)}
        dose[o] = bw

    # 3. fired-lives paired outcome on p_body (per band) + what ds bought
    fired = {}
    for o in BANDS:
        lo, hi = o + 900, o + 1139
        mine = {r["seed"]: r for r in main_rows if r["cond"] == "p_body"
                and lo <= r["seed"] <= hi}
        fl = sorted(s for s, r in mine.items() if r["deep_sweep_cnt"] > 0)
        up = sum(1 for s in fl if mine[s]["surv"] > ref[( "p_body", s)]["surv"])
        down = sum(1 for s in fl
                   if mine[s]["surv"] < ref[("p_body", s)]["surv"])
        deltas = {}
        for f in ("surv", "death_step", "end_energy", "moves_total",
                  "moves_harvest", "moves_explore", "bites", "gained",
                  "coverage_end", "discovered"):
            deltas[f] = mean(mine[s][f] - ref[("p_body", s)][f] for s in fl)
        deltas["cells_explore"] = mean(
            mine[s]["cells_by_leg"]["explore"]
            - ref[("p_body", s)]["cells_by_leg"]["explore"] for s in fl)
        deltas["cells_harvest"] = mean(
            mine[s]["cells_by_leg"]["harvest"]
            - ref[("p_body", s)]["cells_by_leg"]["harvest"] for s in fl)
        deltas["disc_explore"] = mean(
            mine[s]["disc_by_leg"]["explore"]
            - ref[("p_body", s)]["disc_by_leg"]["explore"] for s in fl)
        deltas["disc_harvest"] = mean(
            mine[s]["disc_by_leg"]["harvest"]
            - ref[("p_body", s)]["disc_by_leg"]["harvest"] for s in fl)
        fired[o] = {
            "n_fired": len(fl),
            "mean_fires_per_fired_life": mean(
                mine[s]["deep_sweep_cnt"] for s in fl),
            "paired_up_among_fired": up, "paired_down_among_fired": down,
            "mean_deltas_fired_lives": deltas,
            "ref_surv_among_fired_seeds": sum(
                ref[("p_body", s)]["surv"] for s in fl),
            "main_surv_among_fired_seeds": sum(mine[s]["surv"] for s in fl),
        }

    # 4. enum ds marginal by cell (S1, existing artifact, zero new worlds)
    enum_cells = ds_marginal_by_cell()

    out = {"doc": "docs/1030", "mode": "mechanism_slice",
           "structural_identity": structural, "dose_per_world": dose,
           "fired_lives_p_body": fired, "enum_ds_marginal_by_cell": enum_cells}
    dst = ROOT / "results/ds1030_mechanism.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("Saved ->", dst)
    print("structural identity:", {k: v for k, v in structural.items()
                                   if k != "mismatches_head"})
    for o in BANDS:
        f = fired[o]
        print(f"band {o}: fired {f['n_fired']}/240, "
              f"up/down among fired {f['paired_up_among_fired']}/"
              f"{f['paired_down_among_fired']}, "
              f"surv among fired main/ref "
              f"{f['main_surv_among_fired_seeds']}/"
              f"{f['ref_surv_among_fired_seeds']}")
        print("   deltas:", json.dumps(
            {k: (round(v, 4) if isinstance(v, float) else v)
             for k, v in f["mean_deltas_fired_lives"].items()}))
    e = enum_cells
    print("enum ds marginal: mean all cells", e["mean_marginal_all_cells"],
          "| pos/neg/zero cells", e["n_positive_cells"], "/",
          e["n_negative_cells"], "/", e["n_zero_cells"])
    print("by ds0 strength bucket:", json.dumps(e["by_ds0_strength_bucket"]))
    print("by frontier_pick:", json.dumps(e["by_frontier_pick"]))
    print("focus cells (sc95, the strong arms):")
    for t in e["focus_cells_sc95"]:
        print("   ", t)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
