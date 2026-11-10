"""docs/751: a per-life Brier transport test, because the mean-level one cannot be violated.

docs/748 showed the mean-level gate is an identity: with paired arms and a linear model that
carries A, the ATE equals the fit-sample arm gap, so the transport miss equals the difference
between two band gaps and no specification can change the verdict.  A per-life scoring rule
does not collapse: the interaction terms move individual predictions even when the mean does
not move at all.

Design (written down in docs/751 before this ran):
  * same twelve bands and the same seed formula as 745/747 -> the same 4,608 lives;
  * blocks split by parity: fit one half, score the other half, then swap;
  * score = per-life Brier of the counterfactual against the paired arm's observed survival;
  * delta = Brier(plain) - Brier(inter), block-paired, CR1 clustered on bands (G=6);
  * a swap-label null distribution says whether the pairing carries information at all;
  * the old band-split transport is computed with the same statistic, described only.

output: results/causal_scm_brier_20261120.json
usage : python scripts/causal_scm_brier_run.py [--smoke]
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import (BLOCKS, SEEDS, SPECS, cell, fit_spec,  # noqa: E402
                                           stack)
from scripts.causal_scm_v2_run import ANCHORS, ARMS  # noqa: E402
from viability_agi.causal.gates import cluster_robust_mean  # noqa: E402

FIT = [2090000 + 5000 * i for i in range(6)]
TEST = [2120000 + 5000 * i for i in range(6)]
BANDS = FIT + TEST
SRC, TGT, CODE = "cells", "cand", 1.0
GAP_747, ANCHORS_747 = 0.042535, {"5": 0, "10": 0, "20": 2304}
PERM_ITERS = 1000


def run_jobs(jobs, workers):
    with Pool(workers) as pool:
        return pool.map(cell, jobs, chunksize=2)


def design_arrays(keep, arm):
    d = {k: [] for k in ("A", "S", "E20", "M20", "C20", "Y", "anchor")}
    for r in keep:
        v = r["arms"][arm]
        if not v["last"]:
            continue
        d["A"].append(ARMS[arm])
        d["S"].append(v["spawn"])
        d["E20"].append(v["last"]["E20"])
        d["M20"].append(v["last"]["M20"])
        d["C20"].append(v["last"]["C20"])
        d["Y"].append(float(v["alive"]))
        d["anchor"].append(v["last"]["anchor"])
    return {k: np.asarray(v, dtype=float) for k, v in d.items()}


def block_errors(rows, scm, parity=None, src=SRC, tgt=TGT, code=CODE):
    """(band, block) -> per-life squared error of the counterfactual against the paired arm."""
    out = {}
    for band in BANDS:
        for b in range(BLOCKS):
            if parity is not None and b % 2 != parity:
                continue
            keep = [r for r in rows if r["band"] == band and r["block"] == b
                    and r["arms"][src]["last"]]
            if not keep:
                continue
            p = scm.counterfactual(design_arrays(keep, src), code)["Y"]
            y = np.asarray([float(r["arms"][tgt]["alive"]) for r in keep])
            out[(band, b)] = (np.clip(p, 0.0, 1.0) - y) ** 2
    return out


def sign_p(k, n):
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def compare(ep, ei, iters=PERM_ITERS, seed=0):
    keys = sorted(set(ep) & set(ei))
    clusters = {}
    deltas = {}
    for band, b in keys:
        d = float(ep[(band, b)].mean() - ei[(band, b)].mean())
        deltas[(band, b)] = d
        clusters.setdefault(band, []).append(d)
    cr = cluster_robust_mean(clusters)
    obs = cr["mean"]
    if obs is None:  # too few clusters (smoke only): report, do not pretend
        return {"mean": None, "ci95": [None, None], "mde": None, "g": cr["g"],
                "n": cr["n"], "blocks_positive": None, "blocks": len(keys),
                "sign_p": None, "perm_p": None, "perm_p95_abs": None,
                "brier_plain": round(float(np.mean([ep[k].mean() for k in keys])), 6),
                "brier_inter": round(float(np.mean([ei[k].mean() for k in keys])), 6)}
    pos = sum(1 for d in deltas.values() if d > 0)
    rng = np.random.default_rng(seed)
    null = []
    for _ in range(iters):
        acc = 0.0
        for k in keys:
            a, b = (ep[k], ei[k]) if rng.random() >= 0.5 else (ei[k], ep[k])
            acc += a.mean() - b.mean()
        null.append(acc / len(keys))
    null = np.asarray(null)
    return {"mean": obs, "ci95": cr["ci95"], "mde": cr["mde"], "g": cr["g"], "n": cr["n"],
            "blocks_positive": pos, "blocks": len(keys), "sign_p": round(sign_p(pos, len(keys)), 4),
            "perm_p": round(float((np.abs(null) >= abs(obs)).mean()), 4),
            "perm_p95_abs": round(float(np.percentile(np.abs(null), 95)), 6),
            "brier_plain": round(float(np.mean([ep[k].mean() for k in keys])), 6),
            "brier_inter": round(float(np.mean([ei[k].mean() for k in keys])), 6)}


def census(rows):
    counts = {str(a): 0 for a in ANCHORS}
    for r in rows:
        for arm in ARMS:
            v = r["arms"][arm]["last"]
            if v:
                counts[str(v["anchor"])] = counts.get(str(v["anchor"]), 0) + 1
    return counts


def _fmt(x):
    return "n/a" if x is None else "%+.6f" % x


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    bands = BANDS
    if smoke:
        BLOCKS = 4
        bands = [2090000, 2120000]
        out_path = os.path.join(ROOT, "logs", "smoke_scm_brier.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_brier_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, b, s) for band in bands
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)

    # ---- zero drift: the same lives must reproduce 747's two device numbers -------------
    d_fit_gap = stack([r for r in rows if r["band"] in FIT], None)
    gap = float(d_fit_gap["Y"][d_fit_gap["A"] == 1].mean()
                - d_fit_gap["Y"][d_fit_gap["A"] == 0].mean()) if len(d_fit_gap["A"]) else float("nan")
    census_fit = census([r for r in rows if r["band"] in FIT]) if not smoke else census(rows)
    device = {"fit_band_arm_gap": round(gap, 6), "gap_747": GAP_747,
              "gap_ok": bool(abs(gap - GAP_747) <= 1e-6 and not smoke),
              "anchor_census": census_fit, "anchors_747": ANCHORS_747,
              "census_ok": bool(census_fit == ANCHORS_747 and not smoke),
              "lives": len(rows) * len(ARMS), "seconds_so_far": round(time.time() - t0, 1)}

    res = {"registry": "docs/751", "specs": ["plain", "inter"], "bands": bands,
           "blocks": BLOCKS, "seeds": SEEDS, "primary_direction": "cells->cand",
           "seed_rows": {"formula": "band + 100*block + seed", "bands": bands,
                         "blocks": BLOCKS, "seeds": SEEDS,
                         "sha256_16": hashlib.sha256(
                             ";".join("%d,%d,%d" % (bd, b, s) for bd in bands
                                      for b in range(BLOCKS) for s in range(SEEDS)
                                      ).encode()).hexdigest()[:16]},
           "device": device, "directions": {}}

    for parity, label in ((0, "fit_even_eval_odd"), (1, "fit_odd_eval_even")):
        d_fit = stack([r for r in rows if r["block"] % 2 == parity], None)
        errs = {}
        for name in ("plain", "inter"):
            scm, _ = fit_spec(d_fit, SPECS[name])
            errs[name] = block_errors(rows, scm, 1 - parity)
        cmp = compare(errs["plain"], errs["inter"])
        cmp["fit_lives"] = int(len(d_fit["A"]))
        res["directions"][label] = cmp

    # ---- pooled over both directions (main cell) ---------------------------------------
    pooled_p, pooled_i = {}, {}
    for parity in (0, 1):
        d_fit = stack([r for r in rows if r["block"] % 2 == parity], None)
        for name, store in (("plain", pooled_p), ("inter", pooled_i)):
            scm, _ = fit_spec(d_fit, SPECS[name])
            for k, v in block_errors(rows, scm, 1 - parity).items():
                if k in store:
                    store[k] = (store[k] + v) / 2.0
                else:
                    store[k] = v
    pooled = compare(pooled_p, pooled_i)
    res["pooled"] = pooled

    # ---- descriptive: mirror direction, constant baseline, band transport ---------------
    mirror = {}
    for name in ("plain", "inter"):
        d_fit = stack([r for r in rows if r["block"] % 2 == 0], None)
        scm, _ = fit_spec(d_fit, SPECS[name])
        mirror[name] = block_errors(rows, scm, 1, src=TGT, tgt=SRC, code=0.0)
    res["mirror"] = compare(mirror["plain"], mirror["inter"])

    fit_rows = [r for r in rows if r["band"] in FIT]
    test_rows = [r for r in rows if r["band"] in TEST]
    const_terms = []
    for parity in (0, 1):
        half = [r for r in rows if r["block"] % 2 == parity]
        other = [r for r in rows if r["block"] % 2 == 1 - parity]
        p_half = float(np.mean([r["arms"][TGT]["alive"] for r in half]))
        y_other = np.asarray([float(r["arms"][TGT]["alive"]) for r in other])
        const_terms.append(float(np.mean((p_half - y_other) ** 2)))
    const_p = float(np.mean([r["arms"][TGT]["alive"] for r in fit_rows]))
    y_eval = np.asarray([float(r["arms"][TGT]["alive"]) for r in test_rows])
    res["constant_baseline"] = {
        "p": round(const_p, 6),
        "brier_on_test": round(float(np.mean((const_p - y_eval) ** 2)), 6),
        "brier_on_the_same_eval_lives": round(float(np.mean(const_terms)), 6),
        "note": "the second number is comparable to the pooled Brier: same held-out blocks, "
                "constant = the fit half's target-arm mean"}
    band_cmp = {}
    for name in ("plain", "inter"):
        d_fit = stack(fit_rows, None)
        scm, _ = fit_spec(d_fit, SPECS[name])
        band_cmp[name] = block_errors(test_rows, scm, None)
    res["band_transport"] = compare(band_cmp["plain"], band_cmp["inter"])

    # ---- verdicts (the four registered rules) ------------------------------------------
    d0 = res["directions"]["fit_even_eval_odd"]["mean"]
    d1 = res["directions"]["fit_odd_eval_even"]["mean"]
    opposite = bool(d0 is not None and d1 is not None and (d0 > 0) != (d1 > 0)
                    and min(abs(d0), abs(d1)) >= pooled["mde"])
    mde = pooled["mde"]
    lo, hi = pooled["ci95"]
    if pooled["mean"] is None or mde is None:
        verdict = "undecidable_no_clusters"
    elif opposite:
        verdict = "undecidable_direction"
    elif abs(pooled["mean"]) < mde:
        verdict = "brier_below_gate"
    elif pooled["mean"] > 0 and lo is not None and lo > 0 and pooled["sign_p"] < 0.05:
        verdict = "interactions_help_brier"
    elif pooled["mean"] < 0 and hi is not None and hi < 0 and pooled["sign_p"] < 0.05:
        verdict = "interactions_hurt_brier"
    else:
        verdict = "undecidable_interval_or_sign"
    res["verdict"] = {"word": verdict, "below_gate": bool(mde is not None
                                                          and abs(pooled["mean"]) < mde),
                      "predicted": "0 < delta <= 0.010",
                      "direction_holds": bool(pooled["mean"] is not None and pooled["mean"] > 0),
                      "magnitude_holds": bool(pooled["mean"] is not None
                                              and 0 < pooled["mean"] <= 0.010),
                      "pairing_informative": bool(pooled["perm_p"] is not None
                                                  and pooled["perm_p"] < 0.05)}
    if pooled["perm_p"] is not None and not res["verdict"]["pairing_informative"]:
        res["verdict"]["word"] = "pairing_not_informative"
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | fit-band gap %.6f (ok=%s) | anchors %s (ok=%s)"
          % (device["lives"], gap, device["gap_ok"], census_fit, device["census_ok"]))
    for label, c in res["directions"].items():
        print("%-18s d %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d p=%.4f | perm p=%.3f | "
              "brier %.4f vs %.4f"
              % (label, c["mean"], c["ci95"][0], c["ci95"][1], c["mde"],
                 c["blocks_positive"], c["blocks"], c["sign_p"], c["perm_p"],
                 c["brier_plain"], c["brier_inter"]))
    print("pooled             d %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d p=%.4f | perm p=%.3f"
          % (pooled["mean"], lo, hi, mde, pooled["blocks_positive"], pooled["blocks"],
             pooled["sign_p"], pooled["perm_p"]))
    print("mirror (described) d %s | band transport d %s"
          % (_fmt(res["mirror"]["mean"]), _fmt(res["band_transport"]["mean"])))
    print("const baseline brier %.4f | verdict %s"
          % (res["constant_baseline"]["brier_on_test"], verdict))
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
