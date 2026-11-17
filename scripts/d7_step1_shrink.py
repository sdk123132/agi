"""docs/1496: owner's move 2 (ledger D-2026-11-16-02) -- PARTIAL POOLING /
hierarchical shrinkage to cure BOTH mixing and sparsity.

docs/1495 (move 1) quantified the dilemma on V18 archived facts + simulated
heterogeneous r_i (counterfactual audit, 3 frozen seeds):
  * global ledger G: sound 0.6272, information 0.4040  -- informative but
    fragile to truth heterogeneity (2.2x more fragile than per-resource);
  * per-resource R: sound 0.8148, information 0.2103  -- robust but its
    soundness comes from being WIDE (the prior paradox, verdict N2).

Shrinkage is the middle route (bias-variance tradeoff):
    lo_i <- lam * lo_i_raw + (1-lam) * lo_global
    hi_i <- lam * hi_i_raw + (1-lam) * hi_global
applied at AUDIT time to the raw per-resource ledger.  lam large keeps
per-resource differences (cures mixing); lam small borrows global information
(cures the information deficit).  The knowledge ledger stays per-resource;
only its audit-time estimate no longer degenerates to the pure prior.

lam GRID IS FROZEN PRE-EXECUTION: (0.0, 0.25, 0.5, 0.75, 1.0).
  lam=0 must reproduce G bit-for-bit; lam=1 must reproduce R bit-for-bit
  (two-end reconciliation mutations, owner requirement).

Same device as docs/1495: same archive, same update rule, same margin, same
3 frozen simulation seeds {710001,710002,710003}.  Zero new band, no agent
rerun, no src change.  Endpoint NEVER survival (Step 1 category error).

HONEST PREMISES inherited from docs/1494/1495: simulated r_i is NOT V18's real
radius (counterfactual audit); near-distance hits carry no r-information;
margin formula unchanged.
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
REF = ROOT / "results" / "d7_step1_simri_1494_fix.json"   # docs/1495 product
OUT = ROOT / "results" / "d7_step1_shrink_1496.json"
PRIOR = (0.5, 6.0)
MARGIN_REL = 0.25
R_DOMAIN = (0.6, 1.6)
SIM_SEEDS = (710001, 710002, 710003)
LAM_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)     # frozen pre-execution
COV_THR = 0.10                              # frozen, same as docs/1494


def update_ledger(lo, hi, d, hit):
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


def shrink(lo_i, hi_i, lo_g, hi_g, lam):
    return (lam * lo_i + (1 - lam) * lo_g,
            lam * hi_i + (1 - lam) * hi_g)


def judge(recon_ok, n_aud, cov, best_lam, best_sound, best_excl,
          g_sound, g_excl, r_sound, r_excl):
    """Frozen tree, docs/1496 s4.  P6 outranks all; P4 outranks P1/P2/P3/P5.

    best = interior lam in (0,1) with highest pooled sound rate; tie -> higher
    excluded mean.  Selection rule frozen pre-execution, no post-hoc picking.
    """
    if not recon_ok:
        return "P6_replay_fail"
    if n_aud == 0:
        return "P5_no_data"
    if cov < COV_THR:
        return "P4_coverage_fail"
    if best_lam is None:
        return "P5_no_interior"
    if best_sound > max(g_sound, r_sound) and best_excl >= min(g_excl, r_excl):
        return "P1_shrinkage_wins"
    if best_sound >= max(g_sound, r_sound) or best_excl >= max(g_excl, r_excl):
        return "P2_partial_gain"
    return "P3_no_gain"


def mutations():
    cases = [
        {"id": "V1_recon_first", "rec": False, "n": 100, "cov": 0.5,
         "bl": 0.5, "bs": 0.9, "be": 0.4, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P6_replay_fail"},
        {"id": "V2_no_data", "rec": True, "n": 0, "cov": 0.0,
         "bl": None, "bs": 0, "be": 0, "gs": 0, "ge": 0, "rs": 0, "re": 0,
         "expected": "P5_no_data"},
        {"id": "V3_coverage_outranks", "rec": True, "n": 100, "cov": 0.05,
         "bl": 0.5, "bs": 0.9, "be": 0.4, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P4_coverage_fail"},
        {"id": "V4_shrinkage_wins", "rec": True, "n": 100, "cov": 0.5,
         "bl": 0.5, "bs": 0.9, "be": 0.3, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P1_shrinkage_wins"},
        {"id": "V5_partial_sound_only", "rec": True, "n": 100, "cov": 0.5,
         "bl": 0.5, "bs": 0.85, "be": 0.1, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P2_partial_gain"},
        {"id": "V6_partial_info_only", "rec": True, "n": 100, "cov": 0.5,
         "bl": 0.5, "bs": 0.5, "be": 0.45, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P2_partial_gain"},
        {"id": "V7_no_gain", "rec": True, "n": 100, "cov": 0.5,
         "bl": 0.5, "bs": 0.5, "be": 0.1, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P3_no_gain"},
        {"id": "V8_no_interior", "rec": True, "n": 100, "cov": 0.5,
         "bl": None, "bs": 0, "be": 0, "gs": 0.6, "ge": 0.4,
         "rs": 0.8, "re": 0.2, "expected": "P5_no_interior"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["n"], c["cov"], c["bl"], c["bs"],
                         c["be"], c["gs"], c["ge"], c["rs"], c["re"])
        c["pass"] = c["got"] == c["expected"]
    # V9/V10: two-end shrinkage identities (owner requirement)
    lo_g, hi_g, lo_i, hi_i = 0.7, 1.4, 0.5, 2.0
    cases.append({"id": "V9_lam0_equals_global",
                  "pass": shrink(lo_i, hi_i, lo_g, hi_g, 0.0) == (lo_g, hi_g)})
    cases.append({"id": "V10_lam1_equals_per",
                  "pass": shrink(lo_i, hi_i, lo_g, hi_g, 1.0) == (lo_i, hi_i)})
    # V11: shrinkage never inverts when both inputs are ordered
    ok = True
    for lam in LAM_GRID:
        a, b = shrink(0.5, 2.0, 0.7, 1.4, lam)
        ok = ok and a <= b
    cases.append({"id": "V11_no_inversion", "pass": ok})
    # V12: reopening + isolation (same as docs/1494)
    _, hi = update_ledger(0.5, 1.0, 2.0, True)
    cases.append({"id": "V12_reopen_up", "pass": hi > 1.0})
    lo, _ = update_ledger(0.9, 6.0, 0.4, False)
    cases.append({"id": "V13_reopen_down", "pass": lo < 0.9})
    return cases


def main():
    if not LIVES.exists():
        print("VERDICT: P5_no_data (archive missing)")
        return 0
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra = j["lives"]["ra2"]

    # ---- replay facts (identical rule to docs/1494/1495) ------------------
    life_rows = []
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
            fact_count[eid] = fact_count.get(eid, 0) + 1
            g_lo, g_hi = update_ledger(g_lo, g_hi, d, hit)
            a, b = per.get(eid, PRIOR)
            per[eid] = update_ledger(a, b, d, hit)
            touched[eid] = True
        life_rows.append({"band": rec["band"], "family": rec["family"],
                          "seed": rec["seed"], "g_lo": g_lo, "g_hi": g_hi,
                          "per": {e: list(v) for e, v in per.items()},
                          "touched": sorted(touched)})

    all_eids = sorted({e for lr in life_rows for e in lr["touched"]})
    sim = {}
    for S in SIM_SEEDS:
        rng = random.Random(S)
        sim[S] = {e: rng.uniform(*R_DOMAIN) for e in all_eids}

    # ---- audit per lam per seed -------------------------------------------
    grid = {}
    for lam in LAM_GRID:
        pooled = []
        per_seed = {}
        for S in SIM_SEEDS:
            auds = []
            for lr in life_rows:
                for eid in lr["touched"]:
                    rt = sim[S][eid]
                    pl, ph = shrink(*lr["per"][eid], lr["g_lo"], lr["g_hi"],
                                    lam)
                    auds.append({"sound": bool(pl <= rt <= ph),
                                 "excl": excluded_fraction(pl, ph),
                                 "width": ph - pl})
            n = len(auds)
            per_seed[str(S)] = {
                "sound_rate": sum(a["sound"] for a in auds) / n,
                "excluded_mean": statistics.mean(a["excl"] for a in auds)}
            pooled.extend(auds)
        n = len(pooled)
        grid[str(lam)] = {
            "lam": lam, "n_audits": n,
            "sound_rate": sum(a["sound"] for a in pooled) / n,
            "excluded_mean": statistics.mean(a["excl"] for a in pooled),
            "width_median": statistics.median(a["width"] for a in pooled),
            "per_seed": per_seed}

    g = grid["0.0"]
    r = grid["1.0"]
    # ---- two-end reconciliation against docs/1495 pooled rates ------------
    recon_ok = False
    recon_detail = {"ref_exists": REF.exists()}
    if REF.exists():
        ref = json.loads(REF.read_text(encoding="utf-8"))
        rp = ref.get("pooled", {})
        tol = 1e-9
        ok0 = (abs(g["sound_rate"] - rp.get("g_sound_rate", -1)) < tol
               and abs(g["excluded_mean"] - rp.get("g_excluded_mean", -1)) < tol)
        ok1 = (abs(r["sound_rate"] - rp.get("r_sound_rate", -1)) < tol
               and abs(r["excluded_mean"] - rp.get("r_excluded_mean", -1)) < tol)
        recon_ok = ok0 and ok1
        recon_detail.update({"lam0_matches_G": ok0, "lam1_matches_R": ok1,
                             "ref_g_sound": rp.get("g_sound_rate"),
                             "ref_r_sound": rp.get("r_sound_rate")})

    cov = sum(1 for e in all_eids if fact_count.get(e, 0) >= 2) / len(all_eids)
    interior = [lam for lam in LAM_GRID if 0.0 < lam < 1.0]
    best_lam = max(interior, key=lambda l: (grid[str(l)]["sound_rate"],
                                            grid[str(l)]["excluded_mean"]))
    b = grid[str(best_lam)]
    verdict = judge(recon_ok, b["n_audits"], cov, best_lam,
                    b["sound_rate"], b["excluded_mean"],
                    g["sound_rate"], g["excluded_mean"],
                    r["sound_rate"], r["excluded_mean"])
    mut = mutations()
    payload = {
        "prereg": "docs/1496 (owner move 2, ledger D-2026-11-16-02)",
        "date": "2026-11-16", "verdict": verdict,
        "design": "audit-time shrinkage lo_i<-lam*lo_i+(1-lam)*lo_global "
                  "(hi likewise) on the SAME device as docs/1495: V18 archive, "
                  "identical update rule, 3 frozen sim seeds; lam grid frozen "
                  "pre-execution; two-end reconciliation vs docs/1495",
        "lam_grid_frozen": list(LAM_GRID),
        "sim_seeds_frozen": list(SIM_SEEDS),
        "best_interior_lam": best_lam,
        "selection_rule": "highest pooled sound rate among interior lam; "
                          "tie -> higher excluded mean; frozen, no picking",
        "grid": grid,
        "coverage_frac_ge2facts": cov,
        "reconcile_1495": recon_detail, "recon_ok": recon_ok,
        "honest_premises": [
            "counterfactual audit: simulated r_i is not V18's real radius",
            "shrinkage is applied at AUDIT time; the raw ledgers and facts "
            "are unchanged from docs/1495",
            "margin formula unchanged (0.25*d, docs/1456)"],
        "limits": "zero new band; pure archive recomputation; no agent rerun; "
                  "no src/world/criterion/default-flag change; endpoint never "
                  "uses survival; does not overturn R3/T1/C3/D1/E3/P2/M3/L3/"
                  "D3/N2",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| recon_1495", recon_ok,
          "| best interior lam", best_lam, "| coverage %.4f" % cov)
    print("  %-5s %8s %8s %8s" % ("lam", "sound", "excl", "width"))
    for lam in LAM_GRID:
        s = grid[str(lam)]
        print("  %-5.2f %8.4f %8.4f %8.4f"
              % (lam, s["sound_rate"], s["excluded_mean"], s["width_median"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())