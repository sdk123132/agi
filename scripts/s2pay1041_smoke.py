"""docs/1041 P0.12/P0.13 smoke: protocol-equivalence probes + L3.

P0.13a  probe vs the docs/1028 device: with the OLD device's BAND/PHASE_STRIDE
        monkeypatched to this round's values, run_life must be bit-identical to
        this device for every cell (3 measurement + 3 shadow) on 4 seeds per
        family.  Proves: this device == the docs/1031 device modulo band
        constants (protocol equivalence, honesty clause 4-4 of docs/1041).
P0.13b  probe vs the docs/1033 device: with THIS device's BAND/PHASE_STRIDE
        monkeypatched to 2170000/1600, run_life must be bit-identical to the
        1033 device for the S cells on 4 seeds per family (constants restored
        afterwards).  Proves: this device == the docs/1034 device modulo band
        constants.
P0.13c  probe vs the docs/1037 device (NEW this round): with the 1037 device's
        BAND/PHASE_STRIDE monkeypatched to this round's values, run_life must
        be bit-identical to this device for every cell on 4 seeds per family.
        The 1037 smoke only closed the chain 1028 == 1033 == 1037; this probe
        extends it to 1041, so the four-band merge precondition is closed at
        behavior level.
        Together: 1031 protocol == 1034 protocol == 1037 protocol == 1041
        protocol; combined with the product metadata check in the judge
        (4-2/4-3) this is the merge precondition.
L3      Observation seven-field pin.

All probes re-run already-consumed or about-to-be-consumed phase-0 worlds
(docs/1041 s9): zero new band consumption.

out: results/s2pay1041_smoke.json
run: .venv/Scripts/python.exe scripts/s2pay1041_smoke.py
"""
from __future__ import annotations

import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import _PLAN  # noqa: E402

_PLAN[0] = True   # parity with the adopted-line device (scripts/hf_adop1022_run.py)

import s2pay1041_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "s2pay1041_smoke.json")
PROBE_SEEDS = (0, 1, 7, 42)
PROBE_CELLS_A = D.CELLS + D.SHADOW_CELLS      # vs 1028 device (supports all six)
PROBE_CELLS_B = ("v015_S", "v014_S", "oracle_S")  # vs 1033 device (S cells)
PROBE_CELLS_C = D.CELLS + D.SHADOW_CELLS      # vs 1037 device (supports all six)

# behavioral fields for the equivalence comparison (frozen in the docs/1037
# smoke r2 checker: the docs/1033 rows carry two extra bookkeeping fields
# `resets`/`blocks_all` that do not exist in the 1028-row schema and carry no
# protocol semantics; digest100 (first-100-step action trace) is included).
BEHAVIORAL_FIELDS = ("cell", "arm", "protocol", "family", "seed", "alive",
                     "steps", "death_step", "meals_total", "meals_per_phase",
                     "first_meal_step", "switches", "energy_end",
                     "integrity_end", "coverage_end", "discovered", "blocks",
                     "spawn", "info_keys", "digest100")
SCHEMA_ONLY_FIELDS = ("resets", "blocks_all")


def _same(a, b) -> bool:
    return all(a.get(f) == b.get(f) for f in BEHAVIORAL_FIELDS)


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    t0 = time.time()
    checks = []

    checks.append({"check": "L3_obs_fields_pinned", "pass": bool(D.check_l3())})

    # ---- P0.13a: this device vs the docs/1028 device on this round's band
    import s2formal1028_device as OLD
    old_band, old_stride = OLD.BAND, OLD.PHASE_STRIDE
    OLD.BAND, OLD.PHASE_STRIDE = D.BAND, D.PHASE_STRIDE
    bad_a = []
    n_a = 0
    try:
        for fam in D.FAMILIES:
            for s in PROBE_SEEDS:
                for cell in PROBE_CELLS_A:
                    n_a += 1
                    if not _same(D.run_life(fam, s, cell), OLD.run_life(fam, s, cell)):
                        bad_a.append(f"{fam}/{s}/{cell}")
    finally:
        OLD.BAND, OLD.PHASE_STRIDE = old_band, old_stride
    checks.append({"check": "P013a_equiv_1028_device", "lives": n_a,
                   "bad": bad_a, "pass": not bad_a})

    # ---- P0.13b: this device vs the docs/1033 device on band 2170000
    import s2hp1033_device as HP
    new_band, new_stride = D.BAND, D.PHASE_STRIDE
    D.BAND, D.PHASE_STRIDE = 2_170_000, 1600
    bad_b = []
    n_b = 0
    schema_diff = set()
    try:
        for fam in D.FAMILIES:
            for s in PROBE_SEEDS:
                for cell in PROBE_CELLS_B:
                    n_b += 1
                    ra, rb = D.run_life(fam, s, cell), HP.run_life(fam, s, cell)
                    schema_diff |= (set(rb) - set(ra)) | (set(ra) - set(rb))
                    if not _same(ra, rb):
                        bad_b.append(f"{fam}/{s}/{cell}")
    finally:
        D.BAND, D.PHASE_STRIDE = new_band, new_stride
    checks.append({"check": "P013b_equiv_1033_device", "lives": n_b,
                   "bad": bad_b, "pass": not bad_b,
                   "schema_only_fields_excluded": sorted(schema_diff),
                   "note": "schema-only bookkeeping fields of the 1033 row "
                           "(resets/blocks_all) are excluded from the "
                           "behavioral comparison (frozen docs/1037 form)"})

    # ---- P0.13c: this device vs the docs/1037 device on this round's band
    import s2arb1037_device as ARB
    arb_band, arb_stride = ARB.BAND, ARB.PHASE_STRIDE
    ARB.BAND, ARB.PHASE_STRIDE = D.BAND, D.PHASE_STRIDE
    bad_c = []
    n_c = 0
    try:
        for fam in D.FAMILIES:
            for s in PROBE_SEEDS:
                for cell in PROBE_CELLS_C:
                    n_c += 1
                    if not _same(D.run_life(fam, s, cell), ARB.run_life(fam, s, cell)):
                        bad_c.append(f"{fam}/{s}/{cell}")
    finally:
        ARB.BAND, ARB.PHASE_STRIDE = arb_band, arb_stride
    checks.append({"check": "P013c_equiv_1037_device", "lives": n_c,
                   "bad": bad_c, "pass": not bad_c,
                   "note": "closes the device-equivalence chain to 1041 "
                           "(1037 smoke closed 1028==1033==1037)"})

    # constants restored (defensive, must hold for the formal run)
    checks.append({"check": "band_constants_restored",
                   "pass": D.BAND == 2_182_200 and D.PHASE_STRIDE == 1933})

    out = {"registry": "docs/1041 P0.12/P0.13",
           "probe_seeds": list(PROBE_SEEDS),
           "checks": checks,
           "seconds": round(time.time() - t0, 1)}
    out["pass"] = all(c["pass"] for c in checks)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for c in checks:
        print(("PASS" if c["pass"] else "FAIL"), c["check"],
              c.get("lives", ""), c.get("bad", "") if not c["pass"] else "")
    print("smoke pass:", out["pass"], "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
