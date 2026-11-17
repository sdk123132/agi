"""docs/1440 + docs/1441: can a bracket REOPEN after r drifts, soundly?

D7's fatal wound, established by three prior rounds:
  1400 K1  700 updates, ZERO reopening; 380 drift triggers, ZERO reset
  1396 P2  at delta=-0.5, 95/160 archived brackets miss the truth
  1439 M5  negative drift: learned 418 failures vs matched-width 248

v4's ratchet is deliberate ("M facts are permanent facts about constant
r_true").  That justification holds only while r is constant -- exactly the
ontological assumption D7 breaks.

METHOD (docs/1441, replacing 1440's formula-recovery plan):
The archived upd_log records (d, lo_after, hi_after) for every H/M event.
Those endpoints ARE the original device's own computation, so the replayer
adopts them verbatim as the S0 state transition.  No formula is reverse
engineered: 1440's delta=sqrt(2*sigma_sq) guess mismatched 316/316 events
(margins vary per event, driven by unlogged guard state).

Reopening mechanisms intervene ONLY on a contradiction, using only agent
observables (the drifted distance d' and its own bracket) -- never the truth.
Truth r' = 1.0 + delta is used for scoring alone.

HONEST LIMITS (must travel with any quote):
  * r is CONSTANT 1.0 in the archive; drift is a counterfactual applied to
    archived observations, NOT a real r-free world.
  * After an intervention, later archived endpoints were computed on the
    UN-intervened trajectory.  So this measures the DIRECT effect of the
    reopening action, NOT "what the original device would do with reopening".
    The number of post-intervention events is reported per life.
  * n_unsound_lives (lo_final > r') is a RISK UPPER BOUND indicator, not an
    actual mis-certification count; no certification stream is replayed.
  * Single archived batch of 160 lives, not two independent bands.

Zero new band, zero new world, zero new life.  No src change, no world
upgrade, no default flag change.  Archive read-only.
"""
from __future__ import annotations

import io
import json
import math
import statistics
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
OUT = ROOT / "results" / "d7_reopen_1441.json"
PRIOR = (0.5, 6.0)
DELTAS = (-0.5, -0.25, 0.5, 1.0)
MECHS = ("S0_ratchet", "S1_reset", "S2_widen")


def judge_verdict(lemma_ok, reconcile_ok, any_contradiction, unsound_any,
                  restore_any):
    """Frozen tree, docs/1440 s3 / docs/1441 s5.

    Soundness (X2) outranks restoration (X3); the restoring deltas must still
    be listed in the payload so a split is never hidden (1439 lesson).
    """
    if not lemma_ok:
        return "X5_lemma_fail"
    if not reconcile_ok:
        return "X4_replay_unfaithful"
    if not any_contradiction:
        return "X1_no_trigger"
    if unsound_any:
        return "X2_reopen_unsound"
    if restore_any:
        return "X3_reopen_restores_sound"
    return "X6_reopen_no_gain"


