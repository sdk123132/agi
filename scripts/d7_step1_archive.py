"""docs/1483: Step 1 recomputed on V18's ARCHIVED probe facts, not v0.15 replay.

docs/1482 found Step 1 had no headroom: v0.15 forages 88 times, all hits, zero
misses, max hit distance 0.542 < the 0.5 prior floor, so the bracket could never
narrow.  The V18 archive is different -- it was produced by RA2's probing, so it
contains 193 MISSES (d up to 4.0) and hits near the true radius (0.76-1.15).
Those facts can actually narrow and reopen the bracket.

Two knowledge ledgers, same update rule, only the ORGANISATION differs:
  G  one global [lo,hi] updated by every resource's facts
  R  one [lo_i,hi_i] per resource, updated only by that resource's facts

The global ledger MIXES facts from different resources (a hit at 0.76 on A, a
miss at 4.0 on B), which can drive it to an over-narrow or even INVERTED
(lo>hi) interval; the per-resource ledger is not contaminated by other
resources' extremes.  This is a real symptom of cross-resource mixing.

HONEST LIMIT (must travel with any quote): V18's archive is a SINGLE-TRUTH world
(r_true=1.0 for every resource).  So this validates "global ledger mixes
multi-resource facts at a soundness cost", NOT the full "per-resource r_i
cross-resource mixing eliminated" -- the latter needs a W1 world with differing
r_i plus probing to generate per-resource edge facts (see docs/1483 s7, awaiting
owner on the Step1/Step2 boundary).

Margin is docs/1456's frozen relative 0.25*d -- no new constant is introduced.
Endpoint is NEVER survival (owner ledger D-2026-11-16-01: category error).

Zero new band; pure recomputation of the archive.  No agent rerun.
No src/world/criterion/default-flag change.
"""
from __future__ import annotations

import io
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
OUT = ROOT / "results" / "d7_step1_archive_1484.json"
PRIOR = (0.5, 6.0)
MARGIN_REL = 0.25          # docs/1456 frozen constant, not re-tuned here
R_DOMAIN = (0.6, 1.6)      # W1 design-known support of r_i


def update_ledger(lo, hi, d, hit):
    """Knowledge-ledger update WITH reopening (docs/1480 s2).  No truth read."""
    m = MARGIN_REL * d
    if hit:
        if d > hi:                    # hit beyond upper bound -> REOPEN up
            hi = d + m
        lo = max(lo, d - m)
    else:
        if d < lo:                    # miss inside lower bound -> REOPEN down
            lo = max(0.0, d - m)
        hi = min(hi, d + m)
    return lo, hi


def excluded_fraction(lo, hi):
    a, b = R_DOMAIN
    inter = max(0.0, min(hi, b) - max(lo, a))
    return 1.0 - inter / (b - a)


def judge(n_res, g_sound, r_sound, g_inv, r_inv, g_excl, r_excl):
    """Frozen tree, docs/1483 s5.  L1 requires all three, so 'sound by being
    wide' (the docs/1396 prior paradox) can never pass as mixing-eliminated."""
    if n_res == 0:
        return "L5_no_data"
    if (r_sound >= g_sound and r_inv <= g_inv and r_excl >= g_excl):
        return "L1_mixing_eliminated"
    if r_sound > g_sound and r_excl < g_excl:
        return "L3_soundness_by_width"
    if g_sound >= r_sound:
        return "L4_global_not_harmed"
    return "L3_soundness_by_width"


