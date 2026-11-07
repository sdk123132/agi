"""docs/284: does the selector trigger at all on AL50's single-step families?

Four lives each on the up and down families; counts det_log triggers. Disambiguates
'NO-VALUE because the detector stays silent' from 'NO-VALUE because the change does
not alter behaviour'.

output: results/al50_up_trigger_check_20261108.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAMS = ("G1_step_up_big", "G1_step_down_big")
BAND = 973_680
N = 4


def main() -> int:
    from viability_agi.al48sel import al50_agent as P

    rows = []
    for fam in FAMS:
        for i in range(N):
            seed = BAND + i
            rec = P.run_job({"arm": "selector", "family": fam, "band": BAND, "seed": seed})
            det = rec.get("det_log") or []
            trig = [d for d in det if isinstance(d, dict) and d.get("trigger")]
            rows.append({"family": fam, "seed": seed, "steps": rec["steps"],
                         "det_entries": len(det), "triggers": len(trig),
                         "first_trigger_t": (trig[0].get("t") if trig else None)})

    agg = {}
    for fam in FAMS:
        rs = [r for r in rows if r["family"] == fam]
        agg[fam] = {"lives": len(rs),
                    "triggers_total": sum(r["triggers"] for r in rs),
                    "det_entries_total": sum(r["det_entries"] for r in rs)}
    payload = {"band": BAND, "lives": len(rows), "rows": rows, "by_family": agg}
    out = ROOT / "results" / "al50_up_trigger_check_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(f"{r['family']:20s} seed {r['seed']} det={r['det_entries']:3d} "
              f"trig={r['triggers']} first_t={r['first_trigger_t']}")
    for fam, a in agg.items():
        print(fam, a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