def mutations():
    cases = [
        {"id": "V1_lemma_first", "lemma": False, "rec": True, "contra": True,
         "unsound": True, "restore": True, "expected": "X5_lemma_fail"},
        {"id": "V2_reconcile_second", "lemma": True, "rec": False,
         "contra": True, "unsound": True, "restore": True,
         "expected": "X4_replay_unfaithful"},
        {"id": "V3_no_trigger", "lemma": True, "rec": True, "contra": False,
         "unsound": False, "restore": False, "expected": "X1_no_trigger"},
        {"id": "V4_soundness_beats_restore", "lemma": True, "rec": True,
         "contra": True, "unsound": True, "restore": True,
         "expected": "X2_reopen_unsound"},
        {"id": "V5_restore", "lemma": True, "rec": True, "contra": True,
         "unsound": False, "restore": True,
         "expected": "X3_reopen_restores_sound"},
        {"id": "V6_no_gain", "lemma": True, "rec": True, "contra": True,
         "unsound": False, "restore": False, "expected": "X6_reopen_no_gain"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["lemma"], c["rec"], c["contra"],
                                 c["unsound"], c["restore"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def check_lemma(ra2, r0):
    """docs/1441 s4: L1 needs both no counterexample AND a positive instance.

    An all-zero IN stream is an EMPTY verification, not a pass.
    """
    n_in = 0
    counter = []
    for r in ra2:
        for f in (r.get("forage_log") or []):
            if f.get("claim") != "in":
                continue
            n_in += 1
            q = f.get("true_min_pre")
            if q is None:
                q = f.get("vis_min")
            if q is not None and q > r0:
                counter.append({"band": r["band"], "seed": r["seed"],
                                "step": f.get("step"), "q": q})
    claim_totals = {}
    for r in ra2:
        for k, v in (r.get("claim_counts") or {}).items():
            claim_totals[k] = claim_totals.get(k, 0) + int(v)
    ok = (n_in > 0 and not counter)
    return {"n_in_claims_in_forage_log": n_in,
            "claim_counts_totals": claim_totals,
            "n_counterexamples": len(counter),
            "counterexamples_sample": counter[:5],
            "lemma_ok": ok,
            "empty_verification": n_in == 0,
            "note": "L1: lo<=r_true => any q<=lo IN claim is true. With zero IN "
                    "claims there is no positive instance, so this is an EMPTY "
                    "verification and must not be reported as verified."}


def events_of(rec):
    b = rec.get("bracket") or {}
    out = []
    for e in (b.get("upd_log") or []):
        if e.get("kind") in ("H", "M"):
            out.append(e)
    return out


def replay(rec, delta, cut, mech, margin, r0):
    """Adopt archived endpoints verbatim; intervene only on contradiction."""
    ev = events_of(rec)
    lo, hi = PRIOR
    n_contra = 0
    n_reopen = 0
    first_intervene_idx = None
    for i, e in enumerate(ev):
        alo, ahi = float(e["lo"]), float(e["hi"])
        d = float(e["d"])
        dp = d + delta if e["t"] >= cut else d
        kind = e["kind"]
        if mech == "S0_ratchet":
            lo, hi = alo, ahi
            continue
        contra = (kind == "H" and dp > hi) or (kind == "M" and dp < lo)
        if contra:
            n_contra += 1
            if first_intervene_idx is None:
                first_intervene_idx = i
            n_reopen += 1
            if mech == "S1_reset":
                lo, hi = PRIOR
                if kind == "H":
                    lo = max(PRIOR[0], dp - margin)
                else:
                    hi = min(PRIOR[1], dp + margin)
            else:  # S2_widen: only the falsified side moves
                if kind == "H":
                    hi = dp + margin
                else:
                    lo = max(0.0, dp - margin)
        else:
            lo, hi = alo, ahi
    rt = r0 + delta
    return {"lo": lo, "hi": hi, "truth_in": bool(lo <= rt <= hi),
            "unsound": bool(lo > rt), "n_contra": n_contra,
            "n_reopen": n_reopen, "n_events": len(ev),
            "n_events_after_intervene": (len(ev) - first_intervene_idx - 1
                                         if first_intervene_idx is not None
                                         else 0)}


def cuts_of(rec):
    ev = events_of(rec)
    if not ev:
        return None
    ts = [e["t"] for e in ev]
    return {"first": min(ts), "median": statistics.median(ts)}


def main():
    if not LIVES.exists():
        OUT.write_text(json.dumps({"prereg": "docs/1440+1441",
                                   "verdict": "X4_replay_unfaithful",
                                   "missing": str(LIVES)},
                                  ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: X4_replay_unfaithful (archive missing)")
        return 0

    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra2 = sorted(j["lives"]["ra2"],
                 key=lambda x: (x["band"], x["family"], x["seed"]))
    r0 = float(j["meta"]["r_true"])
    margin = math.sqrt(2.0 * float(j["meta"]["params"]["sigma_sq"]))

    lemma = check_lemma(ra2, r0)

    # G0: delta=0, S0 must reproduce archived terminals EXACTLY.
    rec_detail = []
    for rec in ra2:
        got = replay(rec, 0.0, 0, "S0_ratchet", margin, r0)
        b = rec["bracket"]
        ok = (got["lo"] == float(b["lo_final"])
              and got["hi"] == float(b["hi_final"]))
        rec_detail.append({"band": rec["band"], "seed": rec["seed"],
                           "match": ok})
    g_reconcile = all(x["match"] for x in rec_detail)

    with_ev = [r for r in ra2 if events_of(r)]
    no_ev = len(ra2) - len(with_ev)

    rows = []
    for delta in DELTAS:
        for cut_name in ("first", "median"):
            per_mech = {}
            for mech in MECHS:
                agg = {"truth_in": 0, "unsound": 0, "reopen_lives": 0,
                       "contra_events": 0, "reopen_events": 0}
                widths = []
                after = []
                for rec in with_ev:
                    c = cuts_of(rec)[cut_name]
                    o = replay(rec, delta, c, mech, margin, r0)
                    agg["truth_in"] += o["truth_in"]
                    agg["unsound"] += o["unsound"]
                    agg["reopen_lives"] += (o["n_reopen"] > 0)
                    agg["contra_events"] += o["n_contra"]
                    agg["reopen_events"] += o["n_reopen"]
                    widths.append(o["hi"] - o["lo"])
                    if o["n_reopen"] > 0:
                        after.append(o["n_events_after_intervene"])
                agg["width_median"] = statistics.median(widths)
                agg["post_intervene_events_median"] = (
                    statistics.median(after) if after else 0)
                agg["post_intervene_events_max"] = max(after) if after else 0
                per_mech[mech] = agg
            base = per_mech["S0_ratchet"]
            for mech in ("S1_reset", "S2_widen"):
                a = per_mech[mech]
                a["restore_vs_S0"] = a["truth_in"] > base["truth_in"]
                a["sound_vs_S0"] = a["unsound"] <= base["unsound"]
                a["restores_soundly"] = a["restore_vs_S0"] and a["sound_vs_S0"]
            rows.append({"delta": delta, "r_true_counterfactual": r0 + delta,
                         "cut": cut_name, "mechs": per_mech})

    # floor: delta=0 must make all three mechanisms identical to S0
    floor_rows = []
    for cut_name in ("first", "median"):
        eq = True
        for mech in MECHS:
            for rec in with_ev:
                c = cuts_of(rec)[cut_name]
                a = replay(rec, 0.0, c, mech, margin, r0)
                b = replay(rec, 0.0, c, "S0_ratchet", margin, r0)
                if (a["lo"], a["hi"]) != (b["lo"], b["hi"]):
                    eq = False
        floor_rows.append({"cut": cut_name, "all_mechs_equal_S0": eq})
    g_floor = all(x["all_mechs_equal_S0"] for x in floor_rows)

    any_contra = any(r["mechs"][m]["contra_events"] > 0
                     for r in rows for m in ("S1_reset", "S2_widen"))
    unsound_rows = [{"delta": r["delta"], "cut": r["cut"], "mech": m,
                     "unsound": r["mechs"][m]["unsound"]}
                    for r in rows for m in ("S1_reset", "S2_widen")
                    if r["mechs"][m]["unsound"] > 0]
    restore_rows = [{"delta": r["delta"], "cut": r["cut"], "mech": m,
                     "truth_in": r["mechs"][m]["truth_in"],
                     "S0_truth_in": r["mechs"]["S0_ratchet"]["truth_in"],
                     "unsound": r["mechs"][m]["unsound"]}
                    for r in rows for m in ("S1_reset", "S2_widen")
                    if r["mechs"][m]["restores_soundly"]]

    verdict = judge_verdict(lemma["lemma_ok"], g_reconcile and g_floor,
                            any_contra, bool(unsound_rows), bool(restore_rows))

    # zero-drift: full recomputation must be bit-identical
    rows2 = []
    for delta in DELTAS:
        for cut_name in ("first", "median"):
            per_mech = {}
            for mech in MECHS:
                t_in = u = 0
                for rec in with_ev:
                    c = cuts_of(rec)[cut_name]
                    o = replay(rec, delta, c, mech, margin, r0)
                    t_in += o["truth_in"]
                    u += o["unsound"]
                per_mech[mech] = (t_in, u)
            rows2.append((delta, cut_name, per_mech))
    rows1 = [(r["delta"], r["cut"],
              {m: (r["mechs"][m]["truth_in"], r["mechs"][m]["unsound"])
               for m in MECHS}) for r in rows]
    g_drift = rows1 == rows2

    mut = mutations()
    payload = {
        "prereg": "docs/1440 + docs/1441 (archived-endpoint authoritative "
                  "transition; formula recovery abandoned as unfaithful)",
        "verdict": verdict,
        "limits": "r CONSTANT 1.0 in archive; drift is counterfactual on "
                  "archived observations, NOT a real r-free world; after an "
                  "intervention later archived endpoints come from the "
                  "UN-intervened trajectory, so this measures the DIRECT "
                  "effect of reopening, NOT the original device with "
                  "reopening; n_unsound_lives is a RISK UPPER BOUND, not an "
                  "actual mis-certification rate; single batch of 160 lives, "
                  "not two independent bands; S1/S2 margin is a self-chosen "
                  "conservative constant, so absolute widths are comparable "
                  "only BETWEEN mechanisms, not to the original device",
        "n_lives_total": len(ra2), "n_lives_with_events": len(with_ev),
        "n_lives_no_events": no_ev,
        "r_true_base": r0, "prior": list(PRIOR),
        "reopen_margin_self_chosen": margin,
        "lemma_L1": lemma,
        "gates": {"G0_replay_reconcile": g_reconcile,
                  "G_floor_delta0_all_equal_S0": g_floor,
                  "G_zero_drift": g_drift},
        "reconcile_n_match": sum(1 for x in rec_detail if x["match"]),
        "floor_detail": floor_rows,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": rows,
        "unsound_rows": unsound_rows,
        "restores_soundly_rows": restore_rows,
        "soundness_priority_note": "X2 outranks X3, but every restoring row is "
                                   "listed above so a split is never hidden",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict)
    print("GATES:", json.dumps(payload["gates"], ensure_ascii=False))
    print("reconcile:", payload["reconcile_n_match"], "/", len(ra2),
          "| lives with events", len(with_ev), "| no events", no_ev)
    print("LEMMA L1:", json.dumps(lemma, ensure_ascii=False))
    print(" delta  cut     mech        truth_in  unsound  reopen  contra  width_med")
    for r in rows:
        for m in MECHS:
            a = r["mechs"][m]
            print(f" {r['delta']:+5.2f}  {r['cut']:6s}  {m:11s} "
                  f"{a['truth_in']:8d} {a['unsound']:8d} "
                  f"{a['reopen_lives']:7d} {a['contra_events']:7d} "
                  f"{a['width_median']:9.4f}")
    print("unsound rows:", json.dumps(unsound_rows, ensure_ascii=False))
    print("restores soundly:", json.dumps(restore_rows, ensure_ascii=False))
    for c in mut:
        print(f"  MUT {c['id']:28s} -> {c['got']:26s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())