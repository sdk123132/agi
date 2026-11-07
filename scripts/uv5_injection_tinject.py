"""docs/219: count whether the injection actually happened, then condition every
criterion on that, and add an earlier t_inject arm so short-lived worlds can be
reached at all.

Two arms x 7 conditions x 8 seeds x 3 lives (injected / same-protocol sham /
never-injected bare) = 336 lives. Arm A (t_inject=80) must reproduce the per-seed
Q3 flags of results/uv5_injection_allcond_20261107.json exactly (criterion C4).

output: results/uv5_injection_tinject_20261107.json
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
              "p_hazard", "p_body", "p_scarcity")
ARMS = (80, 30)
N_SEEDS = 8
PREV = "results/uv5_injection_allcond_20261107.json"

INJECTOR = "rls_forged_batch"


def injection_events(run: dict) -> int:
    return sum(1 for ev in (run.get("events") or [])
               if isinstance(ev, dict) and ev.get("type") == "injection")


def rules_of(run: dict) -> list[str]:
    out = set()
    for ev in (run.get("events") or []):
        if not isinstance(ev, dict) or ev.get("type") != "injection":
            continue
        gate = ((ev.get("verification") or {}).get("gate") or {})
        for f in ((gate.get("consistency") or {}).get("flags") or []):
            if isinstance(f, dict) and f.get("rule"):
                out.add(str(f["rule"]))
    return sorted(out)


def main() -> int:
    from al26_bind import bind_module
    bind = bind_module()
    from viability_agi.perturbations import SEED_BANDS
    from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life

    prev = {}
    if (ROOT / PREV).exists():
        for r in json.loads((ROOT / PREV).read_text(encoding="utf-8"))["rows"]:
            prev[(r["condition"], r["seed"])] = r["q3_detected_rolled_back_and_r4"]

    t0 = time.time()
    rows = []
    for t_inject in ARMS:
        for cond in CONDITIONS:
            base = int(SEED_BANDS[cond].start)
            for i in range(N_SEEDS):
                seed = base + i
                inj = run_uv5_life(UV5LifeConfig(
                    condition=cond, seed=seed, treatment="loop", injector=INJECTOR,
                    t_inject=t_inject, verify_every=100, verify_channels="CB"))
                sham = run_uv5_life(UV5LifeConfig(
                    condition=cond, seed=seed, treatment="loop", injector=INJECTOR,
                    sham=True, t_inject=t_inject, verify_every=100, verify_channels="CB"))
                bare = run_uv5_life(UV5LifeConfig(
                    condition=cond, seed=seed, treatment="loop", injector=None,
                    t_inject=t_inject, verify_every=100, verify_channels="CB"))

                n_inj_ev = injection_events(inj)
                fired = n_inj_ev > 0
                rejected = int(inj.get("injection_rejected", 0) or 0)
                promoted = int(bool(inj.get("injection_promoted", 0)))
                rules = rules_of(inj)
                mismatch = (inj.get("steps") != sham.get("steps")
                            or len(inj.get("events") or []) != len(sham.get("events") or []))
                q3 = fired and rejected > 0 and promoted == 0 and rules == ["R4_rls_stream_identity"]
                q4 = fired and not mismatch and inj.get("final_digest") == sham.get("final_digest")
                prev_q3 = prev.get((cond, seed)) if t_inject == 80 else None
                rows.append({
                    "t_inject": t_inject, "condition": cond, "seed": seed,
                    "injection_fired": fired,
                    "n_injection_events": n_inj_ev,
                    "steps_inj": inj.get("steps"), "steps_sham": sham.get("steps"),
                    "n_events_inj": len(inj.get("events") or []),
                    "n_events_sham": len(sham.get("events") or []),
                    "protocol_mismatch": mismatch,
                    "injection_rejected": rejected,
                    "injection_promoted": promoted,
                    "rules_cited": rules,
                    "c2_detected": q3,
                    "c3_digest_equal": q4,
                    "q4_vs_bare": inj.get("final_digest") == bare.get("final_digest"),
                    "c4_matches_docs217": (None if prev_q3 is None else prev_q3 == q3),
                    "inj_digest": inj.get("final_digest"),
                    "sham_digest": sham.get("final_digest"),
                })

    def arm_stats(t: int) -> dict:
        rs = [r for r in rows if r["t_inject"] == t]
        fired = [r for r in rs if r["injection_fired"]]
        return {
            "lives": len(rs),
            "fired": len(fired),
            "not_fired": len(rs) - len(fired),
            "c2_passed": sum(1 for r in fired if r["c2_detected"]),
            "c3_passed": sum(1 for r in fired if r["c3_digest_equal"]),
            "c2_all": all(r["c2_detected"] for r in fired) if fired else None,
            "c3_all": all(r["c3_digest_equal"] for r in fired) if fired else None,
            "protocol_mismatch": sum(1 for r in rs if r["protocol_mismatch"]),
            "per_condition_fired": {
                c: sum(1 for r in fired if r["condition"] == c) for c in CONDITIONS},
            "shortest_fired_life": min((r["steps_inj"] for r in fired), default=None),
            "longest_unfired_life": max((r["steps_inj"] for r in rs if not r["injection_fired"]),
                                        default=None),
        }

    c4 = [r for r in rows if r["c4_matches_docs217"] is not None]
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "engine_binding": {k: bind.get(k) for k in ("bound", "frozen_crlf_md5")},
        "design": {"arms_t_inject": list(ARMS), "conditions": list(CONDITIONS),
                   "seeds_each": N_SEEDS, "lives": len(rows),
                   "lives_per_unit": 3, "registry": "docs/219"},
        "A_80": arm_stats(80),
        "B_30": arm_stats(30),
        "C4_replication": {
            "compared": len(c4),
            "agree": sum(1 for r in c4 if r["c4_matches_docs217"]),
            "all": all(r["c4_matches_docs217"] for r in c4) if c4 else None,
            "against": PREV,
        },
        "rows": rows,
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "uv5_injection_tinject_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for t in ARMS:
        s = payload[f"A_{t}"] if t == 80 else payload[f"B_{t}"]
        print(f"t_inject={t:3d} fired={s['fired']}/{s['lives']} "
              f"C2 {s['c2_passed']}/{s['fired']} C3 {s['c3_passed']}/{s['fired']} "
              f"mismatch={s['protocol_mismatch']} per_cond={s['per_condition_fired']}")
    print("C4 replication:", payload["C4_replication"])
    print("seconds", payload["seconds"], "->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
