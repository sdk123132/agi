"""FEASIBILITY PROBE ONLY — what does a SOUND sensor gate cost? Not a judgment run.

docs/948 §4's judgment already ran and is recorded as refuted. This probe changes no
src file and runs no world; it re-scores the SAME logged validation transitions with
the gate's certainty claims withdrawn, to size the next round.

Why certainty must be withdrawn: sensor_tolerance is identified only from BELOW
([0.336, inf) on 2193000). A certain hit needs d < r - tau for EVERY feasible
(r, tau); with tau.hi = inf that is never true. Same for a certain miss. gate_edges()
reads tau's LOWER bound, so it asserts certainty the counted evidence does not
license. The sound gate is "ambiguous" everywhere, and hazard k_lo = 0.

Structural note: hit at d forces tau >= d - r; miss at d forces tau >= r - d. Both
are lower bounds. No hit/miss outcome can ever bound tau from above, so this is a
property of the world, not an implementation slip that more data would cure.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner, transitions_from_log  # noqa: E402
from viability_agi.chain import mechanism as M  # noqa: E402

BANDS = ((2193000, "logs/chain_mech_2193000"), (2194000, "logs/chain_mech_2194000"))
TOL = 1e-9


def artifact(band):
    for name in (f"chain_mech_{band}_v040_20261112.json",
                 f"chain_mech_{band}_v040_20261112_backup.json"):
        p = ROOT / "results" / name
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8")), name
    raise SystemExit(f"no artifact for {band}")


def score(learner, transitions):
    errors = coverage = points = 0
    total = 0.0
    per_action = {}
    for t in transitions:
        b = learner.predict(t.pre, t.action)
        if b is None:
            continue
        coverage += 1
        w = M.width(b)
        total += w
        points += (w <= TOL)
        ok = M.holds(b, t.post)
        errors += (not ok)
        d = per_action.setdefault(t.action.kind.value, {"n": 0, "wrong": 0})
        d["n"] += 1
        d["wrong"] += (not ok)
    return {"coverage": coverage, "correct": coverage - errors, "errors": errors,
            "mean_width": round(total / max(1, coverage), 6),
            "point_fraction": round(points / max(1, coverage), 6),
            "per_action": per_action}


def sound_gate(obs, params):
    return "miss" if M.nearest_resource(obs) is None else "ambiguous"


def sound_hazards(obs, position, params):
    return (0, len(obs.visible_hazards))


def main() -> None:
    orig_gate, orig_haz = M.resource_gate, M.hazard_counts
    report = {}
    for band, logdir in BANDS:
        d, src = artifact(band)
        transitions = []
        for seed in range(band + 60, band + 100):
            p = ROOT / logdir / f"life_{seed}.jsonl"
            if p.exists():
                transitions.extend(transitions_from_log(p))

        M.resource_gate, M.hazard_counts = orig_gate, orig_haz
        as_run = score(MechLearner.from_dict(d["learner"]), transitions)

        M.resource_gate, M.hazard_counts = sound_gate, sound_hazards
        sound = score(MechLearner.from_dict(d["learner"]), transitions)
        M.resource_gate, M.hazard_counts = orig_gate, orig_haz

        tau = d["learner"]["params"]["sensor_tolerance"]
        report[band] = {
            "source_artifact": src, "validation_transitions": len(transitions),
            "sensor_tolerance": {"lo": tau["lo"], "hi": tau["hi"]},
            "tau_bounded_above": tau["hi"] is not None,
            "as_registered": as_run, "sound_gate_probe": sound,
            "errors_removed": as_run["errors"] - sound["errors"],
            "point_fraction_lost": round(as_run["point_fraction"] - sound["point_fraction"], 6),
            "mean_width_gained": round(sound["mean_width"] - as_run["mean_width"], 6),
        }
        print(f"=== band {band}  tau=[{tau['lo']:.6f}, {tau['hi']})")
        print("  as registered :", json.dumps({k: v for k, v in as_run.items()
                                               if k != "per_action"}, ensure_ascii=False))
        print("  sound gate    :", json.dumps({k: v for k, v in sound.items()
                                               if k != "per_action"}, ensure_ascii=False))
        print("  per_action sound:", json.dumps(sound["per_action"], ensure_ascii=False))

    out = ROOT / "results/chain_mech_sound_gate_probe_20261112.json"
    out.write_text(json.dumps({
        "note": "FEASIBILITY PROBE, not a judgment. No src changed, no world run. "
                "docs/948 judgment stands as refuted.",
        "bands": report,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()