"""docs/1033 P0.12 smoke: device-level contract for the new cells, run BEFORE
the formal measurement (docs/1033 s10 step 3).

Checks (all preregistered in docs/1033 s4/s10):
  1. reset arm (v015r_S): resets manifest is complete (len(resets)==len(switches)),
     body continuity (energy before the switch == energy after switch+observe),
     the fresh agent's config digest == the switch manifest's (it really got the
     new phase world), phase_seed formula correct;
  2. L6r constructive identity: v015r_S digest100 == v015_S digest100 (the reset
     arm is identical to carry until the first switch);
  3. R cells: replenishment fingerprint - both switch manifests carry the SAME
     res_positions_sha, equal to the phase-0 world's digest; L6-R identity
     v015_R digest100 == v015_S digest100;
  4. L3 obs fields pinned.

Smoke seeds: phase-0 block s in [0,4) per family (docs/1033 s9) - re-run by the
formal measurement, zero extra band consumption.

output: results/s2hp1033_smoke.json
run: .venv/Scripts/python.exe scripts/s2hp1033_smoke.py
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import s2hp1033_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "s2hp1033_smoke.json")
SEEDS = 4


def main() -> int:
    assert D.check_l3(), "L3: Observation grew a field"
    rows = {}
    for fam in D.FAMILIES:
        for s in range(SEEDS):
            for cell in ("v015_S", "v015r_S", "v015_R"):
                rows[(fam, s, cell)] = D.run_life(fam, s, cell)

    bad = []

    # 1. reset manifest checks
    for (fam, s, cell), r in rows.items():
        if cell != "v015r_S":
            continue
        if len(r["resets"]) != len(r["switches"]):
            bad.append(f"{fam}/{s}/resets_vs_switches")
        for i, m in enumerate(r["resets"]):
            if m["energy_before"] != m["energy_after"]:
                bad.append(f"{fam}/{s}/reset{i}/energy_gap")
            if m["cfg_res_sha"] != r["switches"][i]["res_positions_sha"]:
                bad.append(f"{fam}/{s}/reset{i}/cfg_sha_mismatch")
            if m["phase_seed"] != D.phase_seed(s, m["phase"]):
                bad.append(f"{fam}/{s}/reset{i}/phase_seed")
            if m["discovered_before"] is None or m["cells_before"] is None:
                bad.append(f"{fam}/{s}/reset{i}/manifest_missing")

    # 2. L6r: reset == carry until the first switch
    l6r_pairs = 0
    for fam in D.FAMILIES:
        for s in range(SEEDS):
            a = rows[(fam, s, "v015_S")]["digest100"]
            b = rows[(fam, s, "v015r_S")]["digest100"]
            n = min(len(a), len(b), D.STEPS_PER_PHASE)
            l6r_pairs += 1
            if a[:n] != b[:n]:
                bad.append(f"{fam}/{s}/L6r_digest_mismatch")

    # 3. R fingerprint + L6-R identity
    # The base digest is the life's OWN phase-0 world (per seed); lives that die
    # early execute fewer switches, so the expected count follows the same
    # legality formula as P0.10 (docs/1031 s8 r2 boundary convention).
    l6r_R_pairs = 0
    for fam in D.FAMILIES:
        for s in range(SEEDS):
            r = rows[(fam, s, "v015_R")]
            cfg0 = D.transfer_world(fam, D.phase_seed(s, 0))
            base_sha = D._world_digest(cfg0)["res_positions_sha"]
            shas = [m["res_positions_sha"] for m in r["switches"]]
            need = (1 if r["steps"] >= D.STEPS_PER_PHASE else 0) + \
                   (1 if r["steps"] >= 2 * D.STEPS_PER_PHASE else 0)
            if len(shas) != need or any(sha != base_sha for sha in shas):
                bad.append(f"{fam}/{s}/R_fingerprint")
            a = rows[(fam, s, "v015_S")]["digest100"]
            b = r["digest100"]
            n = min(len(a), len(b), D.STEPS_PER_PHASE)
            l6r_R_pairs += 1
            if a[:n] != b[:n]:
                bad.append(f"{fam}/{s}/L6-R_digest_mismatch")

    out = {
        "registry": "docs/1033 P0.12",
        "seeds_per_family": SEEDS,
        "cells": ["v015_S", "v015r_S", "v015_R"],
        "l6r_pairs": l6r_pairs, "l6_R_pairs": l6r_R_pairs,
        "checks": {
            "L3_obs_fields_pinned": D.check_l3(),
            "reset_manifest_complete": not any("resets_vs_switches" in b or "manifest_missing" in b
                                               for b in bad),
            "body_energy_continuous": not any("energy_gap" in b for b in bad),
            "reset_cfg_is_new_phase_world": not any("cfg_sha_mismatch" in b or "phase_seed" in b
                                                    for b in bad),
            "L6r_digest_identical": not any("L6r" in b for b in bad),
            "R_fingerprint_same_world": not any("R_fingerprint" in b for b in bad),
            "L6-R_digest_identical": not any("L6-R" in b for b in bad),
        },
        "bad": bad,
        "sample_resets_manifest": rows[(D.FAMILIES[0], 0, "v015r_S")]["resets"],
    }
    out["pass"] = not bad and all(out["checks"].values())
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("smoke checks:", json.dumps(out["checks"]))
    print("bad:", bad[:10], "total", len(bad))
    print("P0.12 smoke:", "PASS" if out["pass"] else "FAIL")
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
