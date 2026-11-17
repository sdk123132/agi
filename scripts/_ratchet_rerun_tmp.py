"""docs/1399: verify the bracket ratchet from archived update logs.

docs/1389 declared "after ratcheting, invalid bounds are irreversible; re-verify
if the world changes" but never tested it. docs/1396 showed the resulting static
fragility (95/160 fail at delta -0.5) without checking the mechanism.

Three propositions, all decided by exact comparison of logged endpoints (NO
tolerance, to avoid the docs/1387 mistake of loosening the same bound):
  C1 monotone shrink: lo non-decreasing AND hi non-increasing along upd_log
  C2 drift does not reset: endpoints identical across every TRIG_NOTE
  C3 terminal consistency: last upd_log entry == lo_final/hi_final

K2/K3 are deliberately kept reachable: if the bracket CAN re-open, the 1396
recommendation must be withdrawn rather than reinforced.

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
OUT = ROOT / "results" / "bracket_ratchet_verify_1399_rerun.json"


def main():
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra2 = j["lives"]["ra2"]
    if len(ra2) != 160:
        print("K5_device_error: n =", len(ra2))
        return 1

    c1_viol, c2_change, c3_mismatch = [], [], []
    no_updates = 0
    n_upd = n_trig = 0
    kinds = {}
    lo_ever_decreased = hi_ever_increased = 0

    for r in sorted(ra2, key=lambda x: (x["band"], x["family"], x["seed"])):
        b = r.get("bracket")
        if not b:
            print("K5_device_error: bracket missing")
            return 1
        log = b.get("upd_log") or []
        tag = {"band": r["band"], "family": r["family"], "seed": r["seed"]}
        if not log:
            no_updates += 1
        prev = None
        for e in log:
            n_upd += 1
            k = e.get("kind")
            kinds[k] = kinds.get(k, 0) + 1
            lo, hi = e.get("lo"), e.get("hi")
            if lo is None or hi is None:
                print("K5_device_error: endpoint missing in upd_log")
                return 1
            if prev is not None:
                plo, phi = prev
                if lo < plo:
                    lo_ever_decreased += 1
                    c1_viol.append(dict(tag, t=e.get("t"), kind=k,
                                        what="lo_decreased", prev=plo, now=lo))
                if hi > phi:
                    hi_ever_increased += 1
                    c1_viol.append(dict(tag, t=e.get("t"), kind=k,
                                        what="hi_increased", prev=phi, now=hi))
                if k == "TRIG_NOTE":
                    n_trig += 1
                    if lo != plo or hi != phi:
                        c2_change.append(dict(tag, t=e.get("t"),
                                              prev=[plo, phi], now=[lo, hi]))
            prev = (lo, hi)
        if log:
            last = log[-1]
            if last.get("lo") != b.get("lo_final") or last.get("hi") != b.get("hi_final"):
                c3_mismatch.append(dict(tag, last=[last.get("lo"), last.get("hi")],
                                        final=[b.get("lo_final"), b.get("hi_final")]))

    if c1_viol:
        verdict = "K2_can_reopen"
    elif c2_change:
        verdict = "K3_drift_resets"
    elif c3_mismatch:
        verdict = "K4_terminal_mismatch"
    else:
        verdict = "K1_ratchet_confirmed"

    res = {
        "docs": "1399", "date": "2026-11-15",
        "n_lives": len(ra2), "n_updates": n_upd, "n_trig_note_compared": n_trig,
        "update_kinds": kinds, "lives_with_no_updates": no_updates,
        "C1_monotone_violations": len(c1_viol),
        "C1_lo_decreased_events": lo_ever_decreased,
        "C1_hi_increased_events": hi_ever_increased,
        "C1_examples": c1_viol[:5],
        "C2_drift_reset_events": len(c2_change), "C2_examples": c2_change[:5],
        "C3_terminal_mismatches": len(c3_mismatch), "C3_examples": c3_mismatch[:5],
        "verdict": verdict,
        "comparison": "EXACT equality/inequality on logged floats; no tolerance introduced",
        "caveats": [
            "world r is constant 1.0 in this device; drift triggers come from other signals, "
            "so this verifies the ratchet IMPLEMENTATION, not behaviour under a changing r",
            "irreversibility may be deliberate design (v4 ratchet), not a defect",
            "does not repeat docs/1396's fragility readings; mechanism only",
        ],
        "implication": {
            "K1": "docs/1389's declared irreversibility becomes measured; docs/1396's "
                  "'solve re-opening first' recommendation gains mechanism-level support",
            "K2": "docs/1396's recommendation must be WITHDRAWN -- the bracket can re-open",
        },
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("updates", n_upd, "kinds", kinds, "| TRIG_NOTE compared", n_trig)
    print("C1 violations", len(c1_viol), "(lo decreased", lo_ever_decreased,
          ", hi increased", hi_ever_increased, ")")
    print("C2 drift reset events", len(c2_change), "| C3 terminal mismatches", len(c3_mismatch))
    print("lives with no updates", no_updates)
    return 0


if __name__ == "__main__":
    sys.exit(main())