def mutations():
    cases = [
        {"id": "V1_no_data", "n": 0, "gs": 0.5, "rs": 0.9, "gi": 0.0,
         "ri": 0.0, "ge": 0.2, "re": 0.3, "expected": "L5_no_data"},
        {"id": "V2_eliminated", "n": 10, "gs": 0.5, "rs": 0.9, "gi": 0.3,
         "ri": 0.0, "ge": 0.2, "re": 0.3, "expected": "L1_mixing_eliminated"},
        {"id": "V3_sound_by_width", "n": 10, "gs": 0.5, "rs": 0.9, "gi": 0.0,
         "ri": 0.0, "ge": 0.4, "re": 0.1, "expected": "L3_soundness_by_width"},
        {"id": "V4_global_not_harmed", "n": 10, "gs": 0.8, "rs": 0.6,
         "gi": 0.0, "ri": 0.0, "ge": 0.2, "re": 0.2,
         "expected": "L4_global_not_harmed"},
    ]
    for c in cases:
        c["got"] = judge(c["n"], c["gs"], c["rs"], c["gi"], c["ri"],
                         c["ge"], c["re"])
        c["pass"] = c["got"] == c["expected"]
    # V5/V6: reopening must move the falsified bound
    _, hi = update_ledger(0.5, 1.0, 2.0, True)
    cases.append({"id": "V5_hit_reopens_up", "pass": hi > 1.0})
    lo, _ = update_ledger(0.9, 6.0, 0.4, False)
    cases.append({"id": "V6_miss_reopens_down", "pass": lo < 0.9})
    # V7: isolation -- A's fact must not touch B's ledger
    per = {"A": list(PRIOR), "B": list(PRIOR)}
    per["A"] = list(update_ledger(*per["A"], 1.0, True))
    cases.append({"id": "V7_resource_isolation", "B": per["B"],
                  "pass": per["B"] == list(PRIOR)})
    # V8 (docs/1483 s6, CORRECTED): a global ledger fed a high hit then a low
    # miss does NOT invert -- the reopen branch fires and lowers lo too.  So
    # reopening (which owner requires, to fix 1396's ratchet) PREVENTS inversion
    # by design.  The inversion endpoint is therefore structurally 0 whenever
    # reopening is on; it is NOT evidence against cross-resource mixing.  This
    # is a real finding, recorded honestly rather than forced to invert.
    g = list(PRIOR)
    g = list(update_ledger(*g, 1.5, True))     # lo rises toward 1.125
    g = list(update_ledger(*g, 0.3, False))    # reopen down, hi toward 0.375
    cases.append({"id": "V8_reopen_prevents_inversion", "lo": g[0], "hi": g[1],
                  "pass": g[0] <= g[1]})
    return cases


