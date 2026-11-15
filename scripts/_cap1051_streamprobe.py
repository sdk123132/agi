"""docs/1051 offline probe of the meal-arrival stream (no worlds run).

Reads results/cap1051_g2instrument.json (per-step streams already persisted by
an instrumented BIT-EXACT reproduction of registered arb1045 band3 seeds) and
the archived rows, and asks three questions that decide whether a rate detector
is worth pre-registering at all:

Q1 ALIGNMENT  does len(stream) == archived steps, and does the stream's meal
              count reproduce archived meals_per_phase exactly?  A stream that
              fails this is not evidence (docs/848-850 apparatus-first rule).
Q2 SIGNAL     is the phase-1 -> phase-2 meal-arrival rate drop in G2 real at the
              per-step level, and is it visible BEFORE the life dies?
Q3 CONFOUND   does the meal rate decline WITHIN a single quiet phase too?  If
              resources deplete, a falling rate is the null, not the change,
              and any CUSUM on it must be calibrated against that trend.

worlds_run = 0.
"""
from __future__ import annotations

import json
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INST = os.path.join(ROOT, "results", "cap1051_g2instrument.json")
MAIN = os.path.join(ROOT, "results", "arb1045_main.json")
OUT = os.path.join(ROOT, "results", "cap1051_streamprobe.json")
SPP = 100
PHASES = 3


def rate(stream, lo, hi):
    seg = stream[lo:hi]
    return (sum(c == "1" for c in seg) / len(seg)) if seg else None


