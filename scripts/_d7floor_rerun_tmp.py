"""docs/1395: D7 floor probe -- how far must r drift before a fixed prior fails?

docs/1394 §4(ii) requires a floor check BEFORE spending a band on E-H7-2: if the
per-resource radius distribution is too narrow, the no-bracket arm (C) and the
bracket arm (B) cannot differ and the experiment has no headroom.

Method: take RA2's archived FINAL brackets (no agent rerun) and ask, for a
counterfactual true radius r' = 1.0 + delta, whether
  * the fixed prior [0.5, 6.0] fails to contain r'
  * the learned bracket [lo_final, hi_final] fails to contain r'
The difference is the bracket's potential value space. If the learned bracket
fails MORE often, narrowing has made it MORE fragile -- an adverse direction that
must be reported, not hidden.

Truth r' is given directly by delta, never derived from the bracket endpoints
(the docs/1387 lesson about comparators built from the measurand).

FUNDAMENTAL LIMIT: agent behaviour is held fixed. In a real r-free world the
agent would observe and probe differently and keep learning. This probe answers
only "if the agent still held its old bracket while the world's r moved, would it
fail", NOT "can the agent learn the new r in time".

Zero new band, zero new world, zero new lives; inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
OUT = ROOT / "results" / "d7_floor_probe_1395_rerun.json"
PRIOR = (0.5, 6.0)
DELTAS = (0.0, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 1.0, -1.0, 2.0, -2.0)


def main():
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra2 = j["lives"]["ra2"]
    if len(ra2) != 160:
        print("P4_device_error: n =", len(ra2))
        return 1
    r0 = float(j["meta"]["r_true"])
    brackets = []
    for r in sorted(ra2, key=lambda x: (x["band"], x["family"], x["seed"])):
        b = r.get("bracket")
        if not b or "lo_final" not in b or "hi_final" not in b:
            print("P4_device_error: bracket field missing")
            return 1
        brackets.append((b["lo_final"], b["hi_final"]))

    rows = []
    for d in DELTAS:
        rt = r0 + d
        prior_fail = sum(1 for _ in brackets if not (PRIOR[0] <= rt <= PRIOR[1]))
        # bracket failure is per-life (each life has its own learned bracket)
        brk_fail = sum(1 for lo, hi in brackets if not (lo <= rt <= hi))
        rows.append({"delta": d, "r_true_counterfactual": rt,
                     "fixed_prior_fail": prior_fail,
                     "learned_bracket_fail": brk_fail,
                     "bracket_advantage": prior_fail - brk_fail})

    headroom = [x for x in rows if x["fixed_prior_fail"] > 0 and x["bracket_advantage"] > 0]
    fragile = [x for x in rows if x["learned_bracket_fail"] > x["fixed_prior_fail"]]
    all_zero = all(x["fixed_prior_fail"] == 0 and x["learned_bracket_fail"] == 0 for x in rows)

    if all_zero:
        verdict = "P3_no_headroom"
    elif headroom:
        verdict = "P1_headroom_exists"
    elif fragile:
        verdict = "P2_bracket_more_fragile"
    else:
        verdict = "P3_no_headroom"

    res = {
        "docs": "1395", "date": "2026-11-15",
        "n_lives": len(brackets), "r_true_base": r0, "fixed_prior": list(PRIOR),
        "rows": rows,
        "deltas_with_headroom": [x["delta"] for x in headroom],
        "deltas_where_bracket_more_fragile": [x["delta"] for x in fragile],
        "verdict": verdict,
        "fundamental_limit": "agent behaviour held fixed; this does NOT test whether the "
                             "agent can learn a changed r in time, only whether an old "
                             "bracket would fail",
        "caveats": [
            "counterfactual offset applied to archived final brackets; no agent rerun",
            "truth r' given directly by delta, independent of bracket endpoints",
            "narrowing the bracket (median width 1.4663 vs prior 5.5) necessarily raises "
            "sensitivity to radius drift -- fragility is an expected cost, reported here",
            "floor check only; NOT the three-arm experiment; no band spent",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print(" delta   r'    prior_fail  bracket_fail  advantage")
    for x in rows:
        print("  %+5.2f  %5.2f      %3d          %3d         %+4d"
              % (x["delta"], x["r_true_counterfactual"], x["fixed_prior_fail"],
                 x["learned_bracket_fail"], x["bracket_advantage"]))
    print("headroom deltas", res["deltas_with_headroom"])
    print("fragile deltas", res["deltas_where_bracket_more_fragile"])
    return 0


if __name__ == "__main__":
    sys.exit(main())