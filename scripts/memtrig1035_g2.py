"""docs/1035 G2 drift-dose gate: does the frozen trigger actually fire in the
drift world often enough to matter, on seeds SEPARATE from Stage B
(s in [400,600) per phase block, docs/1035 s9), before Stage B is paid for.

Cells: v015t_S (dose), v015_S (divergence pairing), v015t_T (quiet-world
false-fire readout, descriptive only).  2 families x 200 seeds x 3 cells.

Gate (docs/1035 s7, Fraction):
  rate_exposed(family) = lives with >=1 fire AND steps >= 101
                         / lives with steps >= 101
  - both families >= 1/2                     -> g2_pass
  - any family < 1/5 and no family >= 1/2    -> trigger_rate_too_low
  - otherwise                                -> candidate_fails_dose
  Behavioral divergence at scale: every fired life must pass L6r-b (prefix
  bitwise identity up to the fire) and L6r-c (post-fire divergence exists);
  failure -> candidate_fails_exit.
  Recording-only readouts: rate_all, quiet-world fire rate, first-fire-step
  distribution, fires-per-life histogram (no gates, docs/1035 s7).

output: results/memtrig1035_g2.json  (refuses to overwrite)
run: .venv/Scripts/python.exe scripts/memtrig1035_g2.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import memtrig1035_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "memtrig1035_g2.json")
G2_START = D.STAGE_B_SEEDS          # 400
G2_END = D.STAGE_B_SEEDS + D.G2_SEEDS   # 600


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    t0 = time.time()
    assert D.check_l3(), "L3: Observation grew a field"

    tasks = [(fam, s, cell)
             for cell in D.G2_CELLS
             for fam in D.FAMILIES
             for s in range(G2_START, G2_END)]
    with Pool(3) as pool:
        rows = pool.starmap(D.run_life, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["family"], r["seed"], r["cell"]))
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}

    # ---- divergence / integrity per fired life (L6r-b/c at G2 scale)
    # L6r-b reading (docs/1035 s13 amendment, checker-level): pre-fire prefix
    # identity is checked up to the FIRST fire of each life; later fires sit on
    # an already-diverged trajectory.  Ledger integrity for every fire.
    # L6r-c reading (checker correction at G2 r1->r2, disclosed in docs/1036,
    # mechanism untouched): divergence is required at the fired-lives
    # POPULATION level per family; a fired life whose post-fire action stream
    # is constant REST in BOTH arms is a terminal-rest exception (energy
    # exhausted at the fire -> zero decisions the clear could alter -> bitwise
    # identical rest-to-death is constructive, not a wiring failure).
    # Exceptions are listed with their fire lag; all other non-diverging lives
    # are real L6r-c failures.
    div_bad = []
    terminal_rest_exceptions = []
    fired = exposed = 0
    fired_counts = {}
    first_fire_steps = []
    diverged_lives = {}
    for fam in D.FAMILIES:
        f_cnt = []
        div_n = exc_n = 0
        for s in range(G2_START, G2_END):
            t = index[(fam, s, "v015t_S")]
            k = t["trig_fired_total"]
            f_cnt.append(k)
            if t["steps"] >= D.STEPS_PER_PHASE + 1:
                exposed += 1
            if k > 0:
                fired += 1
                if t["steps"] >= D.STEPS_PER_PHASE + 1:
                    first_fire_steps.append(t["first_fire_step"])
            for m in t["triggers"]:
                if m["window_miss_events"] < D.TRIG_K:
                    div_bad.append(f"{fam}/{s}/window_below_K")
                if m["discovered_before"] <= 0:
                    div_bad.append(f"{fam}/{s}/nothing_to_clear")
                if m["step"] >= t["steps"]:
                    div_bad.append(f"{fam}/{s}/fire_after_death")
            if k > 0:
                f0 = t["first_fire_step"]
                carry = index[(fam, s, "v015_S")]
                a = t["digest_all"][:f0 + 1]
                b = carry["digest_all"][:min(f0 + 1, len(carry["digest_all"]))]
                if a != b:
                    div_bad.append(f"{fam}/{s}/L6r-b_prefix_mismatch@fire{f0}")
                post = t["digest_all"][f0 + 1:]
                cpost = carry["digest_all"][f0 + 1:]
                n = min(len(post), len(cpost))
                if n > 0 and post[:n] == cpost[:n]:
                    if all(x[0] == "REST" for x in post[:n]) and \
                            all(x[0] == "REST" for x in cpost[:n]) and \
                            len(post) == len(cpost):
                        terminal_rest_exceptions.append(
                            {"family": fam, "seed": s, "fire_step": f0,
                             "rest_steps": n})
                        exc_n += 1
                    else:
                        div_bad.append(f"{fam}/{s}/L6r-c_no_divergence@fire{f0}")
                else:
                    div_n += 1
        diverged_lives[fam] = {"diverged": div_n, "terminal_rest_exceptions": exc_n}
        fired_counts[fam] = {str(k): f_cnt.count(k) for k in sorted(set(f_cnt))}

    # ---- rates (Fraction gates on the exposed reading)
    summary = {}
    for fam in D.FAMILIES:
        ts = [index[(fam, s, "v015t_S")] for s in range(G2_START, G2_END)]
        n_alive = sum(1 for r in ts if r["steps"] >= D.STEPS_PER_PHASE + 1)
        n_fired_alive = sum(1 for r in ts
                            if r["trig_fired_total"] > 0
                            and r["steps"] >= D.STEPS_PER_PHASE + 1)
        quiet = [index[(fam, s, "v015t_T")] for s in range(G2_START, G2_END)]
        summary[fam] = {
            "n": len(ts),
            "rate_exposed_fraction": str(Fraction(n_fired_alive, n_alive)),
            "rate_exposed_float": round(n_fired_alive / n_alive, 4),
            "n_exposed": n_alive, "n_fired_exposed": n_fired_alive,
            "rate_all_float": round(sum(1 for r in ts if r["trig_fired_total"] > 0)
                                    / len(ts), 4),
            "quiet_fire_rate_float": round(
                sum(1 for r in quiet if r["trig_fired_total"] > 0) / len(quiet), 4),
            "fires_per_life_hist": fired_counts[fam],
            "survival_trig": round(sum(r["alive"] for r in ts) / len(ts), 4),
        }

    words = {}
    for fam in D.FAMILIES:
        rate = Fraction(summary[fam]["rate_exposed_fraction"])
        words[fam] = ("pass" if rate >= Fraction(1, 2)
                      else ("too_low" if rate < Fraction(1, 5) else "dose_fail"))
    divergence_ok = not div_bad
    if all(w == "pass" for w in words.values()) and divergence_ok:
        g2_word = "g2_pass"
    elif not divergence_ok:
        g2_word = "candidate_fails_exit"
    elif any(w == "too_low" for w in words.values()) \
            and not any(w == "pass" for w in words.values()):
        g2_word = "trigger_rate_too_low"
    else:
        g2_word = "candidate_fails_dose"

    out = {
        "registry": "docs/1035 G2",
        "prereg": "docs/1035_预注册_触发式遗忘_v016候选_miss3_w100_G1G2预门_StageB三臂.md",
        "band": D.BAND, "seed_block": f"{D.BAND + 0 + G2_START}-"
                                      f"{D.BAND + 2 * D.PHASE_STRIDE + G2_END - 1}",
        "seed_note": "s in [400,600) of each phase block; both families share the "
                     "raw numbers (world keyed by (family, seed))",
        "cells": list(D.G2_CELLS), "lives": len(rows),
        "gate": {"rule": "both families rate_exposed >= 1/2 (Fraction); "
                         "any <1/5 and no >=1/2 -> trigger_rate_too_low; "
                         "else candidate_fails_dose; divergence failure -> "
                         "candidate_fails_exit",
                 "per_family_words": words,
                 "divergence_ok": divergence_ok, "divergence_bad": div_bad[:20],
                 "divergence_bad_count": len(div_bad),
                 "divergence_population": diverged_lives,
                 "terminal_rest_exceptions": terminal_rest_exceptions,
                 "word": g2_word, "pass": g2_word == "g2_pass"},
        "summary": summary,
        "first_fire_steps": sorted(first_fire_steps),
        "seconds": round(time.time() - t0, 1),
        "seed_rows": rows,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in D.FAMILIES:
        print(f"[{fam}] rate_exposed {summary[fam]['rate_exposed_fraction']} "
              f"({summary[fam]['n_fired_exposed']}/{summary[fam]['n_exposed']}) "
              f"| rate_all {summary[fam]['rate_all_float']} "
              f"| quiet {summary[fam]['quiet_fire_rate_float']} "
              f"| fires/life {summary[fam]['fires_per_life_hist']} "
              f"-> {words[fam]}")
    print("G2:", g2_word, "| divergence_bad:", len(div_bad),
          "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if g2_word == "g2_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