def run():
    inst = json.load(open(INST, encoding="utf-8"))
    main = json.load(open(MAIN, encoding="utf-8"))
    arch = {(r["cell"], r.get("global_s", r["seed"])): r
            for r in main["seed_rows"] if r["family"] == "sparse_8"}

    recs = inst["per_life"]
    bad_align, bad_meals = [], []
    per = []
    for r in recs:
        gs = r["global_s"]
        a = arch[("v015t_S", gs)]
        ms, ks = r["meal_stream"], r["kind_stream"]
        if len(ms) != a["steps"] or len(ks) != a["steps"]:
            bad_align.append({"global_s": gs, "stream_len": len(ms),
                              "archived_steps": a["steps"]})
        seg_meals = [sum(c == "1" for c in ms[p * SPP:(p + 1) * SPP])
                     for p in range(PHASES)]
        # archived meals_per_phase counts only phases the life reached
        cmp_n = min(len(a["meals_per_phase"]), PHASES)
        if seg_meals[:cmp_n] != list(a["meals_per_phase"])[:cmp_n]:
            bad_meals.append({"global_s": gs, "stream": seg_meals,
                              "archived": a["meals_per_phase"]})
        per.append({
            "global_s": gs, "group": r["group"], "steps": a["steps"],
            "alive": a["alive"], "death_step": a["death_step"],
            "stream_meals_per_phase": seg_meals,
            "rate_p0": rate(ms, 0, SPP),
            "rate_p1": rate(ms, SPP, 2 * SPP),
            "rate_p2": rate(ms, 2 * SPP, 3 * SPP),
            # within-phase trend: first half vs second half of phase 0
            "rate_p0_first50": rate(ms, 0, 50),
            "rate_p0_last50": rate(ms, 50, SPP),
            "rate_p1_first50": rate(ms, SPP, SPP + 50),
            "rate_p1_last50": rate(ms, SPP + 50, 2 * SPP),
            # how much of phase 1 the life actually lived
            "n_steps_p1": max(0, min(a["steps"], 2 * SPP) - SPP),
        })

    def agg(group):
        rs = [x for x in per if x["group"] == group]
        n = len(rs)
        if not n:
            return {}

        def m(k, subset=None):
            src = subset if subset is not None else rs
            vals = [x[k] for x in src if x[k] is not None]
            return round(sum(vals) / len(vals), 4) if vals else None

        # rate on the steps actually lived, not on padded zeros
        def pooled(lo, hi):
            tot = eaten = 0
            for x in rs:
                a = arch[("v015t_S", x["global_s"])]
                s = a["steps"]
                if s <= lo:
                    continue
                seg = next(y for y in recs
                           if y["global_s"] == x["global_s"])["meal_stream"]
                seg = seg[lo:min(hi, s)]
                tot += len(seg)
                eaten += sum(c == "1" for c in seg)
            return round(eaten / tot, 4) if tot else None

        return {
            "n": n,
            "n_alive300": sum(1 for x in rs if x["alive"]),
            "mean_steps": round(sum(x["steps"] for x in rs) / n, 2),
            "mean_rate_p0": m("rate_p0"),
            "mean_rate_p1": m("rate_p1"),
            "mean_rate_p2": m("rate_p2"),
            "pooled_rate_p0": pooled(0, SPP),
            "pooled_rate_p1": pooled(SPP, 2 * SPP),
            "pooled_rate_p2": pooled(2 * SPP, 3 * SPP),
            "mean_rate_p0_first50": m("rate_p0_first50"),
            "mean_rate_p0_last50": m("rate_p0_last50"),
            "mean_rate_p1_first50": m("rate_p1_first50"),
            "mean_rate_p1_last50": m("rate_p1_last50"),
            "mean_drop_p0_to_p1": (
                round(m("rate_p0") - m("rate_p1"), 4)
                if m("rate_p0") is not None and m("rate_p1") is not None
                else None),
            "n_rate_p1_below_p0": sum(
                1 for x in rs if x["rate_p1"] is not None
                and x["rate_p0"] is not None and x["rate_p1"] < x["rate_p0"]),
            "n_rate_p0_last50_below_first50": sum(
                1 for x in rs if x["rate_p0_last50"] < x["rate_p0_first50"]),
            "death_hist": dict(sorted(Counter(
                (x["death_step"] // 50) * 50 if x["death_step"] else "alive"
                for x in rs).items(), key=lambda kv: str(kv[0]))),
        }

    res = {
        "doc": "docs/1051 offline meal-stream probe (worlds_run=0)",
        "source": "results/cap1051_g2instrument.json (bit-exact reproduction)",
        "worlds_run": 0,
        "alignment": {
            "n_checked": len(per),
            "n_len_mismatch": len(bad_align),
            "n_meals_mismatch": len(bad_meals),
            "len_mismatches": bad_align[:10],
            "meals_mismatches": bad_meals[:10],
            "PASS": not bad_align and not bad_meals,
        },
        "G2_never_fired": agg("G2"),
        "G1_fired": agg("G1"),
        "per_life": per,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)

    al = res["alignment"]
    print(f"Q1 ALIGNMENT: {al['n_checked']} lives | len mismatch "
          f"{al['n_len_mismatch']} | meals mismatch {al['n_meals_mismatch']} "
          f"| {'PASS' if al['PASS'] else 'FAIL'}")
    if not al["PASS"]:
        print("  ", al["len_mismatches"][:3], al["meals_mismatches"][:3])
    for g in ("G2_never_fired", "G1_fired"):
        a = res[g]
        if not a:
            continue
        print(f"\n=== {g} n={a['n']} (alive300={a['n_alive300']}, "
              f"mean steps {a['mean_steps']}) ===")
        for k in ("pooled_rate_p0", "pooled_rate_p1", "pooled_rate_p2",
                  "mean_rate_p0", "mean_rate_p1", "mean_rate_p2",
                  "mean_drop_p0_to_p1", "n_rate_p1_below_p0",
                  "mean_rate_p0_first50", "mean_rate_p0_last50",
                  "n_rate_p0_last50_below_first50",
                  "mean_rate_p1_first50", "mean_rate_p1_last50"):
            print(f"  {k:34s} {a[k]}")
        print("  death histogram (50-step bins):", a["death_hist"])
    print("\nwrote", os.path.relpath(OUT, ROOT))
    return 0 if al["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(run())