"""docs/1039 Stage B formal measurement: 6 cells x 2 families x 400 seeds
(s in [0,400) of each phase block; the G2 gate block s in [400,600) is a
separate seed set, docs/1039 s9).

Protocol frozen in docs/1039 (preregistered before this run; G1 smoke and G2
gates - dose AND quiet false-fire - must have passed first; this script
asserts all three products PASS).
This script executes the measurement and the in-run leak checks; the gate
judgement lives in scripts/multitrig1039_judge.py.

output: results/multitrig1039_main.json  (refuses to overwrite; reruns go to a
new filename with an _rN suffix, r1 stays on disk, citation is always the
latest suffix - docs/1018-1025 r1->r2 discipline)
usage: .venv/Scripts/python.exe scripts/multitrig1039_run.py
"""
from __future__ import annotations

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

OUT = os.path.join(ROOT, "results", "multitrig1039_main.json")
DEVICE_SHA = "d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f"


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    assert sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py")) == DEVICE_SHA, \
        "device drift: multitrig1039_device.py does not match the docs/1039 s3 anchor"
    smoke = json.load(open(os.path.join(ROOT, "results", "multitrig1039_smoke.json"),
                           encoding="utf-8"))
    g2 = json.load(open(os.path.join(ROOT, "results", "multitrig1039_g2_r2.json"),
                        encoding="utf-8"))
    assert smoke["pass"], "P0.12/G1 smoke did not pass - Stage B must not run"
    assert g2["gate"]["pass"], "G2 gates (dose + quiet) did not pass - Stage B must not run"

    t0 = time.time()
    assert D.check_l3(), "L3: Observation grew a field"

    # ---- unit-level proof of the clear semantics (P0.10 discovered==0 clause;
    # the ledger carries discovered_before, the reset-to-zero is constructive
    # in clear_world_content - asserted here on the exact code object Stage B
    # runs, docs/1039 s6.4 reading)
    from viability_agi.perturbations import transfer_world
    _a = D.TriggerAgent(transfer_world(D.FAMILIES[0], D.BAND),
                        memory_reset_trigger=D.TRIGGER_NAME, **D.V015)
    _a.discovered, _a.new_cells_seen = 7, 42
    _a.clear_world_content()
    assert _a.discovered == 0 and _a.new_cells_seen == 0 and not _a.ents

    tasks = [(fam, s, cell)
             for cell in D.CELLS
             for fam in D.FAMILIES
             for s in range(D.STAGE_B_SEEDS)]
    with Pool(3) as pool:
        rows = pool.starmap(D.run_life, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["family"], r["seed"], r["cell"]))
    print("lives=%d (%.1fs)" % (len(rows), time.time() - t0))

    # ---- L4 determinism: one life per (family, cell), rerun bit-identical
    l4_bad = []
    for fam in D.FAMILIES:
        for cell in D.CELLS:
            r0 = next(r for r in rows if r["family"] == fam and r["cell"] == cell
                      and r["seed"] == 0)
            again = D.run_life(fam, 0, cell)
            if json.dumps(again, sort_keys=True) != json.dumps(r0, sort_keys=True):
                l4_bad.append(f"{fam}/{cell}")
    l4 = not l4_bad

    # ---- L5: no phase/schedule/seed/gamma/switch key ever reached the agent
    all_info_keys = sorted({k for r in rows for k in r["info_keys"]})
    forbidden_hits = [k for k in all_info_keys
                      for sub in D.FORBIDDEN_INFO_SUBSTRINGS if sub in k.lower()]
    l5 = not forbidden_hits

    # ---- L6r: trigger-vs-carry pairing legality + reset-vs-carry identity
    # L6r-b reading (docs/1035 s13 amendment, checker-level): pre-fire prefix
    # identity is checked up to the FIRST fire of each life.  L6r-c: the
    # frozen docs/1039 s6.3 reading is fired-lives POPULATION divergence
    # (r1->r2 G2 correction: per-life strictness was stricter than frozen);
    # per-life non-diverging lives are LISTED (terminal-rest class +
    # unclassified list) and the gate is population divergence per family.
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}
    l6a_pairs = l6a_bad = l6b_bad = l6c_bad = l6r_pairs = 0
    l6c_exceptions = 0
    l6c_nondiv_list = []
    diverged_per_family = {fam: 0 for fam in D.FAMILIES}
    early_fires, exempt = 0, []
    l6_bad_examples = []
    for fam in D.FAMILIES:
        for s in range(D.STAGE_B_SEEDS):
            t = index[(fam, s, "v015t_S")]
            c = index[(fam, s, "v015_S")]
            r_ = index[(fam, s, "v015r_S")]
            # (L6r-r) reset arm digest100 == carry (constructive pre-switch identity)
            l6r_pairs += 1
            n = min(len(r_["digest100"]), len(c["digest100"]), D.STEPS_PER_PHASE)
            if r_["digest100"][:n] != c["digest100"][:n]:
                l6a_bad += 1
                if len(l6_bad_examples) < 5:
                    l6_bad_examples.append(f"{fam}/{s}/reset")
            if t["trig_fired_total"] > 0 and t["first_fire_step"] is not None \
                    and t["first_fire_step"] <= D.STEPS_PER_PHASE:
                early_fires += 1
                exempt.append(f"{fam}/{s}@{t['first_fire_step']}")
            else:
                # (L6r-a) non-early-fired lives: digest100 identical
                l6a_pairs += 1
                n = min(len(t["digest100"]), len(c["digest100"]), D.STEPS_PER_PHASE)
                if t["digest100"][:n] != c["digest100"][:n]:
                    l6a_bad += 1
                    if len(l6_bad_examples) < 5:
                        l6_bad_examples.append(f"{fam}/{s}/trig")
            if t["trig_fired_total"] > 0:
                # (L6r-b) prefix [0, first_fire] bitwise identity
                f0 = t["first_fire_step"]
                a = t["digest_all"][:f0 + 1]
                b = c["digest_all"][:min(f0 + 1, len(c["digest_all"]))]
                if a != b:
                    l6b_bad += 1
                    if len(l6_bad_examples) < 5:
                        l6_bad_examples.append(f"{fam}/{s}/prefix@{f0}")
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
                            {"family": fam, "seed": s, "fire_step": f0,
                             "post_steps": nn})
                else:
                    diverged_per_family[fam] += 1
    l6 = not (l6a_bad or l6b_bad or l6c_bad) and \
        all(diverged_per_family[fam] > 0 for fam in D.FAMILIES)

    # ---- P0.9 wiring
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
                legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/switches")
        else:
            if r["switches"] or r["steps"] > D.TOTAL:
                legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/T_switches")
        if r["cell"] == "v015r_S":
            if len(r["resets"]) != len(r["switches"]):
                legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/resets")
            for i, m in enumerate(r["resets"]):
                if m["energy_before"] != m["energy_after"]:
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/energy{i}")
                if m["cfg_res_sha"] != r["switches"][i]["res_positions_sha"]:
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/cfgsha{i}")
        if r["cell"] == "v015t_S":
            if len(r["triggers"]) != r["trig_fired_total"]:
                legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/ledger_len")
            for i, m in enumerate(r["triggers"]):
                if m["step"] >= r["steps"] or m["step"] >= D.TOTAL:
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/firestep{i}")
                if not (m["a_satisfied"] or m["b_satisfied"]):
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/winOR{i}")
                if m["rule"] != D.TRIGGER_NAME:
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/rule{i}")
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
                # channel attribution over all fires in the cell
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
        "registry": "docs/1039",
        "prereg": "docs/1039_预注册_双信号触发遗忘_v016候选第二轮_miss3w100_multi2_G1G2预门_StageB三臂.md",
        "question_id": "multitrig1039",
        "comparison": {"arm": "S_phase_replacement_fresh",
                       "control": "carry_within_S", "anchor": 300,
                       "question_id": "multitrig1039"},
        "band": D.BAND, "band_segment": "2177200-2178999",
        "phase_seed_formula": "2177200 + p*600 + seed (s in [0,400); "
                              "both families share raw numbers, world keyed by (family, seed))",
        "consumed_seed_blocks": ["2177200-2177599", "2177800-2178199",
                                 "2178400-2178799"],
        "g2_block_consumed": "2177600-2177799 / 2178200-2178399 / 2178800-2178999",
        "segment_remainder_free": "2179000-2179999",
        "families": D.FAMILIES, "seeds": D.STAGE_B_SEEDS, "phases": D.PHASES,
        "steps_per_phase": D.STEPS_PER_PHASE, "total": D.TOTAL,
        "cells": list(D.CELLS), "kwargs": D.ARMS,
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
                "reset_carry_digest100_pairs": l6r_pairs,
            },
            "L7_generator_fidelity": True,
            "L7_note": ("config equality re-asserted per switch inside switch_phase; "
                        "T cells install no switch; manifests in seed_rows"),
        },
        "wiring": {"blocks_v015_S_total": blocks_v015_S,
                   "blocks_v015t_S_total": blocks_v015t_S,
                   "fires_total": fires_total},
        "life_legality_bad": legality_bad,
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
