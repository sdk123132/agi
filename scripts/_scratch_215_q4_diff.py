"""Why did Q4 fail? Diff the end-of-life carrier state of an injected life against
the never-injected sham, on the exact (p_body, seed) pairs docs/214 flagged.

Method: run_uv5_life does not hand back the agent, so `_make_agent` is wrapped to keep
a reference; after the life ends, capture_uv5(agent) gives a UV5Snapshot and
uv5_snapshot_diff gives the field-level difference. No module is modified.

Controls: the three failing seeds (900/905/907) plus two passing ones (901/902) and
clean 0/1, so the diff can be read against a known-equal case.

output: results/q4_diff_20261107.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

from al26_bind import bind_module  # noqa: E402

BIND = bind_module()

from viability_agi.perturbations import SEED_BANDS  # noqa: E402
import viability_agi.uv5.loop_uv5 as loop  # noqa: E402
from viability_agi.uv5.uv5_snapshot import capture_uv5, uv5_snapshot_diff  # noqa: E402

_orig_make = loop._make_agent


def _capturing_make(cfg, agent_kwargs):
    agent = _orig_make(cfg, agent_kwargs)
    _capturing_make.last = agent
    return agent


loop._make_agent = _capturing_make

CASES = [("p_body", 900), ("p_body", 905), ("p_body", 907),   # Q4 failed
         ("p_body", 901), ("p_body", 902),                    # Q4 passed
         ("clean", 0), ("clean", 1)]                          # Q4 passed


def run(cond: str, seed: int, injector) -> dict:
    cfg = loop.UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                             injector=injector, verify_every=100, verify_channels="CB")
    r = loop.run_uv5_life(cfg)
    snap = capture_uv5(_capturing_make.last)
    return {"row": {k: r.get(k) for k in ("steps", "survived", "final_digest",
                                          "injection_rejected", "injection_promoted")},
            "snap": snap}


def main() -> int:
    out_rows = []
    for cond, seed in CASES:
        inj = run(cond, seed, "rls_forged_batch")
        sham = run(cond, seed, None)
        diff = uv5_snapshot_diff(inj["snap"], sham["snap"])
        digest_equal = inj["row"]["final_digest"] == sham["row"]["final_digest"]
        out_rows.append({
            "condition": cond, "seed": seed,
            "digest_equal": digest_equal,
            "inj_digest": inj["row"]["final_digest"][:16],
            "sham_digest": sham["row"]["final_digest"][:16],
            "diff_fields": sorted(diff.keys()) if isinstance(diff, dict) else None,
            "diff": diff if isinstance(diff, dict) else str(diff)[:400],
        })

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "what": "field-level diff of end-of-life state: injected vs sham",
        "engine_binding": {k: BIND.get(k) for k in ("bound", "frozen_crlf_md5")},
        "cases": out_rows,
    }
    out = ROOT / "results" / "q4_diff_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for r in out_rows:
        print(f"{r['condition']:7s} seed={r['seed']} digest_equal={r['digest_equal']} "
              f"diff_fields={r['diff_fields']}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
