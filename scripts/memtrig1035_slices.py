"""docs/1035 S1 mechanism slices (descriptive only, no gates).

Stage B did NOT run this round (G2 dose gate failed -> docs/1035 s8 priority
-> round verdict candidate_fails_dose), so every slice is computed from the
G2 block (results/memtrig1035_g2.json, s in [400,600) per phase block) and
the G1 smoke (results/memtrig1035_smoke.json, s in [0,20)).  All readings are
descriptive; nothing here reopens a gate.

Slices (docs/1035 task brief S1: 触发命的时机分布 / 迟到的触发损失):
  1. first-fire step distribution per family + lag from the preceding switch
     (lag = fire_step - 100 for fires in phase 1, - 200 for phase 2);
  2. the late-trigger cost, measured where it is honestly measurable: among
     FIRED lives, paired trig-carry differences in survival and in
     post-first-fire meals (the pre-fire window is constructively identical,
     L6r-b, so the whole realized difference is made after the fire);
  3. terminal-rest exceptions (fires at zero energy - the late-trigger limit
     case: nothing left to save);
  4. quiet-world specificity (v015t_T fires);
  5. early fires (fire step <= 100, before any switch);
  6. fires-per-life and window-miss-event ledger stats.

output: results/memtrig1035_slices.json
run: .venv/Scripts/python.exe scripts/memtrig1035_slices.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

G2 = os.path.join(ROOT, "results", "memtrig1035_g2.json")
SMOKE = os.path.join(ROOT, "results", "memtrig1035_smoke.json")
OUT = os.path.join(ROOT, "results", "memtrig1035_slices.json")
FAMILIES = ["sparse_8", "sparse_short6"]


def main() -> int:
    g2 = json.load(open(G2, encoding="utf-8"))
    smoke = json.load(open(SMOKE, encoding="utf-8"))
    rows = g2["seed_rows"]
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}
    s_start = 400

    slices = {}
    for fam in FAMILIES:
        fire_steps, lags = [], []
        fired_alive_diff = []
        fired_meals_post_diff = []
        window_meals_diff = []   # meals in the fire phase AFTER the fire
        early = 0
        for s in range(s_start, s_start + 200):
            t = index[(fam, s, "v015t_S")]
            c = index[(fam, s, "v015_S")]
            if t["trig_fired_total"] == 0:
                continue
            f0 = t["first_fire_step"]
            fire_steps.append(f0)
            if f0 <= 100:
                early += 1
            else:
                lags.append(f0 - (100 if f0 <= 200 else 200))
            if t["alive"] - c["alive"] != 0:
                fired_alive_diff.append(t["alive"] - c["alive"])
            # post-first-fire meals (the phase the fire happened in, plus later
            # phases) - carry is the counterfactual; meals are not per-fire
            # attributable so the unit is the phase tail from the fire's phase
            tp = t["meals_per_phase"]
            cp = c["meals_per_phase"]
            fphase = f0 // 100
            t_tail = sum(tp[fphase:])
            c_tail = sum(cp[fphase:])
            fired_meals_post_diff.append(t_tail - c_tail)
        slices[fam] = {
            "fired_lives": len(fire_steps),
            "early_fires_le_100": early,
            "first_fire_step_hist": dict(sorted(Counter(fire_steps).items())),
            "lag_from_preceding_switch_hist": dict(sorted(Counter(lags).items())),
            "lag_mean": (round(sum(lags) / len(lags), 4) if lags else None),
            "lag_median": (sorted(lags)[len(lags) // 2] if lags else None),
            "fired_lives_alive_diff_trig_minus_carry": {
                "trig_wins": sum(1 for d in fired_alive_diff if d > 0),
                "carry_wins": sum(1 for d in fired_alive_diff if d < 0),
                "tie": sum(1 for d in fired_alive_diff if d == 0)},
            "fired_lives_tail_meals_diff_mean": (
                round(sum(fired_meals_post_diff) / len(fired_meals_post_diff), 4)
                if fired_meals_post_diff else None),
        }

    quiet = [r for r in rows if r["cell"] == "v015t_T"]
    slices["quiet_world"] = {
        "n_lives": len(quiet),
        "fired_lives": sum(1 for r in quiet if r["trig_fired_total"] > 0),
        "fires_total": sum(r["trig_fired_total"] for r in quiet),
    }
    slices["terminal_rest_exceptions"] = g2["gate"]["terminal_rest_exceptions"]
    slices["smoke_crosscheck"] = {
        "fired_lives": smoke["fired_lives"], "fires_total": smoke["fires_total"],
        "seeds_per_family": smoke["seeds_per_family"],
        "pass": smoke["pass"],
    }
    # fires-per-life + window ledger stats
    led = [m for r in rows if r["cell"] == "v015t_S" for m in r["triggers"]]
    slices["fire_ledger"] = {
        "fires_total_g2_block": len(led),
        "window_miss_events_hist": dict(sorted(Counter(
            m["window_miss_events"] for m in led).items())),
        "discovered_before_hist": dict(sorted(Counter(
            m["discovered_before"] for m in led).items())),
        "n_ents_before_mean": round(sum(m["n_ents_before"] for m in led)
                                    / len(led), 4) if led else None,
        "n_frontier_before_mean": round(sum(m["n_frontier_before"] for m in led)
                                        / len(led), 4) if led else None,
    }

    out = {
        "registry": "docs/1035 S1 slices (descriptive; no gates; Stage B not run)",
        "source": {"g2": "results/memtrig1035_g2.json",
                   "smoke": "results/memtrig1035_smoke.json"},
        "slices": slices,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        s = slices[fam]
        print(f"[{fam}] fired {s['fired_lives']} | early {s['early_fires_le_100']} | "
              f"lag mean {s['lag_mean']} median {s['lag_median']} | "
              f"alive diff t-c: +{s['fired_lives_alive_diff_trig_minus_carry']['trig_wins']}"
              f"/-{s['fired_lives_alive_diff_trig_minus_carry']['carry_wins']}"
              f"/={s['fired_lives_alive_diff_trig_minus_carry']['tie']} | "
              f"tail meals diff {s['fired_lives_tail_meals_diff_mean']}")
    print("quiet:", slices["quiet_world"])
    print("fire ledger:", slices["fire_ledger"])
    print("terminal-rest exceptions:", len(slices["terminal_rest_exceptions"]))
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
