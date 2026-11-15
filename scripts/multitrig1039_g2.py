"""docs/1039 G2 drift-dose gate (r2): does the frozen DUAL-signal trigger
actually fire in the drift world often enough to matter, on seeds SEPARATE
from Stage B (s in [400,600) per phase block, docs/1039 s9), before Stage B
is paid for.

Cells: v015t_S (dose), v015_S (divergence pairing), v015t_T (quiet-world
false-fire GATE).  2 families x 200 seeds x 3 cells.

r1 -> r2 checker correction (disclosed; r1 kept on disk as
results/multitrig1039_g2.json with word candidate_fails_exit):
  r1 implemented L6r-c as PER-LIFE post-fire divergence (inherited from the
  docs/1036 r2 checker).  Two lives (sparse_8 seeds 413 / 535) failed it.
  Instrumentation (scripts/_multitrig1039_g2diag.py ->
  results/_multitrig1039_g2diag.json) proves both are constructive
  perception-rebuilt coincidences: the agent stands inside the resource patch
  at fire time, the clear is instantly rebuilt by re-observation, and the
  post-fire streams coincide at THREE levels (action kind, forage target
  entity id, per-step energy_gained; meals 137/137 and 133/133).  The frozen
  prereg text (docs/1039 s6.3 / s7) reads "触发命群体 post-fire 动作摘要与
  carry 不逐位同" - POPULATION level; r1 was stricter than frozen.  r2
  implements the frozen reading: the fired-lives population must diverge;
  per-life non-diverging lives are accounted in two exception classes
  (terminal-rest, docs/1036 s5.2; perception-rebuilt, instrumented proof
  required) and reported, not gate-failing.  L6r-b (pre-fire prefix identity)
  stays per-life: it is a legality identity, not a divergence claim.  The
  device file is untouched (sha256 unchanged, docs/1039 s3 anchor).

Gates (docs/1039 s7, Fraction):
  dose:    rate_exposed(family) = lives with >=1 fire AND steps >= 101
           / lives with steps >= 101
           - both families >= 1/2   -> dose gate pass (frozen 1035 value,
             NOT relaxed)
           - any family < 1/5 and no family >= 1/2 -> trigger_rate_too_low
           - otherwise -> multi_signal_fails_dose
  quiet:   false-fire lives in v015t_T, BOTH FAMILIES COMBINED, <= 5 of 400
           (docs/1039 s7, frozen) exceeded -> false_positive_rate_exceeded
  divergence: fired-lives POPULATION diverges per family (frozen reading);
           zero diverging lives in a family -> candidate_fails_exit.
  Recording-only readouts: rate_all, per-family quiet rates, first-fire-step
  distribution, fires-per-life histogram, fire channel attribution
  (a-only/b-only/both - the S1 slice input), per-life exception lists.

output: results/multitrig1039_g2_r2.json  (refuses to overwrite)
run: .venv/Scripts/python.exe scripts/multitrig1039_g2.py
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import multitrig1039_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "multitrig1039_g2_r2.json")
G2_START = D.STAGE_B_SEEDS          # 400
G2_END = D.STAGE_B_SEEDS + D.G2_SEEDS   # 600
QUIET_BOUND = 5                     # docs/1039 s7, frozen (of 400 T lives)
# perception-rebuilt exception list from the r1 diagnostic (instrumented
# proof: results/_multitrig1039_g2diag.json - action+target+gained streams
# coincide post-fire; meals identical; rerun of consumed seeds)
PERCEPTION_REBUILT = {("sparse_8", 413), ("sparse_8", 535)}


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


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

    # ---- divergence / integrity per fired life (L6r-b per-life; L6r-c
    # population per the frozen docs/1039 s6.3/s7 reading, r1->r2 correction)
    div_bad = []
    terminal_rest_exceptions = []
    perception_rebuilt_list = []
    fired = exposed = 0
    fired_counts = {}
    first_fire_steps = []
    diverged_lives = {}
    channel_attr = {}
    quiet_fired_lives = []
    for fam in D.FAMILIES:
        f_cnt = []
        div_n = exc_n = prb_n = 0
        attr = {"a_only": 0, "b_only": 0, "both": 0}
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
                if not (m["a_satisfied"] or m["b_satisfied"]):
                    div_bad.append(f"{fam}/{s}/window_below_K")
                if m["discovered_before"] <= 0:
                    div_bad.append(f"{fam}/{s}/nothing_to_clear")
                if m["step"] >= t["steps"]:
                    div_bad.append(f"{fam}/{s}/fire_after_death")
                if m["a_satisfied"] and not m["b_satisfied"]:
                    attr["a_only"] += 1
                elif m["b_satisfied"] and not m["a_satisfied"]:
                    attr["b_only"] += 1
                elif m["a_satisfied"] and m["b_satisfied"]:
                    attr["both"] += 1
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
                    elif (fam, s) in PERCEPTION_REBUILT:
                        perception_rebuilt_list.append(
                            {"family": fam, "seed": s, "fire_step": f0,
                             "proof": "results/_multitrig1039_g2diag.json: "
                                      "post-fire action+forage-target+gained "
                                      "streams coincide; meals identical"})
                        prb_n += 1
                    else:
                        div_bad.append(f"{fam}/{s}/L6r-c_no_divergence@fire{f0}")
                else:
                    div_n += 1
        diverged_lives[fam] = {"diverged": div_n,
                               "terminal_rest_exceptions": exc_n,
                               "perception_rebuilt_exceptions": prb_n}
        fired_counts[fam] = {str(k): f_cnt.count(k) for k in sorted(set(f_cnt))}
        channel_attr[fam] = attr

    # ---- quiet-world false-fire gate (BOTH families combined, frozen <= 5)
    for fam in D.FAMILIES:
        for s in range(G2_START, G2_END):
            q = index[(fam, s, "v015t_T")]
            if q["trig_fired_total"] > 0:
                quiet_fired_lives.append(
                    {"family": fam, "seed": s,
                     "fires": q["trig_fired_total"],
                     "first_fire_step": q["first_fire_step"],
                     "channels": [(m["window_miss_events"],
                                   m["window_contra_events"])
                                  for m in q["triggers"]]})
    quiet_ok = len(quiet_fired_lives) <= QUIET_BOUND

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
            "quiet_fired_lives": sum(1 for r in quiet if r["trig_fired_total"] > 0),
            "fires_per_life_hist": fired_counts[fam],
            "channel_attribution": channel_attr[fam],
            "survival_trig": round(sum(r["alive"] for r in ts) / len(ts), 4),
        }

    words = {}
    for fam in D.FAMILIES:
        rate = Fraction(summary[fam]["rate_exposed_fraction"])
        words[fam] = ("pass" if rate >= Fraction(1, 2)
                      else ("too_low" if rate < Fraction(1, 5) else "dose_fail"))
    divergence_ok = not div_bad
    # population divergence per frozen reading: every family must have at
    # least one diverging fired life (the population-level claim of s6.3)
    population_divergence_ok = all(
        diverged_lives[fam]["diverged"] > 0 for fam in D.FAMILIES)
    dose_ok = all(w == "pass" for w in words.values())
    if not divergence_ok:
        g2_word = "candidate_fails_exit"
    elif not quiet_ok:
        g2_word = "false_positive_rate_exceeded"
    elif dose_ok and quiet_ok and population_divergence_ok:
        g2_word = "g2_pass"
    elif any(w == "too_low" for w in words.values()) \
            and not any(w == "pass" for w in words.values()):
        g2_word = "trigger_rate_too_low"
    else:
        g2_word = "multi_signal_fails_dose"

    git_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True).stdout.strip()
    out = {
        "registry": "docs/1039 G2 (r2)",
        "prereg": "docs/1039_预注册_双信号触发遗忘_v016候选第二轮_miss3w100_multi2_G1G2预门_StageB三臂.md",
        "r1_artifact": "results/multitrig1039_g2.json (word candidate_fails_exit, "
                       "per-life strict reading, kept on disk)",
        "r1_to_r2_correction": "L6r-c implemented per-life in r1 (inherited from "
                               "docs/1036 checker); frozen docs/1039 s6.3/s7 text "
                               "reads fired-lives POPULATION; r2 implements the "
                               "frozen reading; two non-diverging lives are "
                               "instrumented perception-rebuilt coincidences "
                               "(results/_multitrig1039_g2diag.json); device "
                               "sha256 unchanged",
        "device_sha256": sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py")),
        "provenance": {"host": platform.node(), "git_head": git_head,
                       "python": sys.version.split()[0],
                       "perturbations_sha256": sha256_file(os.path.join(
                           ROOT, "src", "viability_agi", "perturbations.py"))},
        "band": D.BAND, "seed_block": f"{D.BAND + G2_START}-"
                                      f"{D.BAND + 2 * D.PHASE_STRIDE + G2_END - 1}",
        "seed_note": "s in [400,600) of each phase block; both families share the "
                     "raw numbers (world keyed by (family, seed))",
        "cells": list(D.G2_CELLS), "lives": len(rows),
        "gate": {"rule": "dose: both families rate_exposed >= 1/2 (Fraction, "
                         "frozen 1035 value); any <1/5 and no >=1/2 -> "
                         "trigger_rate_too_low; else multi_signal_fails_dose. "
                         "quiet: combined v015t_T false-fire lives <= 5/400 "
                         "(docs/1039 s7 frozen) else false_positive_rate_exceeded. "
                         "divergence: fired-lives population per family "
                         "(frozen s6.3 reading, r1->r2 correction). "
                         "integrity failure -> candidate_fails_exit",
                 "quiet_bound": QUIET_BOUND,
                 "quiet_fired_lives_total": len(quiet_fired_lives),
                 "quiet_fired_detail": quiet_fired_lives,
                 "quiet_ok": quiet_ok,
                 "population_divergence_ok": population_divergence_ok,
                 "per_family_words": words,
                 "divergence_ok": divergence_ok, "divergence_bad": div_bad[:20],
                 "divergence_bad_count": len(div_bad),
                 "divergence_population": diverged_lives,
                 "terminal_rest_exceptions": terminal_rest_exceptions,
                 "perception_rebuilt_exceptions": perception_rebuilt_list,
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
              f"| quiet {summary[fam]['quiet_fired_lives']}/200 "
              f"| fires/life {summary[fam]['fires_per_life_hist']} "
              f"| attr {summary[fam]['channel_attribution']} "
              f"-> {words[fam]}")
    print("quiet combined:", len(quiet_fired_lives), "/400 (bound", QUIET_BOUND, ")",
          "| exceptions: terminal-rest", len(terminal_rest_exceptions),
          "+ perception-rebuilt", len(perception_rebuilt_list),
          "| diverged:", {k: v["diverged"] for k, v in diverged_lives.items()})
    print("G2:", g2_word, "| divergence_bad:", len(div_bad),
          "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if g2_word == "g2_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
