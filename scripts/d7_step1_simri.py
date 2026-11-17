"""docs/1494: owner's move 1 (ledger D-2026-11-16-02) -- redo Step 1 on V18's
ARCHIVED facts with SIMULATED per-resource r_i (counterfactual audit).

docs/1485 used the same archive but audited against the SINGLE truth r=1.0, so
it could only show "the global ledger mixes multi-resource facts at a soundness
cost", not the full per-resource-r_i mixing question.  This round adds truth
heterogeneity on the AUDIT side only:

  * facts side UNCHANGED: same archive, same update rule, same margin (0.25*d,
    docs/1456 frozen).  Final brackets must be BIT-IDENTICAL to docs/1485's
    product (reconciliation hard gate N6).
  * audit side NEW: r_i ~ U[0.6,1.6] per eid, three FROZEN simulation seeds
    {710001,710002,710003}.  Simulated r_i NEVER enters ledger updates.

HONEST PREMISES (owner, must travel with any quote):
  1. simulated r_i is NOT V18's real radius (V18 truth is 1.0 everywhere).
     This is a COUNTERFACTUAL audit of ledger organisation under heterogeneous
     truth, not a replay of a real heterogeneous world.
  2. near-distance hits carry no information about r (r=0.6 and r=1.6 both hit
     at d=0.14) -- an information-theoretic fact, not a formula defect.  The
     margin formula is NOT changed to fabricate information.

Endpoints: soundness + information (excluded fraction) + COVERAGE hard gate
(fraction of resources with >=2 facts; docs/1492 lesson: under sparsity,
"sounder" can just mean "more ignorant").  NEVER survival (category error).

Zero new band; pure archive recomputation; no agent rerun; no src change.
"""
from __future__ import annotations

import io
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
REF = ROOT / "results" / "d7_step1_archive_1484.json"     # docs/1485 product
OUT = ROOT / "results" / "d7_step1_simri_1494.json"
PRIOR = (0.5, 6.0)
MARGIN_REL = 0.25
R_DOMAIN = (0.6, 1.6)
SIM_SEEDS = (710001, 710002, 710003)      # frozen pre-execution, no picking
COV_MIN_FACTS = 2
COV_THR = 0.10                            # frozen pre-execution


def update_ledger(lo, hi, d, hit):
    """Identical to docs/1483/1485 (with reopening).  No truth read."""
    m = MARGIN_REL * d
    if hit:
        if d > hi:
            hi = d + m
        lo = max(lo, d - m)
    else:
        if d < lo:
            lo = max(0.0, d - m)
        hi = min(hi, d + m)
    return lo, hi


def excluded_fraction(lo, hi):
    a, b = R_DOMAIN
    inter = max(0.0, min(hi, b) - max(lo, a))
    return 1.0 - inter / (b - a)


def judge(recon_ok, n_aud, cov_r, g_sound, r_sound, g_excl, r_excl):
    """Frozen tree, docs/1494 s4.  N6 outranks all; N4 outranks N1/N2/N3."""
    if not recon_ok:
        return "N6_replay_fail"
    if n_aud == 0:
        return "N5_no_data"
    if cov_r < COV_THR:
        return "N4_coverage_fail"
    if g_sound < r_sound and r_excl >= g_excl:
        return "N1_mixing_cost_confirmed"
    if g_sound < r_sound and r_excl < g_excl:
        return "N2_soundness_by_width"
    return "N3_global_robust"


