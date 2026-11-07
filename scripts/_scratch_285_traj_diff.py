"""docs/285 diag: if selector never triggers, why does it differ from rls_nocap?

Runs both arms on two down-family seeds and compares the trajectory and sampling
records. Zero triggers plus differing trajectories would mean the gain comes from
sampling policy, not from restarts.

output: results/selector_vs_nocap_traj_20261108.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAM = "G1_step_down_big"
BAND = 973_520
SEEDS = (973_520, 973_521)


def sig(rec):
    plan = [round(float(v), 9) for v in (rec.get("traj_plan") or [])]
    move = [round(float(v), 9) for v in (rec.get("traj_move") or [])]
    blob = json.dumps({"plan": plan, "move": move}).encode()
    return hashlib.md5(blob).hexdigest(), len(plan), rec.get("steps")


def main() -> int:
    from viability_agi.al48sel import al50_agent as P

    rows = []
    for seed in SEEDS:
        out = {"seed": seed}
        for arm in ("selector", "rls_nocap"):
            rec = P.run_job({"arm": arm, "family": FAM, "band": BAND, "seed": seed})
            det = rec.get("det_log") or []
            trig = sum(1 for d in det if isinstance(d, dict) and d.get("trigger"))
            h, nplan, steps = sig(rec)
            out[arm] = {"md5": h, "plan_len": nplan, "steps": steps,
                        "triggers": trig, "det": len(det),
                        "sample_log_len": len(rec.get("sample_log") or [])}
        out["identical"] = out["selector"]["md5"] == out["rls_nocap"]["md5"]
        rows.append(out)

    payload = {"family": FAM, "band": BAND, "rows": rows}
    out = ROOT / "results" / "selector_vs_nocap_traj_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(f"seed {r['seed']}: selector md5={r['selector']['md5'][:8]} "
              f"trig={r['selector']['triggers']} samples={r['selector']['sample_log_len']} | "
              f"nocap md5={r['rls_nocap']['md5'][:8]} samples={r['rls_nocap']['sample_log_len']} "
              f"| identical={r['identical']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
