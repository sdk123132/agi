"""docs/775: screen families on the fitting side, then test the L24 advantage once.

docs/772 tried to take the Brier advantage across families by picking `sparse_mid6` directly and
the device gate fired: that pair of band sets barely separates its two arms (+1.3% and -1.4%),
so there was no effect to learn.  This script screens first, and it screens on the FITTING bands
only, from a fixed ordered list, so that choosing a family cannot peek at the evaluation side.

  * for each candidate in config order: run the six fitting bands (2,304 lives) and measure the
    arm gap; take the first with |gap| > threshold;
  * if none passes, report `no_family_with_effect` and stop;
  * otherwise fit both specifications on those six bands (24 blocks) and score the six held-out
    test bands with the per-life Brier of docs/751, judged by docs/775 section 4.

output: results/causal_scm_family_screen_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_family_screen.py [--smoke]
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS, SPECS, fit_spec, stack  # noqa: E402
from scripts.causal_scm_brier_run import (CODE, SRC, TGT, compare, design_arrays,  # noqa: E402
                                          run_jobs)

CFG = os.path.join(ROOT, "configs", "rsi_family_screen_20261120.json")
OUT = os.path.join(ROOT, "results", "causal_scm_family_screen_20261120.json")
STEP = 5000


def window(start: int, n: int) -> list[int]:
    return [start + STEP * i for i in range(n)]


def gap_of(rows, bands) -> float:
    d = stack(rows, set(bands))
    if not len(d["A"]):
        return float("nan")
    return float(d["Y"][d["A"] == 1].mean() - d["Y"][d["A"] == 0].mean())


def eval_l24(rows, fit_bands, test_bands) -> dict:
    idx = {}
    for r in rows:
        idx.setdefault((r["band"], r["block"]), []).append(r)
    d_fit = stack([r for r in rows if r["band"] in fit_bands], None)
    errs = {}
    for name in ("plain", "inter"):
        scm, _ = fit_spec(d_fit, SPECS[name])
        out = {}
        for band in test_bands:
            for blk in range(BLOCKS):
                keep = [r for r in idx.get((band, blk), []) if r["arms"][SRC]["last"]]
                if not keep:
                    continue
                p = scm.counterfactual(design_arrays(keep, SRC), CODE)["Y"]
                y = np.asarray([float(r["arms"][TGT]["alive"]) for r in keep])
                out[(band, blk)] = (np.clip(p, 0.0, 1.0) - y) ** 2
        errs[name] = out
    cmp = compare(errs["plain"], errs["inter"])
    cmp.update({"fit_lives": int(len(d_fit["A"])), "eval_units": len(errs["plain"]),
                "majority_positive": bool(cmp["blocks_positive"] * 2 > cmp["blocks"])})
    return cmp


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    cfg = json.load(open(CFG, encoding="utf-8"))
    cands = cfg["candidates"]
    threshold = float(cfg["threshold"])
    n_bands = int(cfg["bands_per_window"])
    if smoke:
        BLOCKS = 2
        n_bands = 2
        cands = cands[:1]
        threshold = -1.0            # force a pick so the L24 path is exercised
        out_path = os.path.join(ROOT, "logs", "smoke_family_screen.json")
    else:
        out_path = OUT
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    screen, chosen = [], None
    for cand in cands:
        fit_bands = window(cand["fit_start"], n_bands)
        jobs = [(cand["family"], b, blk, s) for b in fit_bands
                for blk in range(BLOCKS) for s in range(SEEDS)]
        rows = run_jobs(jobs, workers)
        g = gap_of(rows, fit_bands)
        screen.append({"family": cand["family"], "fit_bands": fit_bands,
                       "gap_fit": round(g, 6), "passes": bool(abs(g) > threshold)})
        print("screen %-14s fit gap %+.6f -> %s"
              % (cand["family"], g, "PASS" if abs(g) > threshold else "skip"))
        if chosen is None and abs(g) > threshold:
            chosen = {"family": cand["family"], "fit_bands": fit_bands,
                      "test_bands": window(cand["test_start"], n_bands), "gap_fit": g}
            break

    res = {"registry": "docs/775", "candidates": cands, "threshold": threshold,
           "screen": screen, "chosen": bool(chosen), "device_blocks": BLOCKS,
           "seconds_screen": round(time.time() - t0, 1)}

    if chosen is None:
        res["verdict"] = {"word": "no_family_with_effect",
                          "predicted": "sparse_short6 passes the screen",
                          "prediction_holds": False}
        json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("verdict no_family_with_effect")
        print("json", out_path, "|", res["seconds_screen"], "s")
        return 0

    jobs = [(chosen["family"], b, blk, s)
            for b in chosen["fit_bands"] + chosen["test_bands"]
            for blk in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    cmp = eval_l24(rows, chosen["fit_bands"], chosen["test_bands"])
    gap_test = gap_of(rows, chosen["test_bands"])
    cmp["gap_test"] = round(gap_test, 6)
    res["chosen_family"] = chosen["family"]
    res["l24"] = cmp

    mde, mean, lo = cmp["mde"], cmp["mean"], cmp["ci95"][0]
    clean = bool(mean >= mde and lo is not None and lo > 0 and cmp["sign_p"] < 0.05
                 and cmp["majority_positive"])
    if abs(mean) < mde:
        word = "family_inside_gate"
    elif mean >= mde and lo is not None and lo > 0 and not clean:
        word = "family_mean_only"
    elif clean:
        word = "advantage_crosses_family"
    else:
        word = "family_undecidable"
    res["verdict"] = {"word": word, "delta": mean, "ci95": cmp["ci95"], "mde": mde,
                      "sign_p": cmp["sign_p"], "blocks_positive": cmp["blocks_positive"],
                      "blocks": cmp["blocks"], "eval_units": cmp["eval_units"],
                      "predicted": "advantage_crosses_family with delta in [0.002, 0.012]",
                      "prediction_holds": bool(word == "advantage_crosses_family"
                                               and 0.002 <= mean <= 0.012)}
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("chosen %s | fit gap %+.6f | test gap %+.6f"
          % (chosen["family"], chosen["gap_fit"], gap_test))
    print("L24 d %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d sign p %.4f | perm p %.3f"
          % (mean, cmp["ci95"][0], cmp["ci95"][1], mde, cmp["blocks_positive"],
             cmp["blocks"], cmp["sign_p"], cmp["perm_p"]))
    print("verdict", word, "| prediction_holds", res["verdict"]["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