def main():
    if not LIVES.exists():
        OUT.write_text(json.dumps({"prereg": "docs/1483",
                                   "verdict": "L5_no_data",
                                   "missing": str(LIVES)},
                                  ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: L5_no_data")
        return 0

    j = json.loads(LIVES.read_text(encoding="utf-8"))
    r_true = float(j["meta"]["r_true"])
    ra = j["lives"]["ra2"]

    # replay each life, maintaining BOTH ledgers, auditing per touched resource
    audits = []
    n_events = n_hits = n_misses = 0
    n_reopen_g = n_reopen_r = 0
    for rec in sorted(ra, key=lambda x: (x["band"], x["family"], x["seed"])):
        g_lo, g_hi = PRIOR
        per = {}
        touched = {}
        for e in (rec.get("bracket", {}).get("upd_log") or []):
            if e.get("kind") not in ("H", "M") or e.get("d") is None:
                continue
            eid = e["eid"]
            d = float(e["d"])
            hit = e["kind"] == "H"
            n_events += 1
            n_hits += hit
            n_misses += (not hit)
            # global ledger
            dlo, dhi = g_lo, g_hi
            g_lo, g_hi = update_ledger(g_lo, g_hi, d, hit)
            if (hit and d > dhi) or ((not hit) and d < dlo):
                n_reopen_g += 1
            # per-resource ledger
            a, b = per.get(eid, PRIOR)
            pa, pb = a, b
            a, b = update_ledger(a, b, d, hit)
            per[eid] = (a, b)
            if (hit and d > pb) or ((not hit) and d < pa):
                n_reopen_r += 1
            touched[eid] = True
        # audit every touched resource of this life against the single truth
        for eid in sorted(touched):
            a, b = per[eid]
            audits.append({
                "band": rec["band"], "seed": rec["seed"], "eid": eid,
                "g_lo": g_lo, "g_hi": g_hi,
                "r_lo": a, "r_hi": b,
                "g_sound": bool(g_lo <= r_true <= g_hi),
                "r_sound": bool(a <= r_true <= b),
                "g_inverted": bool(g_lo > g_hi),
                "r_inverted": bool(a > b),
                "g_excl": excluded_fraction(g_lo, g_hi),
                "r_excl": excluded_fraction(a, b),
                "g_width": g_hi - g_lo, "r_width": b - a})

    n = len(audits)
    g_sound = sum(1 for a in audits if a["g_sound"]) / n if n else 0.0
    r_sound = sum(1 for a in audits if a["r_sound"]) / n if n else 0.0
    g_inv = sum(1 for a in audits if a["g_inverted"]) / n if n else 0.0
    r_inv = sum(1 for a in audits if a["r_inverted"]) / n if n else 0.0
    g_excl = statistics.mean([a["g_excl"] for a in audits]) if n else 0.0
    r_excl = statistics.mean([a["r_excl"] for a in audits]) if n else 0.0
    verdict = judge(n, g_sound, r_sound, g_inv, r_inv, g_excl, r_excl)
    mut = mutations()
    payload = {
        "prereg": "docs/1483", "date": "2026-11-16", "verdict": verdict,
        "design": "two knowledge ledgers on the SAME archived facts; only the "
                  "organisation differs (global vs per-resource); reopening in "
                  "both; margin is docs/1456's frozen 0.25*d; endpoint is "
                  "soundness + inversion + information, NEVER survival",
        "single_truth_limit": "V18 archive is r_true=1.0 for EVERY resource, so "
                              "this validates 'global ledger mixes multi-resource "
                              "facts at a soundness cost', NOT the full "
                              "per-resource-r_i cross-resource-mixing elimination "
                              "(that needs a W1 world + probing; docs/1483 s7)",
        "n_resource_audits": n, "n_events": n_events, "n_hits": n_hits,
        "n_misses": n_misses,
        "reopen": {"global": n_reopen_g, "per_resource": n_reopen_r},
        "inversion_endpoint_note": "docs/1484: with reopening ON, any "
                                   "contradictory fact triggers a reopen, so "
                                   "the inverted rate is structurally 0 in both "
                                   "arms and carries NO discriminating power; "
                                   "L1's inverted-rate condition is therefore a "
                                   "vacuous always-true term, not evidence",
        "global_ledger": {"sound_rate": g_sound, "inverted_rate": g_inv,
                          "excluded_mean": g_excl,
                          "width_median": statistics.median(
                              [a["g_width"] for a in audits]) if n else None},
        "per_resource_ledger": {"sound_rate": r_sound, "inverted_rate": r_inv,
                                "excluded_mean": r_excl,
                                "width_median": statistics.median(
                                    [a["r_width"] for a in audits]) if n else None},
        "limits": "zero new band; pure archive recomputation, no agent rerun; "
                  "does not overturn R3/T1/C3/D1/E3/P2/M3/L6; Step 1 endpoint "
                  "must never use survival",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "audits": audits,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("events %d (hits %d, misses %d) | resource audits %d"
          % (n_events, n_hits, n_misses, n))
    print("reopen: global %d, per-resource %d" % (n_reopen_g, n_reopen_r))
    print("  G(global)    sound=%.4f inverted=%.4f excluded=%.4f width_med=%.4f"
          % (g_sound, g_inv, g_excl, payload["global_ledger"]["width_median"]))
    print("  R(per-res)   sound=%.4f inverted=%.4f excluded=%.4f width_med=%.4f"
          % (r_sound, r_inv, r_excl,
             payload["per_resource_ledger"]["width_median"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())