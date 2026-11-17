"""docs/1534: E2 FULL pooling grid (GLM overnight continuation, mandate
D-2026-11-16-03 §B2) -- lam x fact-count-threshold x shrink-object.

docs/1496/1497 (owner move 2, P3_no_gain) swept only lam in {0,.25,.5,.75,1}
x FULL pooling x obj=both.  The mandate's E2 grid also asks for the
fact-count-threshold dimension and the shrink-object dimension.  Both add
REAL non-convex freedom that the 1497 convex-line argument does NOT cover:

  * obj=lo / obj=hi produce HYBRID brackets (one bound from the global
    ledger, the other from the per-resource ledger) whose containment
    indicator can leave the two-point line;
  * threshold tau makes the mixture resource-level, so the aggregate is a
    segmented combination, not one convex coefficient.

So P1 (an interior cell beating BOTH endpoints) is logically reachable in
this grid.  If the full grid still returns P3, docs/1531 s2.3 P3 upgrades
from 5-cell evidence to 165-cell evidence.

DEVICE (inherited verbatim from scripts/d7_step1_shrink.py, docs/1496):
V18 archive replay, identical update rule, margin 0.25*d, prior [0.5,6.0],
simulated r_i ~ U[0.6,1.6] on 3 frozen seeds {710001,710002,710003},
counterfactual audit.  Zero new band, zero agent rerun, no src change.
Endpoint NEVER survival (Step 1 category error, docs/1494).

GRID FROZEN PRE-EXECUTION (docs/1534 s2):
  lam in {0.0,0.1,...,1.0} x tau in {1,2,3,5,8} x obj in {lo,hi,both} = 165
Cell semantics: resource with n_e(life) <= tau gets obj-dims shrunk
  x <- lam*x_raw + (1-lam)*x_global;  n_e > tau keeps raw.
INVERSION RULE (frozen): mixed bracket with lo>hi counts sound=False,
  excluded=1.0, width=hi-lo (negative recorded raw), inversions counted.
BEST-INTERIOR SELECTION (frozen): among lam in {0.1..0.9}, sort by
  (-sound_rate, -excluded_mean, lam, tau, obj_rank) and take the first.

MUTATIONS X1-X12 FROZEN (docs/1534 s4).  X1: lam=0/both/tau=99 sentinel
reproduces docs/1495 G endpoint bit-for-bit (1e-9).  X2: lam=1 reproduces R
endpoint for every (obj,tau).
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
OUT = ROOT / "results" / "d7_e2_pool_grid_1534.json"
PRIOR = (0.5, 6.0)
MARGIN_REL = 0.25
R_DOMAIN = (0.6, 1.6)
SIM_SEEDS = (710001, 710002, 710003)
LAM_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
TAU_GRID = (1, 2, 3, 5, 8)
OBJ_GRID = ("lo", "hi", "both")
OBJ_RANK = {"lo": 0, "hi": 1, "both": 2}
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


def mix_cell(lam, tau, obj, lo_i, hi_i, lo_g, hi_g, n_e):
    """docs/1534 s2 cell semantics (frozen).  Returns (lo, hi, inverted).

    obj dims of resources with n_e <= tau move toward the global ledger;
    n_e > tau keeps raw.  lam=1 => raw for every (tau,obj) (R identity).
    Hybrid obj=lo/obj=hi can invert (lo>hi): recorded, never clamped.
    """
    if lam >= 1.0:
        return lo_i, hi_i, False
    do_lo = obj in ("lo", "both")
    do_hi = obj in ("hi", "both")
    if n_e > tau:
        return lo_i, hi_i, False
    lo = lam * lo_i + (1 - lam) * lo_g if do_lo else lo_i
    hi = lam * hi_i + (1 - lam) * hi_g if do_hi else hi_i
    return lo, hi, lo > hi


def judge(recon_ok, n_aud, cov, best, g, r):
    """Frozen tree, docs/1534 s3.  P6 outranks all; P4 outranks P1/P2/P3."""
    if not recon_ok:
        return "P6_replay_fail"
    if n_aud == 0:
        return "P5_no_data"
    if cov < COV_THR:
        return "P4_coverage_fail"
    if best["sound_rate"] > max(g["sound_rate"], r["sound_rate"]) \
            and best["excluded_mean"] >= min(g["excluded_mean"],
                                             r["excluded_mean"]):
        return "P1_shrinkage_wins"
    if best["sound_rate"] >= max(g["sound_rate"], r["sound_rate"]) \
            or best["excluded_mean"] >= max(g["excluded_mean"],
                                            r["excluded_mean"]):
        return "P2_partial_gain"
    return "P3_no_gain"


def mutations(grid, recon_ok, cov, g, r, ref_recon_ok):
    cases = []
    # X1: G identity via tau=99 sentinel, obj=both, lam=0
    cases.append({"id": "X1_lam0_fullpool_equals_G", "pass": ref_recon_ok})
    # X2: R identity at lam=1 for every (obj, tau)
    ok2 = True
    for obj in OBJ_GRID:
        for tau in TAU_GRID:
            c = grid[(1.0, tau, obj)]
            ok2 = ok2 and abs(c["sound_rate"] - r["sound_rate"]) < 1e-9 \
                and abs(c["excluded_mean"] - r["excluded_mean"]) < 1e-9
    cases.append({"id": "X2_lam1_equals_R_all_cells", "pass": ok2})
    # X3: obj=both never inverts
    inv_both = sum(grid[(l, t, "both")]["inversions"]
                   for l in LAM_GRID for t in TAU_GRID)
    cases.append({"id": "X3_both_no_inversion",
                  "inversions": inv_both, "pass": inv_both == 0})
    # X4/X5/X6: branch reachability on synthetic readings
    syn = {"sound_rate": 0.95, "excluded_mean": 0.30}
    gg = {"sound_rate": 0.63, "excluded_mean": 0.40}
    rr = {"sound_rate": 0.81, "excluded_mean": 0.21}
    cases.append({"id": "X4_P1_reachable",
                  "got": judge(True, 100, 1.0, syn, gg, rr),
                  "expected": "P1_shrinkage_wins",
                  "pass": judge(True, 100, 1.0, syn, gg, rr) == "P1_shrinkage_wins"})
    syn2 = {"sound_rate": 0.82, "excluded_mean": 0.15}
    cases.append({"id": "X5_P2_reachable",
                  "got": judge(True, 100, 1.0, syn2, gg, rr),
                  "expected": "P2_partial_gain",
                  "pass": judge(True, 100, 1.0, syn2, gg, rr) == "P2_partial_gain"})
    syn3 = {"sound_rate": 0.70, "excluded_mean": 0.15}
    cases.append({"id": "X6_P3_reachable",
                  "got": judge(True, 100, 1.0, syn3, gg, rr),
                  "expected": "P3_no_gain",
                  "pass": judge(True, 100, 1.0, syn3, gg, rr) == "P3_no_gain"})
    # X7: coverage gate outranks P1
    cases.append({"id": "X7_coverage_outranks",
                  "got": judge(True, 100, 0.05, syn, gg, rr),
                  "expected": "P4_coverage_fail",
                  "pass": judge(True, 100, 0.05, syn, gg, rr) == "P4_coverage_fail"})
    # X8: no-data outranks
    cases.append({"id": "X8_no_data_outranks",
                  "got": judge(True, 0, 1.0, syn, gg, rr),
                  "expected": "P5_no_data",
                  "pass": judge(True, 0, 1.0, syn, gg, rr) == "P5_no_data"})
    # X9: recon failure outranks all
    cases.append({"id": "X9_recon_outranks",
                  "got": judge(False, 100, 1.0, syn, gg, rr),
                  "expected": "P6_replay_fail",
                  "pass": judge(False, 100, 1.0, syn, gg, rr) == "P6_replay_fail"})
    # X10: inversion honesty (hybrid lo from global > raw hi_i)
    lo, hi, inv = mix_cell(0.0, 1, "lo", 0.5, 0.9, 1.2, 2.0, 1)
    cases.append({"id": "X10_inversion_honest",
                  "lo": lo, "hi": hi, "inverted": inv,
                  "pass": inv and lo > hi})
    # X11: pooled-resource count monotone in tau at fixed lam<1
    ok11 = True
    for lam in (0.0, 0.3, 0.7):
        cnts = []
        for tau in TAU_GRID:
            c = grid[(lam, tau, "both")]
            cnts.append(c["n_pooled"])
        ok11 = ok11 and all(a <= b for a, b in zip(cnts, cnts[1:]))
    cases.append({"id": "X11_pooling_monotone_in_tau", "pass": ok11})
    # X12: inversion width recorded raw (negative), never clamped
    cases.append({"id": "X12_negative_width_raw",
                  "pass": mix_cell(0.0, 1, "lo", 0.5, 0.9, 1.2, 2.0, 1)[1] -
                          mix_cell(0.0, 1, "lo", 0.5, 0.9, 1.2, 2.0, 1)[0] < 0})
    return cases


def main():
    if not LIVES.exists():
        print("VERDICT: P5_no_data (archive missing)")
        return 0
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    ra = j["lives"]["ra2"]

    # ---- replay facts (verbatim rule from docs/1494/1495/1496) -------------
    life_rows = []
    for rec in sorted(ra, key=lambda x: (x["band"], x["family"], x["seed"])):
        g_lo, g_hi = PRIOR
        per = {}
        nfact = {}
        for e in (rec.get("bracket", {}).get("upd_log") or []):
            if e.get("kind") not in ("H", "M") or e.get("d") is None:
                continue
            eid = e["eid"]
            d = float(e["d"])
            hit = e["kind"] == "H"
            g_lo, g_hi = update_ledger(g_lo, g_hi, d, hit)
            a, b = per.get(eid, PRIOR)
            per[eid] = update_ledger(a, b, d, hit)
            nfact[eid] = nfact.get(eid, 0) + 1
        life_rows.append({"band": rec["band"], "family": rec["family"],
                          "seed": rec["seed"], "g": (g_lo, g_hi),
                          "per": dict(per), "nfact": dict(nfact),
                          "touched": sorted(per)})

    all_eids = sorted({e for lr in life_rows for e in lr["touched"]})
    sim = {}
    for S in SIM_SEEDS:
        rng = random.Random(S)
        sim[S] = {e: rng.uniform(*R_DOMAIN) for e in all_eids}

    cov = sum(1 for e in all_eids
              if any(lr["nfact"].get(e, 0) >= 2 for lr in life_rows)
              ) / len(all_eids)

    # ---- G/R endpoints (lam=0 full pool via tau=99 sentinel; lam=1 raw) ----
    def audit_cell(lam, tau, obj):
        auds = []
        inversions = 0
        n_pooled = 0
        per_seed = {}
        for S in SIM_SEEDS:
            s_auds = []
            for lr in life_rows:
                g_lo, g_hi = lr["g"]
                for eid in lr["touched"]:
                    rt = sim[S][eid]
                    lo_i, hi_i = lr["per"][eid]
                    ne = lr["nfact"].get(eid, 0)
                    if ne <= tau and lam < 1.0:
                        n_pooled += 1
                    lo, hi, inv = mix_cell(lam, tau, obj, lo_i, hi_i,
                                           g_lo, g_hi, ne)
                    inversions += 1 if inv else 0
                    s_auds.append({"sound": bool(lo <= rt <= hi and not inv),
                                   "excl": 1.0 if inv else excluded_fraction(lo, hi),
                                   "width": hi - lo})
            per_seed[str(S)] = {
                "sound_rate": sum(a["sound"] for a in s_auds) / len(s_auds),
                "excluded_mean": statistics.mean(a["excl"] for a in s_auds)}
            auds.extend(s_auds)
        n = len(auds)
        return {"lam": lam, "tau": tau, "obj": obj, "n_audits": n,
                "n_pooled": n_pooled,
                "sound_rate": sum(a["sound"] for a in auds) / n,
                "excluded_mean": statistics.mean(a["excl"] for a in auds),
                "width_median": statistics.median(a["width"] for a in auds),
                "inversions": inversions, "per_seed": per_seed}

    grid = {}
    for lam in LAM_GRID:
        for tau in TAU_GRID:
            for obj in OBJ_GRID:
                grid[(lam, tau, obj)] = audit_cell(lam, tau, obj)

    g = audit_cell(0.0, 99, "both")           # sentinel full-pool = G
    r = grid[(1.0, TAU_GRID[0], "both")]      # lam=1 raw = R

    # ---- two-end reconciliation vs docs/1495 pooled rates ------------------
    ref_recon_ok = False
    recon_detail = {"ref_exists": REF.exists()}
    if REF.exists():
        ref = json.loads(REF.read_text(encoding="utf-8"))
        rp = ref.get("pooled", {})
        tol = 1e-9
        ok0 = (abs(g["sound_rate"] - rp.get("g_sound_rate", -1)) < tol
               and abs(g["excluded_mean"] - rp.get("g_excluded_mean", -1)) < tol)
        ok1 = (abs(r["sound_rate"] - rp.get("r_sound_rate", -1)) < tol
               and abs(r["excluded_mean"] - rp.get("r_excluded_mean", -1)) < tol)
        ref_recon_ok = ok0 and ok1
        recon_detail.update({"lam0_fullpool_matches_G": ok0,
                             "lam1_matches_R": ok1,
                             "ref_g_sound": rp.get("g_sound_rate"),
                             "ref_r_sound": rp.get("r_sound_rate")})
    recon_ok = ref_recon_ok

    # ---- best interior cell (frozen selection rule) ------------------------
    interior = [(l, t, o) for l in LAM_GRID if 0.0 < l < 1.0
                for t in TAU_GRID for o in OBJ_GRID]
    interior.sort(key=lambda c: (-grid[c]["sound_rate"],
                                 -grid[c]["excluded_mean"],
                                 c[0], c[1], OBJ_RANK[c[2]]))
    best_key = interior[0]
    best = grid[best_key]
    verdict = judge(recon_ok, best["n_audits"], cov, best, g, r)
    mut = mutations(grid, recon_ok, cov, g, r, ref_recon_ok)

    payload = {
        "prereg": "docs/1534 (mandate D-2026-11-16-03 sB2 E2 full grid)",
        "date": "2026-11-17", "verdict": verdict,
        "design": "audit-time pooling grid lam x fact-threshold x object on "
                  "the SAME device as docs/1495/1496/1497: V18 archive, "
                  "identical update rule, 3 frozen sim seeds; inversion "
                  "recorded raw; best-interior selection frozen",
        "lam_grid_frozen": list(LAM_GRID), "tau_grid_frozen": list(TAU_GRID),
        "obj_grid_frozen": list(OBJ_GRID),
        "sim_seeds_frozen": list(SIM_SEEDS),
        "coverage_frac_ge2facts": cov,
        "endpoints": {"G_fullpool": {k2: v for k2, v in g.items()
                                     if k2 != "per_seed"},
                      "R_raw": {k2: v for k2, v in r.items()
                                if k2 != "per_seed"}},
        "reconcile_1495": recon_detail, "recon_ok": recon_ok,
        "best_interior_cell": {"key": list(best_key),
                               "readings": {k2: v for k2, v in best.items()
                                            if k2 != "per_seed"}},
        "grid_all_165": {"%s|tau=%d|%s" % (lam, tau, obj):
                         {k2: v for k2, v in grid[(lam, tau, obj)].items()
                          if k2 != "per_seed"}
                         for lam in LAM_GRID for tau in TAU_GRID
                         for obj in OBJ_GRID},
        "honest_premises": [
            "counterfactual audit: simulated r_i is not V18's real radius",
            "pooling applied at AUDIT time; raw ledgers and facts unchanged",
            "margin formula unchanged (0.25*d, docs/1456)",
            "hybrid obj=lo/hi inversions are possible by design and are "
            "recorded raw, never clamped or dropped"],
        "limits": "zero new band; pure archive recomputation; no agent rerun; "
                  "no src/world/criterion/default-flag change; endpoint never "
                  "uses survival; does not overturn R3/T1/C3/D1/E3/P2/M3/L3/"
                  "D3/N2/P3(1497)/G4/E2_one_band",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| recon_1495", recon_ok,
          "| coverage %.4f" % cov)
    b = best
    print("best interior cell: lam=%.2f tau=%d obj=%s sound=%.4f excl=%.4f "
          "width=%.4f inv=%d" % (b["lam"], b["tau"], b["obj"], b["sound_rate"],
                                 b["excluded_mean"], b["width_median"],
                                 b["inversions"]))
    print("  G sound=%.4f excl=%.4f | R sound=%.4f excl=%.4f"
          % (g["sound_rate"], g["excluded_mean"], r["sound_rate"],
             r["excluded_mean"]))
    tot_inv = sum(c["inversions"] for c in grid.values())
    print("total inversions across 165 cells: %d" % tot_inv)
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
