"""Preflight part 2: the worlds the docs/180 judgment will actually live in.

docs/185 checked that the runner's constants equal docs/180. It explicitly did NOT
check what `transfer_world(kind, seed)` builds, nor what `paired()` does. Those are
the last two links between "the doc describes an experiment" and "the code runs it":

  worlds  - docs/180 section 2 names each target family by shape
            (sense_long 24x25, sparse_short6 6x100) and the source as 12x50 with
            truth 6.0. This script builds each family at two seeds and compares
            resource count, per-resource energy, total energy and sensor_radius.
  paired  - E2 is a paired comparison. The script checks the statistical identity
            properties a paired difference must have (adding a constant to one arm
            shifts delta by exactly that constant; identical arms give delta 0 and a
            degenerate CI; the call is deterministic) and records how many bootstrap
            resamples the implementation uses.

Neither check runs an episode, so nothing is consumed and no band is touched.

usage: python scripts/preflight_worlds.py [--out results/preflight_worlds_....json]
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.perturbations import transfer_world  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402

# docs/180 section 2, verbatim intent: (resource count, energy each, sensor truth)
EXPECTED = {
    "sparse_mid6": {"n_resources": 12, "energy_each": 50.0, "sensor_radius": 6.0},
    "sense_long": {"n_resources": 24, "energy_each": 25.0, "sensor_radius": 6.0},
    "sparse_short6": {"n_resources": 6, "energy_each": 100.0, "sensor_radius": 6.0},
}
SEEDS = [949_100, 950_100]


def main() -> int:
    t0 = time.time()
    checks: list[dict] = []

    def check(name: str, ok: bool, detail) -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    build: dict[str, dict] = {}
    for kind, want in EXPECTED.items():
        per_seed = {}
        for seed in SEEDS:
            cfg = transfer_world(kind, seed)
            energies = sorted({float(r.energy) for r in cfg.resources})
            per_seed[str(seed)] = {
                "n_resources": len(cfg.resources),
                "energies": energies,
                "total_energy": float(sum(r.energy for r in cfg.resources)),
                "sensor_radius": float(cfg.sensor_radius),
                "interaction_radius": float(cfg.interaction_radius),
                "max_move_distance": float(cfg.max_move_distance),
                "hazards": len(getattr(cfg, "hazards", ()) or ()),
            }
        build[kind] = per_seed

        label = f"world_{kind}"
        ok_n = all(v["n_resources"] == want["n_resources"] for v in per_seed.values())
        ok_e = all(v["energies"] == [want["energy_each"]] for v in per_seed.values())
        ok_s = all(abs(v["sensor_radius"] - want["sensor_radius"]) < 1e-9 for v in per_seed.values())
        check(f"{label}_resources", ok_n, {"got": {k: v["n_resources"] for k, v in per_seed.items()},
                                           "docs180": want["n_resources"]})
        check(f"{label}_energy_each", ok_e, {"got": {k: v["energies"] for k, v in per_seed.items()},
                                             "docs180": [want["energy_each"]]})
        check(f"{label}_sensor_truth", ok_s, {"got": {k: v["sensor_radius"] for k, v in per_seed.items()},
                                              "docs180": want["sensor_radius"]})

    # total energy equal across families (the docs' "same total food energy" claim)
    totals = {k: {s: v["total_energy"] for s, v in per.items()} for k, per in build.items()}
    flat = {k: sorted(set(v.values())) for k, v in totals.items()}
    check("equal_total_energy_across_families",
          all(len(x) == 1 for x in flat.values()) and len({x[0] for x in flat.values()}) == 1,
          flat)

    # paired(): identity properties
    a = np.array([3.0, 5.0, 4.0, 6.0, 7.0])
    b = np.array([1.0, 2.0, 2.0, 3.0, 4.0])
    p1 = R.paired(a, b)
    p2 = R.paired(a, b)
    shift = 2.5
    p3 = R.paired(a + shift, b)
    p4 = R.paired(a, a)
    check("paired_deterministic", p1 == p2, {"first": p1, "second": p2})
    check("paired_shift_identity",
          abs((p3["delta"] - p1["delta"]) - shift) < 1e-9 and
          abs((p3["ci"][0] - p1["ci"][0]) - shift) < 1e-9,
          {"delta_shift": p3["delta"] - p1["delta"], "expected": shift})
    check("paired_identical_arms_zero",
          abs(p4["delta"]) < 1e-12 and abs(p4["ci"][0]) < 1e-12 and abs(p4["ci"][1]) < 1e-12,
          p4)

    src = (ROOT / "scripts" / "l2real_neural_transfer.py").read_text(encoding="utf-8")
    resamples = None
    for tok in ("size=(20000", "size=(20000,"):
        if tok in src:
            resamples = 20000
    check("paired_resample_count_recorded", resamples == 20000,
          {"resamples": resamples, "note": "read from the source, not re-derived"})

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "target": "docs/180 families and paired statistic",
        "all_pass": all(c["pass"] for c in checks),
        "worlds": build,
        "totals": totals,
        "checks": checks,
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "preflight_worlds_20261107.json"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"], "->",
              json.dumps(c["detail"], ensure_ascii=False)[:180])
    print("ALL_PASS" if payload["all_pass"] else "NOT_ALL_PASS", f"({len(checks)} checks)")
    print("wrote", out)
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
