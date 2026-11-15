"""Locate every residual v0.4 validation error and say which term caused it.

Offline: reads the band artifact's learner plus the logged transitions. No worlds
are run. docs/948 §6.6 pre-committed that if the confirmation band shows events
beyond the fitted sensor tolerance, the honest sentence is "tau needs online
widening", not "the mechanism is better". This checks that prediction directly.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner, transitions_from_log  # noqa: E402
from viability_agi.chain.mechanism import holds, width  # noqa: E402

BANDS = ((2193000, "logs/chain_mech_2193000"), (2194000, "logs/chain_mech_2194000"))


def artifact(band):
    for name in (f"chain_mech_{band}_v040_20261112.json",
                 f"chain_mech_{band}_v040_20261112_backup.json"):
        p = ROOT / "results" / name
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8")), name
    raise SystemExit(f"no artifact for {band}")


def main() -> None:
    report = {}
    for band, logdir in BANDS:
        d, src = artifact(band)
        learner = MechLearner.from_dict(d["learner"])
        params = learner.params
        tau = params.get("sensor_tolerance")
        rad = params.get("interaction_radius")
        hit = params.get("gate_hit_edge")
        miss = params.get("gate_miss_edge")
        rows = []
        for seed in range(band + 60, band + 100):
            p = ROOT / logdir / f"life_{seed}.jsonl"
            if not p.exists():
                continue
            for t in transitions_from_log(p):
                b = learner.predict(t.pre, t.action)
                if b is None or holds(b, t.post):
                    continue
                info = t.info or {}
                elo, ehi = b["energy"]
                ilo, ihi = b["integrity"]
                rows.append({
                    "seed": seed, "step": t.anchor.step if t.anchor else None,
                    "action": t.action.kind.value,
                    "pre_energy": round(t.pre.energy, 6),
                    "post_energy": round(t.post.energy, 6),
                    "post_integrity": round(t.post.integrity, 6),
                    "predicted_energy": [round(elo, 6), round(ehi, 6)],
                    "predicted_integrity": [round(ilo, 6), round(ihi, 6)],
                    "failed_axis": [a for a, ok in (
                        ("energy", elo - 1e-9 <= t.post.energy <= ehi + 1e-9),
                        ("integrity", ilo - 1e-9 <= t.post.integrity <= ihi + 1e-9))
                        if not ok],
                    "width": round(width(b), 6),
                    "consumed": info.get("consumed_resource_id"),
                    "info_keys": sorted(info),
                })
        report[band] = {
            "source_artifact": src,
            "sensor_tolerance_lo": tau.lo, "sensor_tolerance_hi": tau.hi,
            "interaction_radius": [rad.lo, rad.hi],
            "gate_hit_edge": hit.lo, "gate_miss_edge": miss.lo,
            "n_errors": len(rows), "errors": rows,
            "by_action": {},
        }
        for r in rows:
            report[band]["by_action"][r["action"]] = \
                report[band]["by_action"].get(r["action"], 0) + 1
        print(f"=== band {band} ({src}) errors={len(rows)} "
              f"tau_lo={tau.lo:.6f} r={rad.lo:.6f} hit={hit.lo:.6f} miss={miss.lo:.6f}")
        print("   by_action", report[band]["by_action"])
        for r in rows:
            print("   ", json.dumps(r, ensure_ascii=False))

    out = ROOT / "results/chain_mech_residual_errors_20261112.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()