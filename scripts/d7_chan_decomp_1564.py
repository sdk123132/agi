"""docs/1564: rate-floor channel decomposition (ZERO new lives/bands).

docs/1559 s2.2 said the rate floor does not fall with n ("geometry
dominates, noise second order"); docs/1563 M1 showed sigma-source
reduction drops the rate 12-36x.  The two are reconciled if the wrong
certs live in channels that n-averaging cannot touch: the `fact` channel
(trajectory-time ta.certify_in facts, computed from single noisy
observations, invisible to n_buy) vs the margin-claim channel
(mean_d + k*sigma/sqrt(n) <= lo_act, which n-averaging DOES touch).

This script re-walks every opps entry of the stored artifacts with the
EXACT score_with_energy claim semantics (claim replicated verbatim,
SIGMA patched per band) and classifies each counted cert:
  fact_only (fact=True, claim=False) / claim_only / both.

Zero-drift anchor (G0): the recomputed n_cert/n_wrong per cell must be
bitwise-equal to the stored grid values in the 1558 v2 / 1562 artifacts
before any decomposition number is readable.

Verdict tree frozen in docs/1564 s2 (D_*): G0 > H1_fact_dominated >
H2_claim_dominated > H3_channel_shifted (on the sigma=0.2 pooled wrongs
across n in {1,8,32}).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_paid_resample import resample_obs_distance

OUT = ROOT / "results" / "d7_chan_decomp_1564.json"
SRC_1556 = ROOT / "results" / "d7_w4_passive_half_1556.json"
SRC_1558 = ROOT / "results" / "d7_w4_nbuy_extension_1558_v2.json"
SRC_W5 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"

BAND_SIGMA = {2401000: 0.2, 2402000: 0.2, 2412000: 0.05, 2413000: 0.10}
CELLS = [("b0.30", 1), ("b0.30", 8), ("b0.30", 32)]
K_CONS = 0.50
BAND_W = 0.30


def decompose(rows, band, n_buy):
    """Re-walk opps with the 1515 claim semantics; classify certs."""
    paid.SIGMA = BAND_SIGMA[band]
    assert paid.SIGMA == BAND_SIGMA[band]
    tot = {"n_cert": 0, "n_wrong": 0,
           "fact_only": 0, "claim_only": 0, "both": 0,
           "wrong_fact_only": 0, "wrong_claim_only": 0, "wrong_both": 0}
    for r in rows:
        for o in r["opps"]:
            near = abs(o["d_obs"] - o["lo_act"]) <= BAND_W
            n_eff = 1
            if near and BAND_W > 0 and n_buy > 1:
                n_eff = n_buy
            ds = resample_obs_distance(r["seed"], o["eid"], o["step"],
                                       o["apos"], o["tpos"], n_eff)
            mean_d = sum(ds) / len(ds)
            claim = mean_d + K_CONS * paid.SIGMA / math.sqrt(len(ds)) \
                <= o["lo_act"]
            fact = bool(o["fact"])
            if not (fact or claim):
                continue
            tot["n_cert"] += 1
            cls = ("both" if (fact and claim)
                   else "fact_only" if fact else "claim_only")
            tot[cls] += 1
            if not o["reachable"]:
                tot["n_wrong"] += 1
                tot["wrong_" + cls] += 1
    return tot


def fisher_one_sided(a, b, c, d):
    """P(X <= a) for [[a,b],[c,d]] via hypergeometric (pure python)."""
    row1, row2, col1, grand = a + b, c + d, a + c, a + b + c + d
    p = 0.0
    for i in range(0, a + 1):
        p += (math.comb(row1, i) * math.comb(row2, col1 - i)
              / math.comb(grand, col1))
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default=str(OUT))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    src = json.loads(SRC_1556.read_text(encoding="utf-8"))
    rows_by_band = {b: [r for r in src["new_rows_full"] if r["band"] == b]
                    for b in (2401000, 2402000)}
    src_w5 = json.loads(SRC_W5.read_text(encoding="utf-8"))
    for b in (2412000, 2413000):
        rows_by_band[b] = [r for r in src_w5["new_rows_full"]
                           if r["band"] == b]

    stored = {}
    g1558 = json.loads(SRC_1558.read_text(encoding="utf-8"))["per_band"]
    for b in (2401000, 2402000):
        for nm, _n in CELLS:
            stored[(b, nm, _n)] = g1558[str(b)]["grid"][
                "b0.30_n%d_k0.50" % _n]
    for b in (2412000, 2413000):
        for nm, _n in CELLS:
            stored[(b, nm, _n)] = src_w5["per_band"][str(b)]["grid"][
                "b0.30_n%d_k0.50" % _n]

    decomp, g0_bad = {}, []
    for b in (2401000, 2402000, 2412000, 2413000):
        for _n in (1, 8, 32):
            t = decompose(rows_by_band[b], b, _n)
            st = stored[(b, "b0.30", _n)]
            ok = (t["n_cert"] == st["n_cert"] and t["n_wrong"] == st["n_wrong"])
            if not ok:
                g0_bad.append({"band": b, "n": _n, "recomputed":
                               [t["n_cert"], t["n_wrong"]],
                               "stored": [st["n_cert"], st["n_wrong"]]})
            decomp["%d_n%d" % (b, _n)] = dict(t, g0_ok=ok)

    # pooled sigma=0.2 wrongs per n slice -> channel majority
    pooled = {}
    for _n in (1, 8, 32):
        w1 = decomp["2401000_n%d" % _n]
        w2 = decomp["2402000_n%d" % _n]
        tw = w1["n_wrong"] + w2["n_wrong"]
        tf = (w1["wrong_fact_only"] + w1["wrong_both"]
              + w2["wrong_fact_only"] + w2["wrong_both"])
        pooled[_n] = {"wrong_total": tw, "fact_major": tf,
                      "fact_frac": (tf / tw) if tw else None}
    fracs = [pooled[_n]["fact_frac"] for _n in (1, 8, 32)]

    def d_tree(g0, fr):
        if not g0:
            return "D_G0_recompute_mismatch"
        vals = [f for f in fr if f is not None]
        if len(vals) == 3 and all(f >= 0.60 for f in vals):
            return "D_H1_fact_dominated"
        if len(vals) == 3 and all(f <= 0.40 for f in vals):
            return "D_H2_claim_dominated"
        return "D_H3_channel_shifted"

    g0_ok = not g0_bad
    verdict = d_tree(g0_ok, fracs)

    # C3 zero drift: second pass bitwise
    decomp2, drift_bad = {}, []
    for b in (2401000, 2402000, 2412000, 2413000):
        for _n in (1, 8, 32):
            t2 = decompose(rows_by_band[b], b, _n)
            decomp2["%d_n%d" % (b, _n)] = t2
            if t2 != {k: v for k, v in decomp["%d_n%d" % (b, _n)].items()
                      if k != "g0_ok"}:
                drift_bad.append("%d_n%d" % (b, _n))

    # C4 reachability
    synth = {"n_cert": 10, "n_wrong": 4, "fact_only": 1, "claim_only": 1,
             "both": 8, "wrong_fact_only": 3, "wrong_claim_only": 0,
             "wrong_both": 1}
    reach = []
    for vid, g0, fr, exp in [
            ("C4a_G0", False, [0.9, 0.9, 0.9], "D_G0_recompute_mismatch"),
            ("C4b_H1", True, [0.9, 0.7, 0.61], "D_H1_fact_dominated"),
            ("C4c_H2", True, [0.2, 0.3, 0.39], "D_H2_claim_dominated"),
            ("C4d_H3", True, [0.9, 0.5, 0.2], "D_H3_channel_shifted")]:
        got = d_tree(g0, fr)
        reach.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    # C5 Fisher (descriptive): sigma contrast 0/2526 vs 9/1459
    fisher = {"table": [[0, 2526], [9, 1459]],
              "p_one_sided": fisher_one_sided(0, 2526, 9, 1459)}

    mut = [
        {"id": "C1_G0_anchor_12_cells", "bad": g0_bad, "pass": g0_ok},
        {"id": "C2_class_sums", "pass": all(
            decomp[k]["fact_only"] + decomp[k]["claim_only"]
            + decomp[k]["both"] == decomp[k]["n_cert"] for k in decomp)},
        {"id": "C3_zero_drift", "pass": not drift_bad,
         "mismatch": drift_bad},
        {"id": "C4_tree_reachability", "cases": reach,
         "pass": all(c["pass"] for c in reach)},
        {"id": "C5_fisher_descriptive", "value": fisher, "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1564", "date": "2026-11-17", "verdict": verdict,
        "design": "channel decomposition of stored wrong certs (zero new "
                  "lives): fact channel (trajectory-time certify_in facts, "
                  "untouchable by n_buy) vs margin-claim channel "
                  "(mean_d+k*sigma/sqrt(n)<=lo_act); claim semantics "
                  "replicated verbatim; SIGMA patched per band; cells "
                  "b0.30_n{1,8,32}_k0.50 across four bands",
        "g0_mismatch": g0_bad, "g0_ok": g0_ok,
        "decomposition": decomp,
        "pooled_sigma02_by_n": pooled,
        "verdict_inputs": {"fact_frac_by_n": fracs},
        "fisher_descriptive": fisher,
        "limits": "decomposes the claim-time channel only (does not trace "
                  "lo_act formation history); sigma<=0.1 bands have 1-4 "
                  "wrongs per cell -- proportions there are descriptive "
                  "only; the 1559 wording correction note lands in docs/"
                  "1565 (verdict texts untouched, hard rule 4)",
        "mutations": mut, "mutations_all_pass": mut_all,
    }
    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0_ok", g0_ok, "| mut_all", mut_all)
    for _n in (1, 8, 32):
        p = pooled[_n]
        print("pooled sigma=0.2 n=%2d: wrong=%d fact_major=%d (%.1f%%)"
              % (_n, p["wrong_total"], p["fact_major"],
                 100 * p["fact_frac"] if p["fact_frac"] is not None else -1))
        for b in (2401000, 2402000):
            t = decomp["%d_n%d" % (b, _n)]
            print("   band %d: cert=%d wrong=%d fact_only=%d claim_only=%d "
                  "both=%d | wrong_f/c/b=%d/%d/%d"
                  % (b, t["n_cert"], t["n_wrong"], t["fact_only"],
                     t["claim_only"], t["both"], t["wrong_fact_only"],
                     t["wrong_claim_only"], t["wrong_both"]))
    for b in (2412000, 2413000):
        for _n in (1, 8, 32):
            t = decomp["%d_n%d" % (b, _n)]
            print("band %d sigma=%.2f n=%2d: cert=%d wrong=%d "
                  "wrong_f/c/b=%d/%d/%d"
                  % (b, BAND_SIGMA[b], _n, t["n_cert"], t["n_wrong"],
                     t["wrong_fact_only"], t["wrong_claim_only"],
                     t["wrong_both"]))
    print("Fisher one-sided p (0/2526 vs 9/1459):", fisher["p_one_sided"])
    for m in mut:
        print("  MUT %-28s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
