"""docs/1045 third-arbitration-band Stage B formal measurement: 6 cells x
2 families x 352 global seeds (two affine segments of the +5200000 band,
docs/1045 s4: segment A band=5200000 stride=326 s in [0,326); segment B
band=5250000 stride=26 local s in [0,26) = global s in [326,352); both
families share raw numbers, worlds keyed by (family, seed); T cells reuse
phase-0 worlds).

The device scripts/multitrig1039_device.py is reused VERBATIM via its
documented band=/stride= layout parameters (docs/1039 s3 anchor; sha256
asserted here - the same anchor blind1043 asserted).  Preregistration
docs/1045 had to be on disk BEFORE this run (hard rule 2); this script
refuses to run otherwise, and requires the C0 product (anchors +
default-branch triple check + oracle faithfulness) to have passed and pytest
exit 0 (passed as --pytest-exit).

There is no G1 smoke / G2 dose gate this round (both gates already passed on
the 1039 band, docs/1040; the device is unchanged); the only gate is the
frozen third-band D_trig criterion, judged in scripts/arb1045_judge.py.

output: results/arb1045_main.json  (refuses to overwrite; reruns go to a
new filename with an _rN suffix, r1 stays on disk, citation is always the
latest suffix - docs/1018-1025 r1->r2 discipline)
usage: .venv/Scripts/python.exe scripts/arb1045_run.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import multitrig1039_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "arb1045_main.json")
C0 = os.path.join(ROOT, "results", "arb1045_c0.json")
PREREG = os.path.join(
    ROOT, "docs",
    "1045_预注册_双信号触发遗忘第三仲裁带_miss3w100_multi2_三带确立判据_捕获率趋势规则.md")
DEVICE_SHA = "d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f"

# ---- frozen two-segment layout (docs/1045 s4, verified against band rows) --
SEG_A = {"name": "A", "band": 5_200_000, "stride": 326, "n": 326}   # 5200000-5200977
SEG_B = {"name": "B", "band": 5_250_000, "stride": 26, "n": 26}     # 5250000-5250077
N_GLOBAL = SEG_A["n"] + SEG_B["n"]                                   # 352
CONSUMED_BLOCKS = ["5200000-5200325", "5200326-5200651", "5200652-5200977",
                   "5250000-5250025", "5250026-5250051", "5250052-5250077"]
SEGMENT_REMAINDER = ["5200978-5200979", "5250078-5250079"]
ANNOT = ("global_s", "segment", "band_used", "stride_used")


def layout_of(global_s: int):
    if global_s < SEG_A["n"]:
        return SEG_A, global_s
    assert global_s < N_GLOBAL
    return SEG_B, global_s - SEG_A["n"]


def worker(task):
    fam, gs, cell = task
    seg, local_s = layout_of(gs)
    row = D.run_life(fam, local_s, cell, band=seg["band"], stride=seg["stride"])
    row["global_s"] = gs
    row["segment"] = seg["name"]
    row["band_used"] = seg["band"]
    row["stride_used"] = seg["stride"]
    return row


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-exit", type=int, default=1)
    args = ap.parse_args()
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    assert os.path.exists(PREREG), \
        "hard rule 2: docs/1045 preregistration must be on disk before any new-band world runs"
    assert sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py")) == DEVICE_SHA, \
        "device drift: multitrig1039_device.py does not match the docs/1039 s3 anchor"
    c0 = json.load(open(C0, encoding="utf-8"))
    assert c0["pass"], "arb1045_c0 did not pass - Stage B must not run"
    assert args.pytest_exit == 0, "pytest exit != 0 - Stage B must not run"

    t0 = time.time()
    assert D.check_l3(), "L3: Observation grew a field"

    # ---- unit-level proof of the clear semantics (P0.10 discovered==0 clause;
    # verbatim blind1043_run.py)
    from viability_agi.perturbations import transfer_world
    _a = D.TriggerAgent(transfer_world(D.FAMILIES[0], D.BAND),
                        memory_reset_trigger=D.TRIGGER_NAME, **D.V015)
    _a.discovered, _a.new_cells_seen = 7, 42
    _a.clear_world_content()
    assert _a.discovered == 0 and _a.new_cells_seen == 0 and not _a.ents

    tasks = [(fam, gs, cell)
             for cell in D.CELLS
             for fam in D.FAMILIES
             for gs in range(N_GLOBAL)]
    with Pool(3) as pool:
        rows = pool.map(worker, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["family"], r["global_s"], r["cell"]))
    print("lives=%d (%.1fs)" % (len(rows), time.time() - t0))

    # ---- L4 determinism: one life per (family, cell), rerun bit-identical
    # with the SAME segment layout parameters (annotation keys stripped)
    l4_bad = []
    for fam in D.FAMILIES:
        for cell in D.CELLS:
            r0 = next(r for r in rows if r["family"] == fam and r["cell"] == cell
                      and r["global_s"] == 0)
            seg, _ = layout_of(0)
            again = D.run_life(fam, 0, cell, band=seg["band"], stride=seg["stride"])
            strip = {k: v for k, v in r0.items() if k not in ANNOT}
            if json.dumps(again, sort_keys=True) != json.dumps(strip, sort_keys=True):
                l4_bad.append(f"{fam}/{cell}")
    l4 = not l4_bad

    # ---- L5: no phase/schedule/seed/gamma/switch key ever reached the agent
    all_info_keys = sorted({k for r in rows for k in r["info_keys"]})
    forbidden_hits = [k for k in all_info_keys
                      for sub in D.FORBIDDEN_INFO_SUBSTRINGS if sub in k.lower()]
    l5 = not forbidden_hits

    # ---- L6r: trigger-vs-carry pairing legality + reset-vs-carry identity
    # (verbatim blind1043_run.py semantics, indexed by global_s)
    index = {(r["family"], r["global_s"], r["cell"]): r for r in rows}
    l6a_pairs = l6a_bad = l6b_bad = 0
    l6c_exceptions = 0
    l6c_nondiv_list = []
    diverged_per_family = {fam: 0 for fam in D.FAMILIES}
    early_fires, exempt = 0, []
    l6_bad_examples = []
    for fam in D.FAMILIES:
        for gs in range(N_GLOBAL):
            t = index[(fam, gs, "v015t_S")]
            c = index[(fam, gs, "v015_S")]
            r_ = index[(fam, gs, "v015r_S")]
            # (L6r-r) reset arm digest100 == carry (constructive pre-switch identity)
            n = min(len(r_["digest100"]), len(c["digest100"]), D.STEPS_PER_PHASE)
            if r_["digest100"][:n] != c["digest100"][:n]:
                l6a_bad += 1
                if len(l6_bad_examples) < 5:
                    l6_bad_examples.append(f"{fam}/{gs}/reset")
            if t["trig_fired_total"] > 0 and t["first_fire_step"] is not None \
                    and t["first_fire_step"] <= D.STEPS_PER_PHASE:
                early_fires += 1
                exempt.append(f"{fam}/{gs}@{t['first_fire_step']}")
            else:
                # (L6r-a) non-early-fired lives: digest100 identical
                l6a_pairs += 1
                n = min(len(t["digest100"]), len(c["digest100"]), D.STEPS_PER_PHASE)
                if t["digest100"][:n] != c["digest100"][:n]:
                    l6a_bad += 1
                    if len(l6_bad_examples) < 5:
                        l6_bad_examples.append(f"{fam}/{gs}/trig")
            if t["trig_fired_total"] > 0:
                # (L6r-b) prefix [0, first_fire] bitwise identity
                f0 = t["first_fire_step"]
                a = t["digest_all"][:f0 + 1]
                b = c["digest_all"][:min(f0 + 1, len(c["digest_all"]))]
                if a != b:
                    l6b_bad += 1
                    if len(l6_bad_examples) < 5:
                        l6_bad_examples.append(f"{fam}/{gs}/prefix@{f0}")
                # (L6r-c) post-fire divergence: population-level per family
                # (frozen docs/1039 s6.3 reading, r1->r2 correction);
                # terminal-rest + unclassified non-diverging lives listed
                post = t["digest_all"][f0 + 1:]
                cpost = c["digest_all"][f0 + 1:]
                nn = min(len(post), len(cpost))
                if nn > 0 and post[:nn] == cpost[:nn]:
                    if all(x[0] == "REST" for x in post[:nn]) and \
                            all(x[0] == "REST" for x in cpost[:nn]) and \
                            len(post) == len(cpost):
                        l6c_exceptions += 1
                    else:
                        l6c_nondiv_list.append(
                            {"family": fam, "global_s": gs, "fire_step": f0,
                             "post_steps": nn})
                else:
                    diverged_per_family[fam] += 1
    l6 = not (l6a_bad or l6b_bad) and \
        all(diverged_per_family[fam] > 0 for fam in D.FAMILIES)

    # ---- P0.9 wiring (fires_total is a READING, not a gate - docs/1045 s5)
    blocks_v015_S = sum(r["blocks"] or 0 for r in rows if r["cell"] == "v015_S")
    blocks_v015t_S = sum(r["blocks"] or 0 for r in rows if r["cell"] == "v015t_S")
    fires_total = sum(r.get("trig_fired_total", 0) for r in rows)

    # ---- P0.10 life legality (switches/resets/triggers/ledger)
    legality_bad = []
    for r in rows:
        if r["protocol"] == "S":
            need = (1 if r["steps"] >= D.STEPS_PER_PHASE else 0) + \
                   (1 if r["steps"] >= 2 * D.STEPS_PER_PHASE else 0)
            if len(r["switches"]) != need or r["steps"] > D.TOTAL:
                legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/switches")
        else:
            if r["switches"] or r["steps"] > D.TOTAL:
                legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/T_switches")
        if r["cell"] == "v015r_S":
            if len(r["resets"]) != len(r["switches"]):
                legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/resets")
            for i, m in enumerate(r["resets"]):
                if m["energy_before"] != m["energy_after"]:
                    legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/energy{i}")
                if m["cfg_res_sha"] != r["switches"][i]["res_positions_sha"]:
                    legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/cfgsha{i}")
        if r["cell"] == "v015t_S":
            if len(r["triggers"]) != r["trig_fired_total"]:
                legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/ledger_len")
            for i, m in enumerate(r["triggers"]):
                if m["step"] >= r["steps"] or m["step"] >= D.TOTAL:
                    legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/firestep{i}")
                if not (m["a_satisfied"] or m["b_satisfied"]):
                    legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/winOR{i}")
                if m["rule"] != D.TRIGGER_NAME:
                    legality_bad.append(f"{r['family']}/{r['global_s']}/{r['cell']}/rule{i}")
    p010 = not legality_bad

    # ---- summaries per (cell, family)
    summary = {}
    for cell in D.CELLS:
        for fam in D.FAMILIES:
            rs = [r for r in rows if r["cell"] == cell and r["family"] == fam]
            n = len(rs)
            row = {
                "n": n,
                "survival": round(sum(r["alive"] for r in rs) / n, 4),
                "surv_count": sum(r["alive"] for r in rs),
                "meals_total_mean": round(sum(r["meals_total"] for r in rs) / n, 4),
                "meals_per_phase_mean": [
                    round(sum(r["meals_per_phase"][p] for r in rs) / n, 4)
                    for p in range(D.PHASES)],
                "never_ate": sum(1 for r in rs if r["first_meal_step"] is None),
                "end_energy_mean": round(sum(r["energy_end"] for r in rs) / n, 4),
                "coverage_end_mean": (None if cell == "oracle_S" else
                                      round(sum(r["coverage_end"] for r in rs) / n, 4)),
                "discovered_mean": (None if cell == "oracle_S" else
                                    round(sum(r["discovered"] for r in rs) / n, 4)),
                "blocks_all_mean": round(sum(r["blocks_all"] or 0 for r in rs) / n, 4),
                "switches_executed": {
                    str(k): sum(1 for r in rs if len(r["switches"]) == k)
                    for k in (0, 1, 2)},
            }
            if cell == "v015r_S":
                row["resets_executed_mean"] = round(
                    sum(len(r["resets"]) for r in rs) / n, 4)
            if cell in ("v015t_S", "v015t_T"):
                fired_rs = [r for r in rs if r["trig_fired_total"] > 0]
                row["fired_lives"] = len(fired_rs)
                row["fires_total"] = sum(r["trig_fired_total"] for r in rs)
                row["first_fire_step_mean_fired"] = (
                    round(sum(r["first_fire_step"] for r in fired_rs) / len(fired_rs), 4)
                    if fired_rs else None)
                attr = {"a_only": 0, "b_only": 0, "both": 0}
                for r in rs:
                    for m in r.get("triggers", []):
                        if m["a_satisfied"] and not m["b_satisfied"]:
                            attr["a_only"] += 1
                        elif m["b_satisfied"] and not m["a_satisfied"]:
                            attr["b_only"] += 1
                        elif m["a_satisfied"] and m["b_satisfied"]:
                            attr["both"] += 1
                row["fire_channel_attribution"] = attr
            summary[f"{cell}|{fam}"] = row

    git_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True).stdout.strip()
    out = {
        "registry": "docs/1045",
        "prereg": PREREG.split(os.sep)[-1] if os.sep in PREREG else PREREG,
        "question_id": "arb1045",
        "comparison": {"arm": "S_phase_replacement_fresh",
                       "control": "carry_within_S", "anchor": 300,
                       "question_id": "arb1045"},
        "band_segment": "5200000-5200979 + 5250000-5250079 (band_algorithm axis, offset +5200000)",
        "phase_seed_formula": ("segment A: 5200000 + p*326 + s (s in [0,326)); "
                               "segment B: 5250000 + p*26 + (s-326) (global s in [326,352)); "
                               "both families share raw numbers, world keyed by (family, seed))"),
        "consumed_seed_blocks": CONSUMED_BLOCKS,
        "segment_remainder_free": SEGMENT_REMAINDER,
        "families": D.FAMILIES, "seeds": N_GLOBAL, "phases": D.PHASES,
        "steps_per_phase": D.STEPS_PER_PHASE, "total": D.TOTAL,
        "cells": list(D.CELLS), "kwargs": D.ARMS,
        "device_reuse": "multitrig1039_device.py verbatim via band=/stride= parameters",
        "trigger": {"rule": D.TRIGGER_NAME, "window": D.TRIG_WINDOW,
                    "k": D.TRIG_K, "k_source": "MISS_DROP curiosity_exploration.py:67",
                    "contra_clip": D.CONTRA_CLIP,
                    "contra_clip_source": "engine noise-evidence clip "
                                          "curiosity_exploration.py:750"},
        "lives": len(rows),
        "leak_checks": {
            "L1_schedule_hidden": True,
            "L2_mirror_per_switch": True,
            "L3_obs_fields_pinned": D.check_l3(),
            "L4_rerun_bit_identical": l4, "L4_bad": l4_bad,
            "L5_info_keys_clean": l5,
            "L5_info_key_union": all_info_keys,
            "L5_forbidden_hits": forbidden_hits,
            "L6r_trigger_carry": {
                "digest100_nonfired_identical": l6a_bad == 0,
                "pairs_a": l6a_pairs, "bad_a": l6a_bad,
                "early_fire_exempt_count": early_fires,
                "early_fire_exempt": exempt[:40],
                "prefix_to_fire_identical_bad": l6b_bad,
                "post_fire_divergence_population": diverged_per_family,
                "post_fire_population_ok": all(diverged_per_family[f] > 0
                                               for f in D.FAMILIES),
                "post_fire_terminal_rest_exceptions": l6c_exceptions,
                "post_fire_nondiverging_listed": l6c_nondiv_list[:40],
                "post_fire_nondiverging_count": len(l6c_nondiv_list),
            },
            "L7_generator_fidelity": True,
            "L7_note": ("config equality re-asserted per switch inside switch_phase; "
                        "T cells install no switch; manifests in seed_rows"),
        },
        "wiring": {"blocks_v015_S_total": blocks_v015_S,
                   "blocks_v015t_S_total": blocks_v015t_S,
                   "fires_total": fires_total,
                   "note": "fires_total is a first-class READING, not a P0 gate "
                           "(docs/1045 s5 P0.9 boundary statement)"},
        "life_legality_bad": legality_bad,
        "legality_pass": p010,
        "provenance": {
            "host": platform.node(),
            "git_head": git_head,
            "device_sha256": sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py")),
            "perturbations_sha256": sha256_file(os.path.join(ROOT, "src", "viability_agi", "perturbations.py")),
            "python": sys.version.split()[0],
        },
        "seconds": round(time.time() - t0, 1),
        "summary": summary,
        "seed_rows": rows,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("leaks:", json.dumps({k: v for k, v in out["leak_checks"].items()
                                if isinstance(v, bool)}))
    print("L6r:", json.dumps(out["leak_checks"]["L6r_trigger_carry"],
                             ensure_ascii=False)[:300])
    print("wiring:", json.dumps(out["wiring"]), "legality_bad:", len(legality_bad))
    for cell in D.CELLS:
        line = " ".join("%s %s %.3f" % (fam, cell, summary[f"{cell}|{fam}"]["survival"])
                        for fam in D.FAMILIES)
        print("survival:", line)
    print("saved ->", os.path.relpath(OUT, ROOT), "| %.1fs" % out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
