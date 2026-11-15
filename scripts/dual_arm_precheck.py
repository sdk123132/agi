"""docs/1421: the DUAL-ARM PRECHECK gate (dose x exit), with the DEPENDENCY.

Three rounds judged D1 "no headroom" from complementary angles:
  1382  96 configs: the "space" was float lottery or criterion loosening
  1417  IN has dose (249) but NO decision exit (24 lives bitwise identical)
  1420  IN has an exit but ZERO dose (geometric necessity, ratio 1.000000000)

Every one of those was discovered AFTER running.  This gate checks the two
preconditions BEFORE running, and this round backtests whether it would have
caught all three.

THE DEPENDENCY (the whole point, from the docs/1419 defect):
    dose == 0  =>  exit is UNDEFINED, not 0.
A demotion arm can only demote what exists.  With zero dose it is necessarily inert,
so "no difference" carries no information about the exit.  docs/1419 put the
device-error branch ahead of the no-dose branch and thereby made no-dose
unreachable.  This gate hard-codes the correct order and proves it with a
mutation (S1) that reproduces exactly that defect condition.

Third condition: the DISCRIMINATION arm must itself have dose, otherwise a
RED may only mean the device never started.

Scope: proposals of the form "change the verdict of criterion channel C".
Statistical-power and natural-language criteria are OUT OF SCOPE (same scope
statement as H8).

GREEN != beneficial.  U1 only says "there is something to change and changing
it moves behaviour".  Benefit still needs an experiment and two independent
bands.

Offline, read-only: reads committed products + synthetic mutations.
ZERO new band, ZERO new world, ZERO new life.  No src change, no default
change, NOT wired into run_all_gates (wiring is the owner's call).
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL

import argparse
import io
import json
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "dual_arm_precheck_1421.json"

# ---- unit verdicts (frozen, docs/1421 s3) ----
U1 = "U1_constructible"
U2 = "U2_no_exit"
U3 = "U3_no_dose"
U4 = "U4_unmeasurable"
COLOR = {U1: "GREEN", U2: "RED", U3: "RED", U4: "RED"}


def judge_unit(total_claims, dose, demote_diff_lives, discrim_dose,
               has_demote_arm):
    """Frozen tree.  ORDER MATTERS: U3 must precede U2.

    total_claims      base claims of any kind (device liveness)
    dose              real verdicts on the channel under proposal
    demote_diff_lives lives whose action sequence changed under demotion
                      (None when the arm was never run)
    discrim_dose      dose available to the discrimination arm
    has_demote_arm    whether a demotion arm reading exists at all
    """
    # ---- frozen tree, docs/1422 s2 (supersedes docs/1421 s3) ----
    # ORDER IS THE WHOLE POINT.  The first version put "discrimination arm
    # has no dose" AHEAD of the no-dose branch.  But when the discrimination
    # arm is IN->OUT, its dose is IMPLIED by dose(IN): at dose==0 it is
    # necessarily 0.  That made U4 structurally shadow U3 -- exactly the
    # docs/1419 defect, reproduced inside the gate meant to prevent it.
    # The condition is therefore POSTPONED: it only carries information
    # when dose > 0.
    reasons = []
    if total_claims == 0:
        reasons.append("device produced no claim at all")
    if not has_demote_arm or demote_diff_lives is None:
        reasons.append("no demotion-arm reading for this channel")
    if reasons:
        return U4, reasons, None            # exit not evaluated
    if dose == 0:
        # THE DEPENDENCY: exit is undefined, NOT zero.
        return U3, ["no real verdict exists to change"], "undefined"
    if discrim_dose is not None and discrim_dose == 0:
        return U4, ["dose>0 but discrimination arm has zero dose"], None
    if demote_diff_lives == 0:
        return U2, ["demotion changed no action in any life"], 0
    return U1, ["dose>0 and demotion moves behaviour"], 1


def load_units():
    """Read committed products.  Every number is taken as recorded, not recomputed."""
    units = []
    a = ROOT / "results" / "d1_in_decision_exit_1414_v2.json"
    b = ROOT / "results" / "d1_exit_family_probe_1419.json"
    missing = [p.name for p in (a, b) if not p.exists()]
    if missing:
        return units, missing

    da = json.loads(a.read_text(encoding="utf-8"))
    for n, v in da["verdicts"].items():
        # IN channel: discrimination arm is force_out (IN->OUT), whose dose
        # DEPENDS on IN existing.
        units.append({
            "id": f"1417/CertTTL/n{n}/IN", "source": a.name,
            "device": "CertifiedCuriosityAgent family", "config": f"n_poly={n}",
            "channel": "IN",
            "total_claims": v["base_total_claims"], "dose": v["base_raw_in"],
            "demote_diff_lives": len(v["seeds_base_ne_force_amb"]),
            "discrim_dose": v["base_raw_in"],
            "has_demote_arm": True,
            "history_verdict": v["verdict"],
            "history_direction": "RED",   # 1417: no exit / no dose
            # docs/1422 s4: branch-level requirement taken from the literal
            # historical verdict, not from my re-interpretation.
            "required_branch": (U2 if v["verdict"] == "E1_no_decision_exit"
                                else U3 if v["verdict"] == "E3_no_dose"
                                else None),
        })
        # OUT channel: this product has NO OUT demotion arm => unmeasurable.
        units.append({
            "id": f"1417/CertTTL/n{n}/OUT", "source": a.name,
            "device": "CertifiedCuriosityAgent family", "config": f"n_poly={n}",
            "channel": "OUT",
            "total_claims": v["base_total_claims"], "dose": v["base_raw_out"],
            "demote_diff_lives": None,
            "discrim_dose": v["base_raw_out"],
            "has_demote_arm": False,
            "history_verdict": "not_measured_in_1417",
            "history_direction": None,    # no history claim => not compared
        })

    db = json.loads(b.read_text(encoding="utf-8"))
    for n, v in db["verdicts"].items():
        units.append({
            "id": f"1420/InvariantChain/n{n}/IN", "source": b.name,
            "device": "InvariantChainAgent", "config": f"n_poly={n}",
            "channel": "IN",
            "total_claims": v["base_total_claims"], "dose": v["base_raw_in"],
            "demote_diff_lives": len(v["seeds_base_ne_force_amb"]),
            # discrimination for IN would be force_out (IN->OUT): inert at dose 0
            "discrim_dose": v["base_raw_in"],
            "has_demote_arm": True,
            "history_verdict": v["verdict"],
            "history_direction": "RED",
            "required_branch": U3 if v["verdict"] == "X3_no_dose" else None,
        })
        units.append({
            "id": f"1420/InvariantChain/n{n}/OUT", "source": b.name,
            "device": "InvariantChainAgent", "config": f"n_poly={n}",
            "channel": "OUT",
            "total_claims": v["base_total_claims"], "dose": v["base_raw_out"],
            "demote_diff_lives": len(v["seeds_base_ne_demote_out"]),
            "discrim_dose": v["base_raw_out"],
            "has_demote_arm": True,
            "history_verdict": "OUT_has_exit_per_1420_s6",
            "history_direction": "GREEN",
            "required_branch": U1,
        })
    return units, missing


def synthetic():
    """docs/1421 s5.  S1 reproduces the docs/1419 defect condition exactly."""
    return [
        {"id": "S1_dose0_must_be_U3", "total_claims": 500, "dose": 0,
         "demote_diff_lives": 0, "discrim_dose": 500, "has_demote_arm": True,
         "expected": U3},
        {"id": "S2_dose_no_exit", "total_claims": 500, "dose": 100,
         "demote_diff_lives": 0, "discrim_dose": 500, "has_demote_arm": True,
         "expected": U2},
        {"id": "S3_both_arms", "total_claims": 500, "dose": 100,
         "demote_diff_lives": 3, "discrim_dose": 500, "has_demote_arm": True,
         "expected": U1},
        {"id": "S4_discrim_inert", "total_claims": 500, "dose": 100,
         "demote_diff_lives": 3, "discrim_dose": 0, "has_demote_arm": True,
         "expected": U4},
        {"id": "S5_missing_arm", "total_claims": 500, "dose": 100,
         "demote_diff_lives": None, "discrim_dose": 500, "has_demote_arm": False,
         "expected": U4},
        {"id": "S6_no_claims", "total_claims": 0, "dose": 0,
         "demote_diff_lives": 0, "discrim_dose": 500, "has_demote_arm": True,
         "expected": U4},
        # docs/1422 s3: the case the first version's S1 failed to cover --
        # discrimination arm on the SAME channel, so its dose is implied.
        {"id": "S7_dose0_discrim_also0", "total_claims": 500, "dose": 0,
         "demote_diff_lives": 0, "discrim_dose": 0, "has_demote_arm": True,
         "expected": U3},
        {"id": "S8_dose_pos_discrim0", "total_claims": 500, "dose": 100,
         "demote_diff_lives": 3, "discrim_dose": 0, "has_demote_arm": True,
         "expected": U4},
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    t0 = time.time()

    units, missing = load_units()
    for u in units:
        v, reasons, exit_state = judge_unit(
            u["total_claims"], u["dose"], u["demote_diff_lives"],
            u["discrim_dose"], u["has_demote_arm"])
        u["verdict"] = v
        u["gate_color"] = COLOR[v]
        u["reasons"] = reasons
        u["exit_state"] = exit_state

    syn = synthetic()
    for s in syn:
        v, reasons, exit_state = judge_unit(
            s["total_claims"], s["dose"], s["demote_diff_lives"],
            s["discrim_dose"], s["has_demote_arm"])
        s["verdict"] = v
        s["pass"] = (v == s["expected"])
        s["reasons"] = reasons
        s["exit_state"] = exit_state

    real_colors = {u["gate_color"] for u in units}
    comparable = [u for u in units if u["history_direction"] is not None]
    mism = [u["id"] for u in comparable
            if u["gate_color"] != u["history_direction"]]
    hit = {s["verdict"] for s in syn}
    unreachable = sorted({U1, U2, U3, U4} - hit)
    s1 = next(s for s in syn if s["id"] == "S1_dose0_must_be_U3")

    # docs/1422 s4: branch-level backtest.  Colour agreement alone hid the
    # first version's defect (U4 and U3 are both RED), so compare the actual
    # branch wherever the historical verdict states one literally.
    branch_checked = [u for u in units if u.get("required_branch")]
    branch_mism = [{"id": u["id"], "got": u["verdict"],
                    "required": u["required_branch"],
                    "history_verdict": u["history_verdict"]}
                   for u in branch_checked
                   if u["verdict"] != u["required_branch"]]

    if missing:
        gv = "G5_input_missing"
    elif real_colors == {"RED"} or real_colors == {"GREEN"}:
        gv = "G2_gate_tautological"
    elif mism:
        gv = "G3_backtest_mismatch"
    elif branch_mism:
        gv = "G6_branch_mismatch"
    elif unreachable or not all(s["pass"] for s in syn):
        gv = "G4_branch_unreachable"
    else:
        gv = "G1_gate_discriminates"

    # per-device contrast: the key falsifiable prediction of docs/1421 s4
    contrast = []
    for n in ("8", "32", "256"):
        i = next((u for u in units
                  if u["id"] == f"1420/InvariantChain/n{n}/IN"), None)
        o = next((u for u in units
                  if u["id"] == f"1420/InvariantChain/n{n}/OUT"), None)
        if i and o:
            contrast.append({
                "config": f"n_poly={n}",
                "IN": i["verdict"], "OUT": o["verdict"],
                "IN_dose": i["dose"], "OUT_dose": o["dose"],
                "IN_exit_state": i["exit_state"], "OUT_exit_state": o["exit_state"],
                "opposite": i["gate_color"] != o["gate_color"],
            })

    payload = {
        "prereg": "docs/1421 + docs/1422 (corrected order + branch backtest)",
        "gate_verdict": gv,
        "branch_backtest_checked": len(branch_checked),
        "branch_backtest_mismatches": branch_mism,
        "scope": "proposals that change the verdict of a criterion channel; "
                 "statistical-power and natural-language criteria OUT OF SCOPE",
        "limits": "offline read-only backtest + synthetic mutations; zero new "
                  "band/world/life; scripts-layer prototype, NOT adopted, NOT "
                  "wired into run_all_gates; GREEN != beneficial",
        "dependency_rule": "dose==0 => exit UNDEFINED (not 0); U3 precedes U2",
        "inputs_missing": missing,
        "real_units": units,
        "real_color_set": sorted(real_colors),
        "backtest_comparable": len(comparable),
        "backtest_mismatches": mism,
        "synthetic": syn,
        "synthetic_all_pass": all(s["pass"] for s in syn),
        "branches_unreachable": unreachable,
        "S1_defect_reproduction": {"verdict": s1["verdict"],
                                   "expected": s1["expected"],
                                   "pass": s1["pass"]},
        "same_device_channel_contrast": contrast,
        "n_real_units": len(units),
        "elapsed_s": round(time.time() - t0, 3),
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    print("GATE:", gv, "| real colors:", sorted(real_colors),
          "| comparable:", len(comparable), "| mismatches:", mism)
    print("BRANCH BACKTEST:", len(branch_checked), "checked,",
          len(branch_mism), "mismatch", branch_mism)
    for u in units:
        print(f"  {u['id']:38s} {u['verdict']:18s} dose={u['dose']:5d} "
              f"exit={u['exit_state']} hist={u['history_direction']}")
    for s in syn:
        print(f"  {s['id']:24s} -> {s['verdict']:18s} exp={s['expected']:18s} "
              f"{'PASS' if s['pass'] else 'FAIL'}")
    for c in contrast:
        print(f"  CONTRAST {c['config']}: IN={c['IN']} OUT={c['OUT']} "
              f"opposite={c['opposite']}")
    print("unreachable:", unreachable, "elapsed", payload["elapsed_s"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())