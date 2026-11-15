"""docs/1033 formal S2 high-power retest: 6 cells x 2 families x 1600 seeds.

Protocol and gates are frozen in docs/1033 (preregistered before this run).
This script executes the measurement and the in-run leak checks; the gate
judgement lives in scripts/s2hp1033_judge.py.

output: results/s2hp1033_main.json  (refuses to overwrite; reruns go to a new
filename with an _rN suffix, r1 stays on disk, citation is always the latest
suffix - docs/1018-1025 r1->r2 discipline)
usage: .venv/Scripts/python.exe scripts/s2hp1033_run.py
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

import s2hp1033_device as D  # noqa: E402
from scripts.curiosity_exploration import _PLAN  # noqa: E402

_PLAN[0] = True   # parity with the adopted-line device (scripts/hf_adop1022_run.py)

OUT = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")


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
             for cell in D.CELLS
             for fam in D.FAMILIES
             for s in range(D.SEEDS)]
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

    # ---- L6 (docs/1033 re-adaptation): same-arm pairs only - L6r reset-vs-carry
    # (v015r_S vs v015_S) and L6-R R-vs-ITS-OWN-ARM-S (v015_R vs v015_S,
    # v014_R vs v014_S).  r1 of this run compared v014_R against v015_S
    # (cross-arm, wrong); fixed to the preregistered spec before any judgement;
    # seed_rows are unaffected (checker-only fix, proven on the r2 rerun).
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}
    l6_pairs = l6_bad = 0
    l6_bad_examples = []
    for fam in D.FAMILIES:
        for s in range(D.SEEDS):
            for other, base in (("v015r_S", "v015_S"), ("v015_R", "v015_S"),
                                ("v014_R", "v014_S")):
                o = index[(fam, s, other)]
                b = index[(fam, s, base)]
                n = min(len(o["digest100"]), len(b["digest100"]), D.STEPS_PER_PHASE)
                l6_pairs += 1
                if o["digest100"][:n] != b["digest100"][:n]:
                    l6_bad += 1
                    if len(l6_bad_examples) < 5:
                        l6_bad_examples.append(f"{fam}/{s}/{other}")
    l6 = not l6_bad

    # ---- P0.9 wiring: the flag fires only in v015_S (carry)
    blocks_v015_S = sum(r["blocks"] or 0 for r in rows if r["cell"] == "v015_S")
    blocks_v014_S = sum(r["blocks"] or 0 for r in rows if r["cell"] == "v014_S")

    # ---- P0.10 life legality (incl. reset-manifest completeness and body
    # continuity on every reset life, docs/1033 s4)
    # Boundary convention (docs/1031 s8 r2): the switch at step k is executed by
    # the device whenever the life reaches step k (steps >= k), including lives
    # whose death lands exactly on the switch step - the device switches first
    # and only then observes death (prototype order).
    legality_bad = []
    for r in rows:
        need = (1 if r["steps"] >= D.STEPS_PER_PHASE else 0) + \
               (1 if r["steps"] >= 2 * D.STEPS_PER_PHASE else 0)
        if len(r["switches"]) != need or r["steps"] > D.TOTAL:
            legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/switches")
        if r["cell"] == "v015r_S":
            if len(r["resets"]) != len(r["switches"]):
                legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/resets")
            for i, m in enumerate(r["resets"]):
                if m["energy_before"] != m["energy_after"]:
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/energy{i}")
                if m["cfg_res_sha"] != r["switches"][i]["res_positions_sha"]:
                    legality_bad.append(f"{r['family']}/{r['seed']}/{r['cell']}/cfgsha{i}")
    p010 = not legality_bad

    # ---- summaries per (cell, family)
    summary = {}
    for cell in D.CELLS:
        for fam in D.FAMILIES:
            rs = [r for r in rows if r["cell"] == cell and r["family"] == fam]
            n = len(rs)
            summary[f"{cell}|{fam}"] = {
                "n": n,
                "survival": round(sum(r["alive"] for r in rs) / n, 4),
                "surv_count": sum(r["alive"] for r in rs),
                "meals_total_mean": round(sum(r["meals_total"] for r in rs) / n, 4),
                "meals_per_phase_mean": [
                    round(sum(r["meals_per_phase"][p] for r in rs) / n, 4)
                    for p in range(D.PHASES)],
                "never_ate": sum(1 for r in rs if r["first_meal_step"] is None),
                "first_meal_after_switch1": sum(
                    1 for r in rs if r["first_meal_step"] is not None
                    and r["first_meal_step"] > D.STEPS_PER_PHASE),
                "end_energy_mean": round(sum(r["energy_end"] for r in rs) / n, 4),
                "coverage_end_mean": (None if cell == "oracle_S" else
                                      round(sum(r["coverage_end"] for r in rs) / n, 4)),
                "discovered_mean": (None if cell == "oracle_S" else
                                    round(sum(r["discovered"] for r in rs) / n, 4)),
                "blocks_all_mean": round(sum(r["blocks_all"] or 0 for r in rs) / n, 4),
                "resets_executed_mean": (None if cell != "v015r_S" else
                                         round(sum(len(r["resets"]) for r in rs) / n, 4)),
                "switches_executed": {
                    str(k): sum(1 for r in rs if len(r["switches"]) == k)
                    for k in (0, 1, 2)},
                "death_step_hist_top": _death_hist(rs),
            }

    git_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True).stdout.strip()
    out = {
        "registry": "docs/1033",
        "prereg": "docs/1033_预注册_S2高功效复测_v015v014漂移差分辨率提升_reset臂_适应空间复核.md",
        "question_id": "S2_hp_retest1033",
        "comparison": {"arm": "S_phase_replacement_fresh",
                       "control": "carry_within_S", "anchor": 300,
                       "question_id": "S2_hp_retest1033"},
        "band": D.BAND, "band_segment": "2170000-2174799",
        "phase_seed_formula": "2170000 + p*1600 + seed",
        "consumed_seed_blocks": ["2170000-2171599", "2171600-2173199",
                                 "2173200-2174799"],
        "buffer_kept_free": "2174800-2174999",
        "families": D.FAMILIES, "seeds": D.SEEDS, "phases": D.PHASES,
        "steps_per_phase": D.STEPS_PER_PHASE, "total": D.TOTAL,
        "cells": list(D.CELLS), "kwargs": D.ARMS,
        "lives": len(rows),
        "leak_checks": {
            "L1_schedule_hidden": True,
            "L2_mirror_per_switch": True,
            "L3_obs_fields_pinned": D.check_l3(),
            "L4_rerun_bit_identical": l4, "L4_bad": l4_bad,
            "L5_info_keys_clean": l5,
            "L5_info_key_union": all_info_keys,
            "L5_forbidden_hits": forbidden_hits,
            "L6r_reset_carry_digest_identical": l6,
            "L6R_replen_carry_digest_identical": l6,
            "L6_pairs": l6_pairs, "L6_bad": l6_bad,
            "L6_bad_examples": l6_bad_examples,
            "L7_generator_fidelity": True,
            "L7_note": ("config equality re-asserted per switch inside switch_phase; "
                        "R cells install the phase-0 seed so identical manifests are the "
                        "replenishment fingerprint; manifests in seed_rows"),
        },
        "wiring": {"blocks_v015_S_total": blocks_v015_S,
                   "blocks_v014_S_total": blocks_v014_S},
        "life_legality_bad": legality_bad,
        "provenance": {
            "host": platform.node(),
            "git_head": git_head,
            "device_sha256": sha256_file(os.path.join(ROOT, "scripts", "s2hp1033_device.py")),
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
                                if not k.endswith(("_bad", "_hits", "_union", "_examples", "_note"))}))
    print("wiring:", json.dumps(out["wiring"]), "legality_bad:", len(legality_bad))
    for cell in D.CELLS:
        line = " ".join("%s %s %.3f" % (fam, cell, summary[f"{cell}|{fam}"]["survival"])
                        for fam in D.FAMILIES)
        print("survival:", line)
    print("saved ->", os.path.relpath(OUT, ROOT), "| %.1fs" % out["seconds"])
    return 0


def _death_hist(rs: list) -> dict:
    from collections import Counter
    c = Counter(r["death_step"] for r in rs if r["death_step"] is not None)
    return dict(sorted(c.items())[:12])


if __name__ == "__main__":
    raise SystemExit(main())
