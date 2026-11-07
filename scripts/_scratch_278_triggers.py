"""docs/278 verify: does the selector ever restart on the mixed family?

Runs a few lives and counts det_log triggers, to distinguish "selector equals
nocap because it never fires" from "equals by coincidence".

output: results/mixed_dir_triggers_20261108.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAMILY = "M1_alternating"
BANDS = (973_680, 973_760)
SEEDS = 4
PERIOD, LOW, HIGH = 40, 1.0, 1.6


def mixed_traj(horizon=300):
    traj, changes, level = [], {}, LOW
    while len(traj) < horizon:
        traj.extend([level] * PERIOD)
        changes[f"t{len(changes) + 1}"] = len(traj) - 1
        level = HIGH if level == LOW else LOW
    return traj[:horizon], changes


def main() -> int:
    from viability_agi.al48sel import al50_agent as P

    orig = P.truth_of

    def patched(family, b, s):
        return mixed_traj() if family == FAMILY else orig(family, b, s)

    P.truth_of = patched
    rows = []
    try:
        for band in BANDS:
            for i in range(SEEDS):
                seed = band + i
                rec = P.run_job({"arm": "selector", "family": FAMILY,
                                 "band": band, "seed": seed})
                det = rec.get("det_log") or []
                trig = [d for d in det if isinstance(d, dict) and d.get("trigger")]
                rows.append({"band": band, "seed": seed, "steps": rec["steps"],
                             "survived": rec["survived"],
                             "det_entries": len(det), "triggers": len(trig),
                             "charges": (rec.get("changes") or {})})
    finally:
        P.truth_of = orig

    payload = {"family": FAMILY, "period": PERIOD, "levels": [LOW, HIGH],
               "lives": len(rows), "rows": rows,
               "total_triggers": sum(r["triggers"] for r in rows)}
    out = ROOT / "results" / "mixed_dir_triggers_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(f"band {r['band']} seed {r['seed']} steps={r['steps']} "
              f"det={r['det_entries']} triggers={r['triggers']} changes={r['charges']}")
    print("total triggers", payload["total_triggers"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