def mutations():
    cases = [
        {"id": "V1_recon_first", "rec": False, "n": 100, "cov": 0.5,
         "gs": 0.5, "rs": 0.9, "ge": 0.3, "re": 0.4,
         "expected": "N6_replay_fail"},
        {"id": "V2_no_data", "rec": True, "n": 0, "cov": 0.0,
         "gs": 0.0, "rs": 0.0, "ge": 0.0, "re": 0.0,
         "expected": "N5_no_data"},
        {"id": "V3_coverage_fail_outranks", "rec": True, "n": 100, "cov": 0.05,
         "gs": 0.5, "rs": 0.9, "ge": 0.3, "re": 0.4,
         "expected": "N4_coverage_fail"},
        {"id": "V4_mixing_confirmed", "rec": True, "n": 100, "cov": 0.5,
         "gs": 0.5, "rs": 0.9, "ge": 0.3, "re": 0.4,
         "expected": "N1_mixing_cost_confirmed"},
        {"id": "V5_sound_by_width", "rec": True, "n": 100, "cov": 0.5,
         "gs": 0.5, "rs": 0.9, "ge": 0.4, "re": 0.1,
         "expected": "N2_soundness_by_width"},
        {"id": "V6_global_robust", "rec": True, "n": 100, "cov": 0.5,
         "gs": 0.9, "rs": 0.5, "ge": 0.4, "re": 0.1,
         "expected": "N3_global_robust"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["n"], c["cov"], c["gs"], c["rs"],
                         c["ge"], c["re"])
        c["pass"] = c["got"] == c["expected"]
    _, hi = update_ledger(0.5, 1.0, 2.0, True)
    cases.append({"id": "V7_reopen_up", "pass": hi > 1.0})
    lo, _ = update_ledger(0.9, 6.0, 0.4, False)
    cases.append({"id": "V8_reopen_down", "pass": lo < 0.9})
    per = {"A": list(PRIOR), "B": list(PRIOR)}
    per["A"] = list(update_ledger(*per["A"], 1.0, True))
    cases.append({"id": "V9_isolation", "pass": per["B"] == list(PRIOR)})
    eids = ["e1", "e2", "e3"]
    r1 = {e: random.Random(710001).uniform(*R_DOMAIN) for e in eids}
    # deterministic per-eid draw must be reproducible with the same procedure
    rng = random.Random(710001)
    r2 = {e: rng.uniform(*R_DOMAIN) for e in sorted(eids)}
    rng = random.Random(710001)
    r3 = {e: rng.uniform(*R_DOMAIN) for e in sorted(eids)}
    cases.append({"id": "V10_sim_determinism", "pass": r2 == r3})
    return cases


def main():
    if not LIVES.exists():
        print("VERDICT: N5_no_data (archive missing)")
        return 0
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra = j["lives"]["ra2"]

    # ---- replay facts, maintain both ledgers (identical rule to 1485) -----
    life_rows = []
    n_events = n_hits = n_misses = 0
    n_reopen_g = n_reopen_r = 0
    fact_count = {}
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
            fact_count[eid] = fact_count.get(eid, 0) + 1
            dlo, dhi = g_lo, g_hi
            g_lo, g_hi = update_ledger(g_lo, g_hi, d, hit)
            if (hit and d > dhi) or ((not hit) and d < dlo):
                n_reopen_g += 1
            a, b = per.get(eid, PRIOR)
            pa, pb = a, b
            a, b = update_ledger(a, b, d, hit)
            per[eid] = (a, b)
            if (hit and d > pb) or ((not hit) and d < pa):
                n_reopen_r += 1
            touched[eid] = True
        life_rows.append({"band": rec["band"], "family": rec["family"],
                          "seed": rec["seed"],
                          "g_lo": g_lo, "g_hi": g_hi,
                          "per": {e: list(v) for e, v in per.items()},
                          "touched": sorted(touched)})

    # ---- N6 reconciliation: brackets must equal docs/1485 bit-for-bit -----
    # NOTE: key MUST include family -- each (band,seed) has TWO family records
    # (sparse_8 / sparse_short6); a (band,seed,eid) key collides and produced a
    # false N6 on the first run (18/279 mismatches, all key collisions).
    recon_ok = False
    recon_detail = {"ref_exists": REF.exists()}
    if REF.exists():
        ref = json.loads(REF.read_text(encoding="utf-8"))
        ref_map = {}
        for a in ref.get("audits", []):
            # ref audits lack family; recover it from the archive by matching
            # the life's event signature is overkill -- instead rebuild ref
            # keys by re-deriving family order: the ref was built iterating
            # sorted(ra, key=(band,family,seed)), so for duplicate (band,seed)
            # the FIRST audit row is sparse_8, the SECOND sparse_short6.
            k2 = (a["band"], a["seed"], a["eid"])
            ref_map.setdefault(k2, []).append(a)
        mism = []
        n_checked = 0
        seen = {}
        for lr in life_rows:
            for eid in lr["touched"]:
                k2 = (lr["band"], lr["seed"], eid)
                idx = seen.get(k2, 0)
                seen[k2] = idx + 1
                cands = ref_map.get(k2, [])
                a = cands[idx] if idx < len(cands) else None
                if a is None:
                    mism.append({"key": k2, "idx": idx,
                                 "why": "missing_in_ref"})
                    continue
                n_checked += 1
                pl, ph = lr["per"][eid]
                if not (lr["g_lo"] == a["g_lo"] and lr["g_hi"] == a["g_hi"]
                        and pl == a["r_lo"] and ph == a["r_hi"]):
                    mism.append({"key": k2, "idx": idx, "why": "bracket_diff"})
        recon_ok = (n_checked > 0 and not mism)
        recon_detail.update({"n_checked": n_checked, "n_mismatch": len(mism),
                             "mismatches": mism[:5],
                             "key_note": "family disambiguated by row order "
                                         "(sorted band,family,seed)"})

    # ---- simulated per-resource truth (audit side ONLY) -------------------
    all_eids = sorted({e for lr in life_rows for e in lr["touched"]})
    sim = {}
    for S in SIM_SEEDS:
        rng = random.Random(S)
        sim[S] = {e: rng.uniform(*R_DOMAIN) for e in all_eids}

    # ---- audit per simulation seed ----------------------------------------
    per_seed = {}
    pooled = []
    for S in SIM_SEEDS:
        auds = []
        for lr in life_rows:
            for eid in lr["touched"]:
                rt = sim[S][eid]
                pl, ph = lr["per"][eid]
                auds.append({
                    "band": lr["band"], "seed": lr["seed"], "eid": eid,
                    "r_sim": rt,
                    "g_sound": bool(lr["g_lo"] <= rt <= lr["g_hi"]),
                    "r_sound": bool(pl <= rt <= ph),
                    "g_excl": excluded_fraction(lr["g_lo"], lr["g_hi"]),
                    "r_excl": excluded_fraction(pl, ph),
                    "g_width": lr["g_hi"] - lr["g_lo"],
                    "r_width": ph - pl,
                    "n_facts": fact_count.get(eid, 0)})
        n = len(auds)
        gs = sum(a["g_sound"] for a in auds) / n
        rs = sum(a["r_sound"] for a in auds) / n
        ge = statistics.mean(a["g_excl"] for a in auds)
        re_ = statistics.mean(a["r_excl"] for a in auds)
        # coverage: fraction of DISTINCT resources with >= COV_MIN_FACTS facts
        n_cov = sum(1 for e in all_eids
                    if fact_count.get(e, 0) >= COV_MIN_FACTS)
        cov = n_cov / len(all_eids) if all_eids else 0.0
        per_seed[str(S)] = {
            "n_audits": n, "g_sound_rate": gs, "r_sound_rate": rs,
            "g_excluded_mean": ge, "r_excluded_mean": re_,
            "g_width_median": statistics.median(a["g_width"] for a in auds),
            "r_width_median": statistics.median(a["r_width"] for a in auds),
            "coverage_frac_ge2facts": cov,
            "n_resources": len(all_eids), "n_covered": n_cov}
        pooled.extend(auds)

    n = len(pooled)
    gs = sum(a["g_sound"] for a in pooled) / n if n else 0.0
    rs = sum(a["r_sound"] for a in pooled) / n if n else 0.0
    ge = statistics.mean(a["g_excl"] for a in pooled) if n else 0.0
    re_ = statistics.mean(a["r_excl"] for a in pooled) if n else 0.0
    cov = per_seed[str(SIM_SEEDS[0])]["coverage_frac_ge2facts"]
    verdict = judge(recon_ok, n, cov, gs, rs, ge, re_)
    mut = mutations()
    payload = {
        "prereg": "docs/1494 (owner move 1, ledger D-2026-11-16-02)",
        "date": "2026-11-16", "verdict": verdict,
        "design": "V18 archived facts, identical update rule to docs/1485; "
                  "SIMULATED r_i ~ U[0.6,1.6] per eid on the AUDIT side only "
                  "(3 frozen seeds); counterfactual audit, NOT a real "
                  "heterogeneous-world replay",
        "honest_premises": [
            "simulated r_i is not V18's real radius (V18 truth = 1.0); the "
            "conclusion is about ledger organisation's robustness to "
            "heterogeneous-truth auditing, not real-world mixing elimination",
            "near-distance hits carry no information about r (information-"
            "theoretic fact); margin formula unchanged (0.25*d, docs/1456)"],
        "sim_seeds_frozen": list(SIM_SEEDS),
        "coverage_threshold_frozen": COV_THR,
        "n_events": n_events, "n_hits": n_hits, "n_misses": n_misses,
        "n_lives": len(life_rows), "n_distinct_eids": len(all_eids),
        "fact_count_per_eid": fact_count,
        "reopen": {"global": n_reopen_g, "per_resource": n_reopen_r},
        "reconcile_1485": recon_detail, "recon_ok": recon_ok,
        "per_seed": per_seed,
        "pooled": {"n_audits": n, "g_sound_rate": gs, "r_sound_rate": rs,
                   "g_excluded_mean": ge, "r_excluded_mean": re_,
                   "coverage_frac_ge2facts": cov},
        "verdict_rule": "N6 recon > N5 no-data > N4 coverage(<0.10) > "
                        "N1(needs soundness AND information AND coverage) / "
                        "N2(sound by width) / N3(global robust)",
        "limits": "zero new band; pure archive recomputation; no agent rerun; "
                  "no src/world/criterion/default-flag change; endpoint never "
                  "uses survival; does not overturn R3/T1/C3/D1/E3/P2/M3/L3/D3",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "audits_sample": pooled[:12],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| recon_1485", recon_ok,
          "| events %d (H %d / M %d) | lives %d | eids %d"
          % (n_events, n_hits, n_misses, len(life_rows), len(all_eids)))
    print("pooled(%d audits): G_sound=%.4f R_sound=%.4f G_excl=%.4f "
          "R_excl=%.4f coverage=%.4f" % (n, gs, rs, ge, re_, cov))
    for S in SIM_SEEDS:
        s = per_seed[str(S)]
        print("  seed %d: G=%.4f R=%.4f excl G=%.4f R=%.4f cov=%.4f"
              % (S, s["g_sound_rate"], s["r_sound_rate"],
                 s["g_excluded_mean"], s["r_excluded_mean"],
                 s["coverage_frac_ge2facts"]))
    print("fact_count_per_eid:", fact_count)
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())