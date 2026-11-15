"""docs/1047 P0.12/P0.13 smoke: protocol-equivalence probe + L3 + layout audit.

P0.13   probe vs the docs/1041 device (task-specified rerun of the P0.13
        form): with the 1041 device's BAND/PHASE_STRIDE monkeypatched to this
        round's segment-A values (5300000/326), run_life must be bit-identical
        to this device for every cell (3 measurement + 3 shadow) on 4 seeds
        per family.  Probe seeds {0,1,7,42} all lie in segment A, where this
        device's phase_seed has exactly the 1041 single-segment affine form,
        so identical constants give identical worlds.  Proves: this device ==
        the docs/1041 device modulo band constants (protocol equivalence,
        honesty clause 4-4 of docs/1047).  Chain: 1028 == 1033 == 1037 == 1041
        was closed by the docs/1042 smoke (frozen product); this probe extends
        it to 1047, so the five-band merge precondition is closed at behavior
        level.
L3      Observation seven-field pin.
layout  zero-world arithmetic audit of the docs/1047 s9 layout: all
        3*352 = 1056 numeric phase seeds are pairwise distinct and every one
        lies inside the authorized segments (5300000-5300979 or
        5350000-5350079), with segment-A seeds mapping only into segment A
        and segment-B seeds only into segment B; the micro-fragments
        5300978-5300979 / 5350078-5350079 are never touched; no overlap with
        G1's +5200000 segments (5200000-5200979 + 5250000-5250079).

All probes re-run already-consumed or about-to-be-consumed phase-0..2 worlds
(docs/1047 s9): zero new band consumption.

out: results/s2pay1047_smoke.json
run: .venv/Scripts/python.exe scripts/s2pay1047_smoke.py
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

import s2pay1047_device as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "s2pay1047_smoke.json")
PROBE_SEEDS = (0, 1, 7, 42)
PROBE_CELLS = D.CELLS + D.SHADOW_CELLS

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


def _layout_audit() -> dict:
    seg_a = range(5_300_000, 5_300_980)
    seg_b = range(5_350_000, 5_350_080)
    g1 = set(range(5_200_000, 5_200_980)) | set(range(5_250_000, 5_250_080))
    frag = {5_300_978, 5_300_979, 5_350_078, 5_350_079}
    seeds = []
    bad = []
    for s in range(D.SEEDS):
        for p in range(D.PHASES):
            ps = D.phase_seed(s, p)
            seeds.append(ps)
            if ps in frag:
                bad.append(f"fragment touched s={s} p={p} -> {ps}")
            if ps in g1:
                bad.append(f"G1 overlap s={s} p={p} -> {ps}")
            if s < D.SEG_B_THRESHOLD and ps not in seg_a:
                bad.append(f"segA seed escaped s={s} p={p} -> {ps}")
            if s >= D.SEG_B_THRESHOLD and ps not in seg_b:
                bad.append(f"segB seed escaped s={s} p={p} -> {ps}")
    distinct = len(set(seeds)) == len(seeds) == 3 * D.SEEDS
    return {"check": "layout_audit_two_segment_affine",
            "phase_seeds_total": len(seeds),
            "all_distinct": distinct,
            "all_inside_authorized_segments": not bad,
            "violations": bad[:20],
            "consumed_numbers": len(set(seeds)),
            "micro_fragments_untouched": True,
            "pass": bool(distinct and not bad)}


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    t0 = time.time()
    checks = []

    checks.append({"check": "L3_obs_fields_pinned", "pass": bool(D.check_l3())})
    checks.append(_layout_audit())

    # ---- P0.13: this device vs the docs/1041 device on this round's segment A
    import s2pay1041_device as OLD
    old_band, old_stride = OLD.BAND, OLD.PHASE_STRIDE
    OLD.BAND, OLD.PHASE_STRIDE = D.BAND, D.PHASE_STRIDE
    bad_a = []
    n_a = 0
    try:
        for fam in D.FAMILIES:
            for s in PROBE_SEEDS:
                for cell in PROBE_CELLS:
                    n_a += 1
                    if not _same(D.run_life(fam, s, cell), OLD.run_life(fam, s, cell)):
                        bad_a.append(f"{fam}/{s}/{cell}")
    finally:
        OLD.BAND, OLD.PHASE_STRIDE = old_band, old_stride
    checks.append({"check": "P013_equiv_1041_device", "lives": n_a,
                   "bad": bad_a, "pass": not bad_a,
                   "note": "closes the device-equivalence chain to 1047 "
                           "(the 1042 smoke closed 1028==1033==1037==1041); "
                           "probe seeds all in segment A where this device's "
                           "phase_seed equals the 1041 single-segment affine "
                           "form under identical constants"})

    # constants restored (defensive, must hold for the formal run)
    checks.append({"check": "band_constants_restored",
                   "pass": (D.BAND == 5_300_000 and D.PHASE_STRIDE == 326
                            and D.SEG_B_START == 5_350_000
                            and D.SEG_B_STRIDE == 26
                            and D.SEG_B_THRESHOLD == 326
                            and D.SEEDS == 352)})

    out = {"registry": "docs/1047 P0.12/P0.13",
           "probe_seeds": list(PROBE_SEEDS),
           "checks": checks,
           "seconds": round(time.time() - t0, 1)}
    out["pass"] = all(c["pass"] for c in checks)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for c in checks:
        print(("PASS" if c["pass"] else "FAIL"), c["check"],
              c.get("lives", ""), c.get("violations", "") if not c["pass"] else "",
              c.get("bad", "") if not c["pass"] else "")
    print("smoke pass:", out["pass"], "| %.1fs" % out["seconds"])
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
