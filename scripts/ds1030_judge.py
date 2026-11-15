"""docs/1030: judge gates + mechanism slice for the deep_sweep rescue round.

Gates (docs/1030 sections 5-6, Fraction-judged, float readouts also recorded):
  G1-A / G1-B  MAIN-vs-REF p_body paired diff bootstrap 95% CI low > 0 per band
               (240 seeds/band; B=10000, random.Random(20261113), percentile
               sorted[int(round(q*(B-1)))] -- docs/1022 s5 convention)
  G1-P         same CI on the deterministic concatenation of both bands'
               diff vectors (480 pairs, sorted by (band, seed))
  G2-A / G2-B  MAIN band sum >= REF band sum - 1/10, per band (band sum =
               sum_c surv_c/n_c with n_body=240, others 80, rational)

Established iff all five gates pass -> survivor_confirmed_two_bands;
any gate failing -> confirmation_collapsed (docs/1030 section 6).
Side arms SIDE1/SIDE2 are recorded with the same formulas but judge nothing
(multiple-comparison honesty, docs/1030 section 1/5.4).

Mechanism slice (docs/1030 section 8 item 9): deep_sweep_cnt dose, leg splits,
what ds bought/spent, and the structural identity check -- deep_sweep only
fires at fallback branch 5, so a MAIN life with deep_sweep_cnt==0 must be
bit-identical to the REF twin life (any mismatch = apparatus accident).

Run: .venv/Scripts/python.exe scripts/ds1030_judge.py
"""
import io, json, math, random, sys
from fractions import Fraction
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
BANDS = (4400000, 5000000)
REF = "fpcells_mp1_pl1_sc95_ds0"
MAIN = "fpcells_mp1_pl1_sc95_ds1"
SIDES = ("fpnearest_mp0_pl1_sc95_ds1", "fprate_mp0_pl1_sc95_ds1")
REC014 = "v014"
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
WIDE = {"p_body": 240}
IDENT_FIELDS = ("surv", "death_step", "end_energy", "moves_total",
                "moves_harvest", "moves_explore", "bites", "gained",
                "coverage_end", "discovered", "blocks")


def paired_ci(diffs, b=10000, seed=20261113):
    rng = random.Random(seed)
    n = len(diffs)
    stats = []
    for _ in range(b):
        s = 0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        stats.append(Fraction(s, n))
    stats.sort()
    lo = stats[int(round(0.025 * (b - 1)))]
    hi = stats[int(round(0.975 * (b - 1)))]
    return lo, hi


def mcnemar_exact(b_up, c_down):
    n = b_up + c_down
    if n == 0:
        return Fraction(1)
    k = min(b_up, c_down)
    tail = sum(math.comb(n, i) for i in range(0, k + 1))
    return min(Fraction(1), Fraction(2 * tail, 2 ** n))


def frac_str(x):
    f = Fraction(x).limit_denominator(10 ** 6)
    return f"{f.numerator}/{f.denominator}" if f.denominator != 1 else str(f.numerator)


def band_sum(rows, arm, seeds):
    total = Fraction(0)
    per = {}
    for c in CONDS:
        n = WIDE.get(c, 80)
        rs = [r for r in rows if r["arm"] == arm and r["cond"] == c
              and seeds[c][0] <= r["seed"] <= seeds[c][-1]]
        assert len(rs) == n, (arm, c, len(rs), n)
        s = sum(r["surv"] for r in rs)
        per[c] = {"n": n, "surv": s, "rate_frac": frac_str(Fraction(s, n))}
        total += Fraction(s, n)
    return total, per


