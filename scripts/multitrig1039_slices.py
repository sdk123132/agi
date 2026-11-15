"""docs/1039 S1 mechanism slices (descriptive; no gates):

1. PAIRED dose attribution: on the SAME consumed G2 seeds (s in [400,600) of
   band 2177200 - rerun, zero new consumption), run the A-ONLY trigger
   (docs/1035 device, band=/stride= pointed at this band) against the stored
   dual-trigger rows.  Paired per family: rate_exposed(A-only) vs
   rate_exposed(A|B) and the McNemar-style 2x2 (fire in both / A only /
   B only / neither).  This is "B 补了多少触发率" measured on paired seeds.
2. First-fire channel attribution and lag: distance from the preceding
   switch to the first fire, per family and channel (b-only fires are
   expected right at the boundary - the perceptual channel needs no chase).
3. Triggered-life within-pair deltas (Stage B block): survival wins/losses/
   ties among fired lives vs the same-seed carry, and the meal difference
   from the fire's phase on (D1 slices semantics).
4. Quiet-zone: contradiction events in the Stage B T cells (expected 0).

output: results/multitrig1039_slices.json
run: .venv/Scripts/python.exe scripts/multitrig1039_slices.py
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import multitrig1039_device as D  # noqa: E402
import memtrig1035_device as AONLY  # noqa: E402 (docs/1035 device, untouched)

OUT = os.path.join(ROOT, "results", "multitrig1039_slices.json")
G2_START, G2_END = 400, 600


def _aonly_life(fam: str, s: int, _cell: str) -> dict:
    return AONLY.run_life(fam, s, "v015t_S", band=D.BAND, stride=D.PHASE_STRIDE)


def main() -> int:
    t0 = time.time()
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    g2 = json.load(open(os.path.join(ROOT, "results", "multitrig1039_g2_r2.json"),
                        encoding="utf-8"))
    main_doc = json.load(open(os.path.join(ROOT, "results", "multitrig1039_main.json"),
                              encoding="utf-8"))
    idx_g2 = {(r["family"], r["seed"], r["cell"]): r for r in g2["seed_rows"]}
    idx_main = {(r["family"], r["seed"], r["cell"]): r for r in main_doc["seed_rows"]}

    # ---- 1. paired A-only vs dual dose on the same consumed G2 seeds --------
    tasks = [(fam, s, "v015t_S") for fam in D.FAMILIES
             for s in range(G2_START, G2_END)]
    with Pool(3) as pool:
        aonly_rows = pool.starmap(_aonly_life, tasks, chunksize=8)
    aonly = {(r["family"], r["seed"]): r for r in aonly_rows}
    paired = {}
    for fam in D.FAMILIES:
        both = a_only = b_only = neither = 0
        exp_a = exp_dual = 0
        for s in range(G2_START, G2_END):
            dual = idx_g2[(fam, s, "v015t_S")]
            ao = aonly[(fam, s)]
            exposed = dual["steps"] >= D.STEPS_PER_PHASE + 1
            f_dual = dual["trig_fired_total"] > 0
            f_a = ao["trig_fired_total"] > 0
            if exposed:
                exp_dual += 1
                exp_a += 1  # same denominator (same lives, same steps)
                if f_dual and f_a:
                    both += 1
                elif f_dual:
                    b_only += 1
                elif f_a:
                    a_only += 1
                else:
                    neither += 1
        rate_a = Fraction(a_only + both, exp_a)
        rate_dual = Fraction(b_only + both, exp_dual)
        paired[fam] = {
            "n_exposed": exp_dual,
            "fire_both": both, "fire_a_only": a_only,
            "fire_dual_only": b_only, "neither": neither,
            "rate_exposed_a_only_fraction": str(rate_a),
            "rate_exposed_a_only_float": round(float(rate_a), 4),
            "rate_exposed_dual_fraction": str(rate_dual),
            "rate_exposed_dual_float": round(float(rate_dual), 4),
            "delta_fraction": str(rate_dual - rate_a),
            "delta_float": round(float(rate_dual - rate_a), 4),
        }

    # ---- 2. first-fire channel + lag (G2 + Stage B blocks) ------------------
    lag = {}
    for fam in D.FAMILIES:
        lags = {"a_only": [], "b_only": [], "both": []}
        for block, idx in (("g2", idx_g2), ("stageB", idx_main)):
            for (f, s, cell), r in idx.items():
                if f != fam or cell != "v015t_S":
                    continue
                if r["protocol"] != "S" or r["trig_fired_total"] == 0:
                    continue
                f0 = r["first_fire_step"]
                m0 = r["triggers"][0]
                ch = ("both" if (m0["a_satisfied"] and m0["b_satisfied"])
                      else "a_only" if m0["a_satisfied"] else "b_only")
                prev_switch = (f0 // D.STEPS_PER_PHASE) * D.STEPS_PER_PHASE
                lags[ch].append(f0 - prev_switch)
        lag[fam] = {k: {"n": len(v),
                        "median": statistics.median(v) if v else None,
                        "mean": round(sum(v) / len(v), 4) if v else None}
                    for k, v in lags.items()}

    # ---- 3. triggered-life within-pair deltas (Stage B) ---------------------
    within = {}
    for fam in D.FAMILIES:
        wins = losses = ties = 0
        meal_diffs = []
        for s in range(D.STAGE_B_SEEDS):
            t = idx_main[(fam, s, "v015t_S")]
            c = idx_main[(fam, s, "v015_S")]
            if t["trig_fired_total"] == 0:
                continue
            d = int(bool(t["alive"])) - int(bool(c["alive"]))
            wins += d > 0
            losses += d < 0
            ties += d == 0
            f0 = t["first_fire_step"]
            ph = f0 // D.STEPS_PER_PHASE
            tm = sum(t["meals_per_phase"][ph:])
            cm = sum(c["meals_per_phase"][ph:])
            meal_diffs.append(tm - cm)
        within[fam] = {
            "fired_lives": wins + losses + ties,
            "surv_wins": wins, "surv_losses": losses, "surv_ties": ties,
            "meal_diff_from_fire_phase_mean": round(
                sum(meal_diffs) / len(meal_diffs), 4) if meal_diffs else None,
        }

    # ---- 4. quiet-zone contradiction events (Stage B T cells) ---------------
    quiet = {}
    for fam in D.FAMILIES:
        fires = 0
        contra_any = 0
        lives = 0
        for s in range(D.STAGE_B_SEEDS):
            r = idx_main[(fam, s, "v015t_T")]
            lives += 1
            fires += r["trig_fired_total"]
            for m in r.get("triggers", []):
                contra_any += m["window_contra_events"]
        quiet[fam] = {"lives": lives, "fires_total": fires,
                      "contra_events_in_fires": contra_any}

    # ---- fire ledger stats (G2 block): window counts at fire ----------------
    ledger = {}
    for fam in D.FAMILIES:
        a_at_fire, b_at_fire = [], []
        for s in range(G2_START, G2_END):
            for m in idx_g2[(fam, s, "v015t_S")]["triggers"]:
                a_at_fire.append(m["window_miss_events"])
                b_at_fire.append(m["window_contra_events"])
        ledger[fam] = {
            "fires": len(a_at_fire),
            "a_count_at_fire_hist": {str(k): a_at_fire.count(k)
                                     for k in sorted(set(a_at_fire))},
            "b_count_at_fire_hist": {str(k): b_at_fire.count(k)
                                     for k in sorted(set(b_at_fire))},
            "a_mean": round(sum(a_at_fire) / len(a_at_fire), 4) if a_at_fire else None,
            "b_mean": round(sum(b_at_fire) / len(b_at_fire), 4) if b_at_fire else None,
        }

    out = {
        "registry": "docs/1039 S1 slices (descriptive, no gates)",
        "paired_a_only_vs_dual": {
            "note": "A-only = docs/1035 device (miss3_w100) rerun on THIS band's "
                    "consumed G2 seeds (band=2177200 passed explicitly); dual = "
                    "stored g2 r2 rows; same seeds, same lives denominator",
            **{f: paired[f] for f in D.FAMILIES},
        },
        "first_fire_channel_and_lag": lag,
        "triggered_within_pair_stageB": within,
        "quiet_zone_stageB": quiet,
        "fire_ledger_g2": ledger,
        "seconds": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in D.FAMILIES:
        p = paired[fam]
        print(f"[{fam}] paired dose on same seeds: A-only {p['rate_exposed_a_only_fraction']}"
              f" vs dual {p['rate_exposed_dual_fraction']} (delta {p['delta_fraction']})"
              f" | 2x2 both/a-only/dual-only/neither {p['fire_both']}/{p['fire_a_only']}"
              f"/{p['fire_dual_only']}/{p['neither']}")
        print(f"        lag medians {lag[fam]}")
        print(f"        within-pair {within[fam]}")
        print(f"        quiet {quiet[fam]} | ledger {ledger[fam]['a_count_at_fire_hist']}"
              f" / {ledger[fam]['b_count_at_fire_hist']}")
    print("saved ->", os.path.relpath(OUT, ROOT), "| %.1fs" % out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
