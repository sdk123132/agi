"""docs/1026 section 6 gates + section 10-S2 marginal slice.

  --stage1  survivor gate per arm on the 240 p_body seeds (Fraction):
            Fraction(surv_arm - surv_ref, 240) >= Fraction(5, 100).
            Writes results/enum1026_stage1_judgement.json (per-arm diffs with
            float + rational readings) and results/enum1026_stage1_marginal.json
            (per-axis marginal table = S2 slice).
  --stage2  G1 p_body paired bootstrap CI lower > 0 (B=10000,
            random.Random(20261112), percentile sorted[int(round(q*(B-1)))])
            AND G2 seven-world band sum >= ref band sum - 1/10 (Fraction).
            Writes results/enum1026_verdict.json with the pre-registered
            verdict word.

Run: .venv/Scripts/python.exe scripts/enum1026_judge.py --stage1
     .venv/Scripts/python.exe scripts/enum1026_judge.py --stage2
"""
import sys, json, argparse, random
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.enum1026_grid import build, REF

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
AXES = {"fp": "frontier_pick", "mp": "marginal_pricing", "pl": "plan",
        "sc": "sweep_cutoff", "ds": "deep_sweep"}


import re as _re
_ARM_RE = _re.compile(r"^fp(?P<pick>.+)_(?P<mp>mp[01])_(?P<pl>pl[01])_"
                      r"(?P<sc>sc\d\d)_(?P<ds>ds[01])$")


def parse_axis(name):
    m = _ARM_RE.match(name)
    assert m, name
    return {"frontier_pick": m.group("pick"),
            "marginal_pricing": m.group("mp") == "mp1",
            "plan": m.group("pl") == "pl1",
            "sweep_cutoff": int(m.group("sc")[2:]) / 100,
            "deep_sweep": m.group("ds") == "ds1"}


def frac_str(x):
    f = Fraction(x).limit_denominator(10 ** 6)
    return f"{f.numerator}/{f.denominator}" if f.denominator != 1 else str(f.numerator)


