"""docs/1437: was 1396's "brackets are more fragile" an artefact of WIDTH?

1396 compared a learned bracket (median width 1.4663) against a fixed prior
[0.5, 6.0] -- width 5.5.  Its own s3 says that comparison is unfair: a wide
prior is naturally robust, so the experiment measures "wide vs narrow" rather
than "learned vs not learned".  That correction was never measured.

This adds the missing arm, per life:
  wide_prior     fixed [0.5, 6.0]                      (reproduces 1396)
  learned        that life's [lo_final, hi_final]      (1396's treatment)
  matched_prior  SAME WIDTH as learned, centred on 1.0 (new: narrow, no learning)

The centre is fixed at the design-known r=1.0 on purpose: centring on each
life's own bracket would leak the learned position and stop being a
"no learning" control.

Failure test is exact containment, no tolerance (docs/1400 discipline).
Truth r' = 1.0 + delta is given by design, independent of the endpoints
(docs/1387 lesson).

Fundamental limit inherited from 1396: agent behaviour is FROZEN.  This answers
"would a held interval fail if the world r moved", NOT "can the agent learn the
new r in time".  It does not judge whether brackets work under varying r.

Zero new band, zero new world, zero lives.  No src change, no world upgrade,
no default flag change.  Read-only on the inbox archive.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import io
import json
import statistics
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
BASE = ROOT / "results" / "d7_floor_probe_1395.json"
OUT = ROOT / "results" / "d7_matched_prior_1438.json"
PRIOR = (0.5, 6.0)
DELTAS = (0.0, 0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 1.0, -1.0, 2.0, -2.0)


def fails(lo, hi, rt):
    return not (lo <= rt <= hi)


def compute(brackets, r0):
    rows = []
    for d in DELTAS:
        rt = r0 + d
        wf = lf = mf = 0
        learned_worse = matched_worse = 0
        for lo, hi in brackets:
            w = hi - lo
            mlo, mhi = r0 - w / 2.0, r0 + w / 2.0
            a = fails(PRIOR[0], PRIOR[1], rt)
            b = fails(lo, hi, rt)
            c = fails(mlo, mhi, rt)
            wf += a
            lf += b
            mf += c
            if b and not c:
                learned_worse += 1
            if c and not b:
                matched_worse += 1
        rows.append({
            "delta": d, "r_true_counterfactual": rt,
            "wide_prior_fail": wf, "learned_fail": lf, "matched_prior_fail": mf,
            "learned_worse_than_matched": learned_worse,
            "matched_worse_than_learned": matched_worse,
        })
    return rows


def judge_verdict(reconcile_ok, floor_ok, m1, m2):
    """Frozen tree, docs/1438 s3.  M5 precedes M1/M2 so a split is never hidden."""
    if not reconcile_ok:
        return "M3_reconcile_fail"
    if not floor_ok:
        return "M4_no_data"
    if m1 and m2:
        return "M5_direction_split"
    if m2:
        return "M2_learning_still_fragile"
    if m1:
        return "M1_fragility_was_width"
    return "M4_no_data"


def mutations():
    cases = [
        {"id": "V1_split_must_win", "rec": True, "floor": True,
         "m1": [0.5], "m2": [-0.5], "expected": "M5_direction_split"},
        {"id": "V2_only_m2", "rec": True, "floor": True,
         "m1": [], "m2": [-0.5], "expected": "M2_learning_still_fragile"},
        {"id": "V3_only_m1", "rec": True, "floor": True,
         "m1": [0.5], "m2": [], "expected": "M1_fragility_was_width"},
        {"id": "V4_no_evidence", "rec": True, "floor": True,
         "m1": [], "m2": [], "expected": "M4_no_data"},
        {"id": "V5_reconcile_first", "rec": False, "floor": True,
         "m1": [0.5], "m2": [-0.5], "expected": "M3_reconcile_fail"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["rec"], c["floor"], c["m1"], c["m2"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def main():
    if not LIVES.exists() or not BASE.exists():
        payload = {"prereg": "docs/1437", "verdict": "M4_no_data",
                   "missing": [str(p) for p in (LIVES, BASE) if not p.exists()]}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: M4_no_data")
        return 0

    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra2 = j["lives"]["ra2"]
    r0 = float(j["meta"]["r_true"])
    brackets = []
    bad_width = 0
    for r in sorted(ra2, key=lambda x: (x["band"], x["family"], x["seed"])):
        b = r.get("bracket") or {}
        if "lo_final" not in b or "hi_final" not in b:
            payload = {"prereg": "docs/1437", "verdict": "M4_no_data",
                       "reason": "bracket field missing"}
            OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            print("VERDICT: M4_no_data (bracket missing)")
            return 0
        lo, hi = float(b["lo_final"]), float(b["hi_final"])
        if hi - lo <= 0:
            bad_width += 1
            continue
        brackets.append((lo, hi))

    if not brackets:
        print("VERDICT: M4_no_data (no valid width)")
        return 0

    rows = compute(brackets, r0)
    base = json.loads(BASE.read_text(encoding="utf-8"))
    bmap = {r["delta"]: r for r in base["rows"]}
    reconcile = []
    for r in rows:
        b = bmap.get(r["delta"])
        ok = (b is not None
              and b["fixed_prior_fail"] == r["wide_prior_fail"]
              and b["learned_bracket_fail"] == r["learned_fail"])
        reconcile.append({"delta": r["delta"], "match": ok,
                          "base_wide": b["fixed_prior_fail"] if b else None,
                          "base_learned": b["learned_bracket_fail"] if b else None,
                          "now_wide": r["wide_prior_fail"],
                          "now_learned": r["learned_fail"]})
    g_reconcile = all(x["match"] for x in reconcile)

    # docs/1438 s1: width consistency is a comparison of TWO DIFFERENT
    # expressions, so exact equality is impossible in floating point (measured
    # 31/160 lives differ by up to 2 ULP).  Bound it at 4 ULP, frozen in advance.
    # The FAILURE test above stays exact with zero tolerance (1387/1400).
    eps = sys.float_info.epsilon
    g_width = True
    g_center = True
    max_wdiff = 0.0
    n_wdiff = 0
    for lo, hi in brackets:
        w = hi - lo
        mlo, mhi = r0 - w / 2.0, r0 + w / 2.0
        d = abs((mhi - mlo) - w)
        max_wdiff = max(max_wdiff, d)
        if d != 0.0:
            n_wdiff += 1
        if d > 4.0 * eps * max(1.0, abs(w)):
            g_width = False
        if (mlo + mhi) / 2.0 != r0:
            g_center = False

    rows2 = compute(brackets, r0)
    g_drift = rows2 == rows

    floor_ok = all(r["wide_prior_fail"] == 0 and r["learned_fail"] == 0
                   and r["matched_prior_fail"] == 0
                   for r in rows if r["delta"] == 0.0)

    fragile = [r for r in rows if r["learned_fail"] > r["wide_prior_fail"]]
    # M1: at some fragile delta, matched is at least as good as learned
    m1_evidence = [r["delta"] for r in fragile
                   if r["learned_fail"] <= r["matched_prior_fail"]]
    # M2: same width and learned still worse
    m2_evidence = [r["delta"] for r in fragile
                   if r["learned_fail"] > r["matched_prior_fail"]]

    verdict = judge_verdict(g_reconcile, floor_ok, m1_evidence, m2_evidence)

    widths = [hi - lo for lo, hi in brackets]
    mut = mutations()
    pos = [r for r in rows if r["delta"] > 0]
    neg = [r for r in rows if r["delta"] < 0]
    payload = {
        "prereg": "docs/1437 + docs/1438 (ULP width bound + split verdict)",
        "verdict": verdict,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "width_gate_detail": {"max_abs_diff": max_wdiff,
                              "max_diff_in_ulp": max_wdiff / eps,
                              "n_lives_differing": n_wdiff,
                              "bound_ulp": 4},
        "by_sign": {
            "positive_deltas": {"learned_fail_total": sum(r["learned_fail"] for r in pos),
                                "matched_fail_total": sum(r["matched_prior_fail"] for r in pos)},
            "negative_deltas": {"learned_fail_total": sum(r["learned_fail"] for r in neg),
                                "matched_fail_total": sum(r["matched_prior_fail"] for r in neg)},
        },
        "limits": "agent behaviour FROZEN (1396 limit inherited); answers held-"
                  "interval fragility only, NOT dynamic adaptation; zero new "
                  "band/world/life; no src or world change; single archived "
                  "batch of 160 lives, not two independent bands",
        "n_lives": len(brackets), "n_dropped_nonpositive_width": bad_width,
        "r_true_base": r0, "fixed_prior": list(PRIOR),
        "matched_prior_rule": "same width as that life's learned bracket, "
                              "centred on r_true_base (design-known), so the "
                              "learned position is NOT leaked",
        "width_median": statistics.median(widths),
        "width_min": min(widths), "width_max": max(widths),
        "gates": {"G_reconcile": g_reconcile, "G_width_exact": g_width,
                  "G_center_exact": g_center, "G_zero_drift": g_drift,
                  "G_floor_delta0_all_zero": floor_ok},
        "reconcile_detail": reconcile,
        "rows": rows,
        "M1_evidence_deltas": m1_evidence,
        "M2_evidence_deltas": m2_evidence,
        "relation_to_1400": "ratchet irreversibility (700 updates, zero "
                            "reopening) is independent of this width question "
                            "and is NOT affected by this round",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| n =", len(brackets),
          "| width median", round(statistics.median(widths), 4))
    print("GATES:", json.dumps(payload["gates"], ensure_ascii=False))
    for r in rows:
        print(f"  d={r['delta']:+.2f} r'={r['r_true_counterfactual']:.2f} "
              f"wide={r['wide_prior_fail']:3d} learned={r['learned_fail']:3d} "
              f"matched={r['matched_prior_fail']:3d} "
              f"L>M={r['learned_worse_than_matched']:3d} "
              f"M>L={r['matched_worse_than_learned']:3d}")
    print("M1 deltas:", m1_evidence, "| M2 deltas:", m2_evidence)
    print("width gate:", json.dumps(payload["width_gate_detail"], ensure_ascii=False))
    print("by sign:", json.dumps(payload["by_sign"], ensure_ascii=False))
    for c in mut:
        print(f"  MUT {c['id']:22s} -> {c['got']:26s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())