"""docs/1423 s4 item 3: the REVERSE CONTROL for the dual-arm gate.

A gate that only passes on its own data proves nothing.  This ablation restores
the FIRST version's verdict order (discrimination-inert checked BEFORE no-dose)
and re-judges the same committed units.  The gate must then FAIL the branch-level
backtest -- otherwise the branch backtest has no discriminating power.

Read-only: imports the gate, never modifies it.  Zero new band/world/life.
Output: results/dual_arm_ablation_1423.json
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
# The gate module already wraps stdout as UTF-8 on import; wrapping it a second
# time here closes the underlying buffer (ValueError on print).  Import only.
import dual_arm_precheck as G  # noqa: E402

OUT = ROOT / "results" / "dual_arm_ablation_1423.json"


def first_version_judge(total_claims, dose, demote, discrim, has_arm):
    """docs/1421 s3 as first written: discrim-inert AHEAD of no-dose."""
    if total_claims == 0 or not has_arm or demote is None:
        return G.U4
    if discrim is not None and discrim == 0:
        return G.U4
    if dose == 0:
        return G.U3
    if demote == 0:
        return G.U2
    return G.U1


def main():
    units, missing = G.load_units()
    rows = []
    for u in units:
        corrected = G.judge_unit(u["total_claims"], u["dose"],
                                 u["demote_diff_lives"], u["discrim_dose"],
                                 u["has_demote_arm"])[0]
        ablated = first_version_judge(u["total_claims"], u["dose"],
                                      u["demote_diff_lives"], u["discrim_dose"],
                                      u["has_demote_arm"])
        req = u.get("required_branch")
        rows.append({
            "id": u["id"], "dose": u["dose"], "required_branch": req,
            "corrected_order": corrected, "first_version_order": ablated,
            "corrected_matches_history": (req is None or corrected == req),
            "ablated_matches_history": (req is None or ablated == req),
        })
    mism_corrected = [r["id"] for r in rows if not r["corrected_matches_history"]]
    mism_ablated = [r["id"] for r in rows if not r["ablated_matches_history"]]

    s7_corrected = G.judge_unit(500, 0, 0, 0, True)[0]
    s7_ablated = first_version_judge(500, 0, 0, 0, True)

    # the ablation must break the gate; the corrected order must not
    discriminates = (len(mism_ablated) > 0 and len(mism_corrected) == 0
                     and s7_ablated == G.U4 and s7_corrected == G.U3)
    verdict = ("A1_ablation_breaks_gate" if discriminates
               else "A2_ablation_inert_gate_suspect")

    payload = {
        "prereg": "docs/1421 + docs/1422",
        "result_doc": "docs/1423 s4",
        "purpose": "reverse control: restore first-version order, gate must fail",
        "limits": "read-only import of the gate; zero new band/world/life; "
                  "no src change; gate NOT adopted and NOT wired",
        "inputs_missing": missing,
        "verdict": verdict,
        "branch_mismatches_corrected_order": mism_corrected,
        "branch_mismatches_first_version_order": mism_ablated,
        "S7_corrected": s7_corrected, "S7_first_version": s7_ablated,
        "rows": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("ABLATION:", verdict)
    print("  corrected order mismatches:", mism_corrected)
    print("  first-version mismatches :", mism_ablated)
    print("  S7 corrected/first-version:", s7_corrected, "/", s7_ablated)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())