def stage1():
    d = json.loads((ROOT / "results/enum1026_stage1.json").read_text(encoding="utf-8"))
    ref_surv = {r["seed"]: r["surv"] for r in d["per_life"] if r["arm"] == REF}
    assert len(ref_surv) == 240, len(ref_surv)
    ref_s = sum(ref_surv.values())
    per_arm = {}
    survivors = []
    for a in sorted(d["per_arm"]):
        if a == REF:
            continue
        arm_surv = {r["seed"]: r["surv"] for r in d["per_life"] if r["arm"] == a}
        assert len(arm_surv) == 240, (a, len(arm_surv))
        up = sum(1 for s in arm_surv if arm_surv[s] == 1 and ref_surv[s] == 0)
        down = sum(1 for s in arm_surv if arm_surv[s] == 0 and ref_surv[s] == 1)
        diff = d["per_arm"][a]["surv"] - ref_s
        gate = Fraction(diff, 240) >= Fraction(5, 100)
        per_arm[a] = {
            "surv": d["per_arm"][a]["surv"], "ref_surv": ref_s, "diff": diff,
            "diff_rate_float": diff / 240,
            "diff_rate_frac": f"{diff}/240",
            "paired_up": up, "paired_down": down,
            "gate_float": diff / 240 >= 0.05,
            "gate_frac": gate,
            "survivor": bool(gate),
        }
        if gate:
            survivors.append(a)
    survivors.sort(key=lambda a: (-per_arm[a]["diff"], a))
    sc_dose = {}
    for a in per_arm:
        ax = parse_axis(a)
        if ax["sweep_cutoff"] == 0.65:
            twin = a.replace("sc65", "sc95")
            sc_dose[a] = {"moves_explore_sc65":
                          sum(r["moves_explore"] for r in d["per_life"]
                              if r["arm"] == a) / 240,
                          "moves_explore_sc95":
                          sum(r["moves_explore"] for r in d["per_life"]
                              if r["arm"] == twin) / 240}
    dose_any = any(abs(v["moves_explore_sc65"] - v["moves_explore_sc95"]) > 1e-9
                   for v in sc_dose.values())
    out = {"doc": "docs/1026", "mode": "stage1_judgement",
           "ref_arm": REF, "ref_surv": ref_s, "n_seeds": 240,
           "gate_frac_threshold": "5/100", "n_survivors": len(survivors),
           "survivors": survivors, "per_arm": per_arm,
           "sweep_cutoff_dose": {"any_arm_differs": dose_any, "pairs": sc_dose},
           "declarations": [
               "stage1 is exploratory (256 arms vs reference, no correction)",
               "survivor status alone establishes nothing (docs/1026 section 6.3)",
           ]}
    (ROOT / "results/enum1026_stage1_judgement.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print("ref_surv:", ref_s, "| survivors:", len(survivors))
    for a in survivors[:20]:
        print("  SURV", a, per_arm[a]["diff"], "+", per_arm[a]["paired_up"],
              "-", per_arm[a]["paired_down"])
    print("sc dose any differs:", dose_any)
    # top-15 table for docs
    top = sorted(per_arm.items(), key=lambda kv: -kv[1]["diff"])[:15]
    for a, v in top:
        print(f"  top {a} diff={v['diff']} rate={v['diff_rate_float']:.4f}")
    return 0


def marginal():
    d = json.loads((ROOT / "results/enum1026_stage1.json").read_text(encoding="utf-8"))
    ref_surv = {r["seed"]: r["surv"] for r in d["per_life"] if r["arm"] == REF}
    ref_s = sum(ref_surv.values())
    diffs = {}
    for a in d["per_arm"]:
        arm_surv = sum(r["surv"] for r in d["per_life"] if r["arm"] == a)
        diffs[a] = arm_surv - ref_s
    marg = {}
    for axis in AXES.values():
        vals = {}
        for a, dv in diffs.items():
            vals.setdefault(str(parse_axis(a)[axis]), []).append(dv)
        marg[axis] = {v: {"n_arms": len(xs), "mean_diff": sum(xs) / len(xs),
                          "min": min(xs), "max": max(xs)}
                      for v, xs in sorted(vals.items())}
    # strongest two-axis interaction cells vs additivity (descriptive)
    inter = []
    for a1 in AXES.values():
        for a2 in AXES.values():
            if a1 >= a2:
                continue
            cells = {}
            for a, dv in diffs.items():
                ax = parse_axis(a)
                cells.setdefault((str(ax[a1]), str(ax[a2])), []).append(dv)
            means = {k: sum(v) / len(v) for k, v in cells.items()}
            worst = max(means.items(), key=lambda kv: kv[1])
            marg_by1 = marg[a1]
            marg_by2 = marg[a2]
            inter.append({
                "axis_pair": [a1, a2], "best_cell": list(worst[0]),
                "cell_mean_diff": worst[1], "n_arms_in_cell": len(cells[worst[0]]),
            })
    inter.sort(key=lambda x: -x["cell_mean_diff"])
    out = {"doc": "docs/1026", "mode": "stage1_marginal_slice",
           "ref_arm": REF, "ref_surv": ref_s,
           "marginal": marg,
           "deep_sweep_mean_delta": (marg["deep_sweep"]["True"]["mean_diff"]
                                     - marg["deep_sweep"]["False"]["mean_diff"]),
           "axis_pair_top": inter[:8],
           "declarations": ["descriptive slice, no test, no claim"]}
    (ROOT / "results/enum1026_stage1_marginal.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    for axis, m in marg.items():
        print(axis, {k: round(v["mean_diff"], 2) for k, v in m.items()})
    print("top axis-pair cells:")
    for x in inter[:5]:
        print("  ", x["axis_pair"], x["best_cell"], round(x["cell_mean_diff"], 2))
    return 0


def paired_bootstrap(diffs_per_seed, n, b=10000, seed=20261112):
    rng = random.Random(seed)
    stats = []
    for _ in range(b):
        s = 0
        for _ in range(n):
            s += diffs_per_seed[rng.randrange(n)]
        stats.append(Fraction(s, n))
    stats.sort()
    lo = stats[int(round(0.025 * (b - 1)))]
    hi = stats[int(round(0.975 * (b - 1)))]
    return lo, hi


def stage2():
    d = json.loads((ROOT / "results/enum1026_stage2.json").read_text(encoding="utf-8"))
    j1 = json.loads((ROOT / "results/enum1026_stage1_judgement.json")
                    .read_text(encoding="utf-8"))
    survivors = j1["survivors"]
    assert survivors, "no survivors recorded; run --stage1 first"
    rows = d["per_life"]
    ref = REF
    results = {}
    confirmed = []
    for a in survivors:
        if a not in d["arms"]:
            results[a] = {"error": "missing_in_stage2"}
            continue
        # G1: p_body paired diff
        bp = {(r["seed"]): r["surv"] for r in rows
              if r["arm"] == a and r["cond"] == "p_body"}
        rp = {(r["seed"]): r["surv"] for r in rows
              if r["arm"] == ref and r["cond"] == "p_body"}
        assert set(bp) == set(rp) and len(bp) == 80, (a, len(bp), len(rp))
        seeds = sorted(bp)
        diffs = [bp[s] - rp[s] for s in seeds]
        up = sum(1 for x in diffs if x == 1)
        down = sum(1 for x in diffs if x == -1)
        point = Fraction(sum(diffs), 80)
        # McNemar exact two-tailed (docs/1019/1023 formula), as Fraction
        m = up + down
        tail = sum(_comb(m, k) for k in range(0, min(up, down) + 1)) / (2 ** m)
        mc = min(Fraction(1), 2 * tail)
        lo, hi = paired_bootstrap(diffs, 80)
        g1 = bool(lo > 0)
        # G2: seven-world band sum
        def band_sum(arm):
            tot = 0
            for c in CONDS:
                rs = [r for r in rows if r["arm"] == arm and r["cond"] == c]
                assert len(rs) == 80, (arm, c, len(rs))
                tot += sum(r["surv"] for r in rs)
            return Fraction(tot, 80)
        sa, sr = band_sum(a), band_sum(ref)
        g2 = bool(sa >= sr - Fraction(1, 10))
        results[a] = {
            "p_body": {"diff_frac": frac_str(point), "diff_float": float(point),
                       "paired_up": up, "paired_down": down,
                       "mcnemar_two_tail_p_frac": frac_str(mc),
                       "mcnemar_two_tail_p_float": float(mc),
                       "ci95_low_frac": frac_str(lo), "ci95_high_frac": frac_str(hi),
                       "ci95_low_float": float(lo), "ci95_high_float": float(hi),
                       "g1": g1},
            "band_sum": {"survivor_frac": frac_str(sa),
                         "survivor_float": float(sa),
                         "ref_frac": frac_str(sr), "ref_float": float(sr),
                         "margin_frac": frac_str(sa - sr),
                         "floor_frac": frac_str(sr - Fraction(1, 10)),
                         "g2": g2},
            "per_cond": {c: {"survivor": d["per_arm_cond"][a][c]["surv"],
                             "ref": d["per_arm_cond"][ref][c]["surv"]}
                         for c in CONDS},
            "confirmed": bool(g1 and g2),
        }
        if g1 and g2:
            confirmed.append(a)
    word = ("survivor_confirmed_independent_band" if confirmed
            else "survivor_failed_confirmation")
    out = {"doc": "docs/1026", "mode": "stage2_verdict",
           "verdict": word,
           "survivors_stage1": survivors,
           "confirmed": confirmed,
           "per_survivor": results,
           "declarations": [
               "G1/G2 as pre-registered in docs/1026 section 6.2",
               "confirmation is on the +4300000 independent band remainder",
               "confirmed does NOT mean adopted (hard rule 1, owner decides)",
           ]}
    (ROOT / "results/enum1026_verdict.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print("VERDICT:", word, "| confirmed:", confirmed)
    for a, r in results.items():
        if "error" in r:
            print("  ", a, r); continue
        pb = r["p_body"]
        print(f"  {a}: diff={pb['diff_frac']} CI=[{pb['ci95_low_frac']},"
              f"{pb['ci95_high_frac']}] G1={pb['g1']} "
              f"band={r['band_sum']['survivor_frac']} vs ref="
              f"{r['band_sum']['ref_frac']} G2={r['band_sum']['g2']}")
    return 0


def _comb(n, k):
    from math import comb
    return comb(n, k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage1", action="store_true")
    ap.add_argument("--marginal", action="store_true")
    ap.add_argument("--stage2", action="store_true")
    args = ap.parse_args()
    if args.stage1:
        return stage1()
    if args.marginal:
        return marginal()
    if args.stage2:
        return stage2()
    print("pass --stage1 / --marginal / --stage2")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
