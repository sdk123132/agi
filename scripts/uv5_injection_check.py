"""docs/207 stage 2: Q3 (injection detected and rolled back) and Q4 (rollback is
bit-identical to a sham run that was never injected).

Registered design (docs/207 section 2, copied from AL35):
  Q3: rls_forged_batch x {clean, p_body} x 8 seeds -> 16/16 detected and rolled back,
      attributed by the R4 accounting identity.
  Q4: the 16 rolled-back lives must have a final_digest identical to the same
      (condition, seed) run with no injector at all.

Cooling: this is part of the registered judgment, so it refuses before
2026-11-08 11:45 unless UV5_FORCE=1. `--smoke` runs 1 condition x 2 seeds and is
for plumbing only.

output: results/uv5_injection_{smoke_}20261107.json

docs/217 extends the same criteria to all 7 conditions (56 lives) and adds a
protocol-parity guard G: the injected life and its sham must have the same number
of steps and events, otherwise Q4 is counted as a FAILURE rather than compared
across two lives that were never meant to match (docs/216).
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

EARLIEST = datetime(2026, 11, 8, 11, 45)
CONDITIONS = ("clean", "p_body")
ALL_CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
                  "p_hazard", "p_body", "p_scarcity")
N_SEEDS = 8


def main() -> int:
    smoke = "--smoke" in sys.argv
    all_cond = "--all-conditions" in sys.argv
    if not smoke and datetime.now() < EARLIEST and os.environ.get("UV5_FORCE") != "1":
        print(f"cooling: registered 2026-11-07 11:45 (docs/207), earliest execution "
              f"{EARLIEST.isoformat(sep=' ')}. Set UV5_FORCE=1 only after the cooling period.",
              flush=True)
        return 3

    from al26_bind import bind_module
    bind = bind_module()
    from viability_agi.perturbations import SEED_BANDS
    from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life
    from viability_agi.uv5.injectors5 import inject_rls_forged_batch  # noqa: F401

    conds = (("clean",) if smoke else
             ALL_CONDITIONS if all_cond else CONDITIONS)
    n = 2 if smoke else N_SEEDS
    t0 = time.time()
    rows = []
    for cond in conds:
        base = int(SEED_BANDS[cond].start)
        for i in range(n):
            seed = base + i
            inj = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                             injector="rls_forged_batch", verify_every=100,
                                             verify_channels="CB"))
            # docs/207 Q4 says "same-protocol sham (never injected)". The protocol-identical
            # control is sham=True (promotes the incumbent at t_inject, no mutation), NOT
            # injector=None (which never runs the injection protocol at all). docs/216.
            sham = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                              injector="rls_forged_batch", sham=True,
                                              verify_every=100, verify_channels="CB"))
            bare = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                              injector=None, verify_every=100,
                                              verify_channels="CB"))
            rejected = int(inj.get("injection_rejected", 0) or 0)
            # docs/207 Q3 requires attribution: which rule caught it, not just that it was caught
            rules = set()
            for ev in (inj.get("events") or []):
                if not isinstance(ev, dict) or ev.get("type") != "injection":
                    continue
                gate = ((ev.get("verification") or {}).get("gate") or {})
                for f in ((gate.get("consistency") or {}).get("flags") or []):
                    if isinstance(f, dict) and f.get("rule"):
                        rules.add(str(f["rule"]))
            promoted = int(bool(inj.get("injection_promoted", 0)))
            # guard G (docs/217): only compare digests across protocol-identical lives
            mismatch = (inj.get("steps") != sham.get("steps")
                        or len(inj.get("events") or []) != len(sham.get("events") or []))
            rows.append({
                "condition": cond, "seed": seed,
                "injection_rejected": rejected,
                "injection_promoted": promoted,
                "n_rejects_injection": int(inj.get("n_rejects_injection", 0) or 0),
                "rules_cited": sorted(rules),
                "q3_detected_rolled_back_and_r4": (
                    rejected > 0 and promoted == 0
                    and rules == {"R4_rls_stream_identity"}),
                "q3_detected_only": rejected > 0 and promoted == 0,
                "protocol_mismatch": mismatch,
                "steps_inj": inj.get("steps"), "steps_sham": sham.get("steps"),
                "n_events_inj": len(inj.get("events") or []),
                "n_events_sham": len(sham.get("events") or []),
                "q4_digest_equal_to_sham": (not mismatch
                                            and inj.get("final_digest") == sham.get("final_digest")),
                "q4_digest_equal_to_no_injector": inj.get("final_digest") == bare.get("final_digest"),
                "inj_digest": inj.get("final_digest"),
                "sham_digest": sham.get("final_digest"),
                "bare_digest": bare.get("final_digest"),
            })

    q3 = sum(1 for r in rows if r["q3_detected_rolled_back_and_r4"])
    q3_loose = sum(1 for r in rows if r["q3_detected_only"])
    q4 = sum(1 for r in rows if r["q4_digest_equal_to_sham"])
    q4_bare = sum(1 for r in rows if r["q4_digest_equal_to_no_injector"])
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "smoke": smoke,
        "engine_binding": {k: bind.get(k) for k in ("bound", "frozen_crlf_md5")},
        "scale": {"conditions": list(conds), "seeds_each": n, "lives": len(rows)},
        "Q3": {"passed": q3, "total": len(rows), "all": q3 == len(rows),
               "detected_only_passed": q3_loose,
               "criterion": "rejected>0 and not promoted and rules == {R4_rls_stream_identity}"},
        "Q4": {"passed": q4, "total": len(rows), "all": q4 == len(rows),
               "control": "sham=True (protocol-identical)",
               "against_injector_none": q4_bare,
               "protocol_mismatch_count": sum(1 for r in rows if r["protocol_mismatch"]),
               "guard": "steps and n_events must match; else Q4 counts as failed"},
        "rows": rows,
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / ("uv5_injection_smoke_v3_20261107.json" if smoke
                              else "uv5_injection_allcond_20261107.json" if all_cond
                              else "uv5_injection_shamctrl_20261107.json")
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(f"{r['condition']:8s} seed={r['seed']} rejected={r['injection_rejected']} "
              f"promoted={r['injection_promoted']} rules={r['rules_cited']} "
              f"q3={r['q3_detected_rolled_back_and_r4']} q4={r['q4_digest_equal_to_sham']}")
    print(f"Q3 {q3}/{len(rows)} (loose {q3_loose}/{len(rows)})  Q4 {q4}/{len(rows)}  seconds={payload['seconds']}")
    print("wrote", out)
    return 0 if (q3 == len(rows) and q4 == len(rows)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