def main():
    art = json.load(io.open(ROOT / "results/ds1030_main.json",
                            encoding="utf-8"))
    rows = art["per_life"]
    assert art["invariants"]["closure_cells_all"] and \
        art["invariants"]["closure_disc_all"] and \
        art["invariants"]["headroom_violations"] == 0, "main invariants broken"

    from scripts.ds1030_run import band_seeds
    per_band, arms_all = {}, (MAIN,) + SIDES
    for o in BANDS:
        seeds = band_seeds(o)
        ref_sum, ref_per = band_sum(rows, REF, seeds)
        bres = {"ref": {"band_sum_frac": frac_str(ref_sum),
                        "band_sum_float": float(ref_sum),
                        "g2_floor_frac": frac_str(ref_sum - Fraction(1, 10)),
                        "per_cond": ref_per}}
        ref_body = {r["seed"]: r for r in rows if r["arm"] == REF
                    and r["cond"] == "p_body"
                    and seeds["p_body"][0] <= r["seed"] <= seeds["p_body"][-1]}
        for arm in arms_all:
            cand_body = {r["seed"]: r for r in rows if r["arm"] == arm
                         and r["cond"] == "p_body"
                         and seeds["p_body"][0] <= r["seed"]
                         <= seeds["p_body"][-1]}
            assert set(cand_body) == set(ref_body), (o, arm)
            sd = sorted(cand_body)
            diffs = [cand_body[s]["surv"] - ref_body[s]["surv"] for s in sd]
            up = sum(1 for x in diffs if x == 1)
            down = sum(1 for x in diffs if x == -1)
            point = Fraction(sum(diffs), len(diffs))
            lo, hi = paired_ci(diffs)
            arm_sum, arm_per = band_sum(rows, arm, seeds)
            bres[arm] = {
                "p_body_n": len(diffs),
                "p_body_diff_frac": frac_str(point),
                "p_body_diff_float": float(point),
                "paired_up": up, "paired_down": down,
                "mcnemar_exact_frac": frac_str(mcnemar_exact(up, down)),
                "ci95_low_frac": frac_str(lo), "ci95_high_frac": frac_str(hi),
                "ci95_low_float": float(lo), "ci95_high_float": float(hi),
                "g1": bool(lo > 0),
                "per_cond": arm_per,
                "band_sum_frac": frac_str(arm_sum),
                "band_sum_float": float(arm_sum),
                "g2": bool(arm_sum >= ref_sum - Fraction(1, 10)),
                "band_sum_vs_ref_frac": frac_str(arm_sum - ref_sum),
                "ds_cnt_total": sum(r["deep_sweep_cnt"] for r in rows
                                    if r["arm"] == arm),
                "ds_cnt_lives_fired": sum(1 for r in rows if r["arm"] == arm
                                          and r["deep_sweep_cnt"] > 0
                                          and r["cond"] == "p_body"
                                          and seeds["p_body"][0] <= r["seed"]
                                          <= seeds["p_body"][-1]),
            }
        per_band[o] = bres

    # pooled G1 (deterministic concat: band A diffs then band B diffs,
    # each sorted by seed)
    pooled = {}
    for arm in arms_all:
        dv = []
        for o in BANDS:
            seeds = band_seeds(o)
            ref_body = {r["seed"]: r["surv"] for r in rows if r["arm"] == REF
                        and r["cond"] == "p_body"
                        and seeds["p_body"][0] <= r["seed"]
                        <= seeds["p_body"][-1]}
            cd = {r["seed"]: r["surv"] for r in rows if r["arm"] == arm
                  and r["cond"] == "p_body"
                  and seeds["p_body"][0] <= r["seed"] <= seeds["p_body"][-1]}
            dv += [cd[s] - ref_body[s] for s in sorted(cd)]
        lo, hi = paired_ci(dv)
        pooled[arm] = {"n": len(dv),
                       "diff_frac": frac_str(Fraction(sum(dv), len(dv))),
                       "diff_float": float(Fraction(sum(dv), len(dv))),
                       "ci95_low_frac": frac_str(lo),
                       "ci95_high_frac": frac_str(hi),
                       "ci95_low_float": float(lo),
                       "ci95_high_float": float(hi),
                       "g1_pooled": bool(lo > 0)}

    # verdict (docs/1030 sections 5.3 / 6) -- MAIN only
    g = per_band[BANDS[0]][MAIN]
    gates = {"g1_a": per_band[BANDS[0]][MAIN]["g1"],
             "g1_b": per_band[BANDS[1]][MAIN]["g1"],
             "g1_p": pooled[MAIN]["g1_pooled"],
             "g2_a": per_band[BANDS[0]][MAIN]["g2"],
             "g2_b": per_band[BANDS[1]][MAIN]["g2"]}
    verdict = ("survivor_confirmed_two_bands" if all(gates.values())
               else "confirmation_collapsed")

    # REC014 recorded column (no gate)
    rec = {}
    for o in BANDS:
        seeds = band_seeds(o)
        s, per = band_sum(rows, REC014, seeds)
        rec[o] = {"band_sum_frac": frac_str(s), "per_cond": per}

    out = {"doc": "docs/1030", "mode": "judgement", "ref": REF, "main": MAIN,
           "sides": list(SIDES), "bands": list(BANDS),
           "bootstrap": {"B": 10000, "seed": 20261113,
                         "percentile": "sorted[int(round(q*(B-1)))]"},
           "per_band": per_band, "pooled": pooled, "gates": gates,
           "gates_frac_readout": {
               "g1_a_low": per_band[BANDS[0]][MAIN]["ci95_low_frac"],
               "g1_b_low": per_band[BANDS[1]][MAIN]["ci95_low_frac"],
               "g1_p_low": pooled[MAIN]["ci95_low_frac"],
               "g2_a": f"{per_band[BANDS[0]][MAIN]['band_sum_frac']} >= "
                       f"{per_band[BANDS[0]]['ref']['g2_floor_frac']}",
               "g2_b": f"{per_band[BANDS[1]][MAIN]['band_sum_frac']} >= "
                       f"{per_band[BANDS[1]]['ref']['g2_floor_frac']}"},
           "verdict": verdict, "rec014": rec}
    dst = ROOT / "results/ds1030_judgement.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("Saved ->", dst)
    for o in BANDS:
        r = per_band[o][MAIN]
        print(f"band {o}: ref_band={per_band[o]['ref']['band_sum_frac']} "
              f"MAIN diff={r['p_body_diff_frac']} "
              f"CI[{r['ci95_low_frac']},{r['ci95_high_frac']}] "
              f"G1={int(r['g1'])} band={r['band_sum_frac']} G2={int(r['g2'])} "
              f"up/down={r['paired_up']}/{r['paired_down']}")
    print("pooled MAIN:", pooled[MAIN])
    print("gates:", gates, "=> verdict:", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
