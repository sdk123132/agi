"""docs/759: does the interaction advantage survive when the model is given every block?

docs/752 gave the plain and interaction specifications twelve blocks to fit and found a Brier
advantage of 0.0023; docs/756 gave them eighteen and found 0.0011.  That ladder changed the
holdout as it grew, so it cannot be extended to twenty-four blocks.  This script builds a
self-contained one instead: the evaluation set is fixed (six held-out bands, all blocks), and
only the amount of fitting data grows, 12 -> 18 -> 24 blocks of the six fitting bands.

Criteria are written down in docs/759 before this ran: strictly decreasing, and the last rung
below its own MDE, means the advantage vanishes and the interaction line closes.

output: results/causal_scm_fitladder_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_fitladder_run.py [--smoke]
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS, SPECS, cell, fit_spec, stack  # noqa: E402
from scripts.causal_scm_brier_run import (BANDS, CODE, SRC, TGT, census, compare,  # noqa: E402
                                          design_arrays, run_jobs)
from scripts.causal_scm_v2_run import ANCHORS  # noqa: E402
from viability_agi.causal.gates import cluster_robust_mean  # noqa: E402

FIT, TEST = BANDS[:6], BANDS[6:]
RUNGS = (12, 18, 24)
GAP_FIT, GAP_TEST, ANCHORS_747 = 0.042535, 0.059028, {"5": 0, "10": 0, "20": 2304}


def index_rows(rows):
    idx = {}
    for r in rows:
        idx.setdefault((r["band"], r["block"]), []).append(r)
    return idx


def eval_errors(idx, scm):
    out = {}
    for band in TEST:
        for b in range(BLOCKS):
            keep = [r for r in idx.get((band, b), []) if r["arms"][SRC]["last"]]
            if not keep:
                continue
            p = scm.counterfactual(design_arrays(keep, SRC), CODE)["Y"]
            y = np.asarray([float(r["arms"][TGT]["alive"]) for r in keep])
            out[(band, b)] = (np.clip(p, 0.0, 1.0) - y) ** 2
    return out


def diff_test(db_a: dict, db_b: dict) -> dict:
    """Block-paired difference between two rungs' deltas, clustered on bands.

    docs/763: an ordering may only be claimed when the difference itself clears its own MDE.
    """
    clusters = {}
    for (band, b), va in db_a.items():
        if (band, b) not in db_b:
            continue
        clusters.setdefault(band, []).append(float(va - db_b[(band, b)]))
    cr = cluster_robust_mean(clusters)
    return {"mean": cr["mean"], "ci95": cr["ci95"], "mde": cr["mde"],
            "g": cr["g"], "n": cr["n"],
            "resolvable": bool(cr["mean"] is not None and cr["mde"] is not None
                               and abs(cr["mean"]) > cr["mde"])}


def main() -> int:
    smoke = "--smoke" in sys.argv
    only_last = "--only-last" in sys.argv
    global BLOCKS, FIT, TEST, BANDS
    offset = 0
    if "--offset" in sys.argv:
        offset = int(sys.argv[sys.argv.index("--offset") + 1])
        FIT = [b + offset for b in FIT]
        TEST = [b + offset for b in TEST]
        BANDS = FIT + TEST
    family = "sparse_8"
    if "--family" in sys.argv:
        family = sys.argv[sys.argv.index("--family") + 1]
    if smoke:
        BLOCKS = 6
        out_path = os.path.join(ROOT, "logs", "smoke_scm_fitladder.json")
        rungs = (3, 4, 6)
    else:
        out_path = (os.path.join(ROOT, "results", "causal_scm_ladder2_20261120.json")
                    if offset else
                    os.path.join(ROOT, "results", "causal_scm_fitladder_20261120.json"))
        rungs = RUNGS
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    if only_last:
        rungs = (rungs[-1],)
    if not smoke and os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    workers = int(os.environ.get("AXIS_WORKERS", "6"))

    jobs = [(family, band, b, s) for band in BANDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    idx = index_rows(rows)

    d_fit = stack([r for r in rows if r["band"] in FIT], None)
    gap_fit = float(d_fit["Y"][d_fit["A"] == 1].mean() - d_fit["Y"][d_fit["A"] == 0].mean())
    d_test = stack([r for r in rows if r["band"] in TEST], None)
    gap_test = float(d_test["Y"][d_test["A"] == 1].mean() - d_test["Y"][d_test["A"] == 0].mean())
    census_fit = census([r for r in rows if r["band"] in FIT])
    device = {"fit_gap": round(gap_fit, 6), "test_gap": round(gap_test, 6),
              "fit_gap_target": GAP_FIT if not offset else None,
              "test_gap_target": GAP_TEST if not offset else None,
              "anchor_census": census_fit, "anchors_target": ANCHORS_747,
              "degenerate": bool(abs(gap_fit) <= 0.02 or abs(gap_test) <= 0.02),
              "ok": bool(census_fit == ANCHORS_747 and not smoke and not (
                  abs(gap_fit) <= 0.02 or abs(gap_test) <= 0.02) and (offset != 0 or (
                      abs(gap_fit - GAP_FIT) <= 1e-6 and abs(gap_test - GAP_TEST) <= 1e-6)))}

    res = {"registry": "docs/759", "family": family, "fit_bands": FIT, "test_bands": TEST,
           "rungs": list(rungs), "blocks": BLOCKS, "seeds": SEEDS,
           "seed_rows": {"formula": "band + 100*block + seed", "bands": BANDS,
                         "blocks": BLOCKS, "seeds": SEEDS,
                         "sha256_16": hashlib.sha256(
                             ";".join("%d,%d,%d" % (bd, b, s) for bd in BANDS
                                      for b in range(BLOCKS) for s in range(SEEDS)
                                      ).encode()).hexdigest()[:16]},
           "device": device, "ladder": {}}

    block_deltas = {}
    for rung in rungs:
        fit_rows = [r for r in rows if r["band"] in FIT and r["block"] < rung]
        d_fit_r = stack(fit_rows, None)
        errs = {}
        for name in ("plain", "inter"):
            scm, _ = fit_spec(d_fit_r, SPECS[name])
            errs[name] = eval_errors(idx, scm)
        cmp = compare(errs["plain"], errs["inter"])
        cmp.update({"fit_lives": int(len(d_fit_r["A"])), "eval_units": len(errs["plain"]),
                    "fit_blocks": rung,
                    "clears_gate": bool(cmp["mde"] is not None
                                        and abs(cmp["mean"]) >= cmp["mde"])})
        block_deltas["L%d" % rung] = {
            k: float(errs["plain"][k].mean() - errs["inter"][k].mean())
            for k in errs["plain"]}
        res["ladder"]["L%d" % rung] = cmp

    means = [res["ladder"]["L%d" % r]["mean"] for r in rungs]
    first, last = res["ladder"]["L%d" % rungs[0]], res["ladder"]["L%d" % rungs[-1]]
    if only_last:
        # docs/767: one rung, judged on its own interval; no ladder claim is made.
        if device["degenerate"]:
            verdict = "ladder_degenerate"
        elif not device["ok"]:
            verdict = "ladder_device_broken"
        elif last["mean"] >= last["mde"] and last["ci95"][0] > 0:
            verdict = "third_pair_clears"
        elif abs(last["mean"]) < last["mde"]:
            verdict = "third_pair_inside_gate"
        elif last["mean"] <= -last["mde"] and last["ci95"][1] < 0:
            verdict = "third_pair_negative_clears"
        else:
            verdict = "third_pair_undecidable"
        res["verdict"] = {"word": verdict, "only_last": True,
                          "delta": last["mean"], "ci95": last["ci95"],
                          "mde": last["mde"],
                          "means": [round(m, 6) for m in means],
                          "predicted": "third_pair_clears with delta in [0.004, 0.020]",
                          "prediction_holds": bool(verdict == "third_pair_clears"
                                                   and 0.004 <= last["mean"] <= 0.020)}
    else:
        descending = all(means[i] > means[i + 1] for i in range(len(means) - 1))
        res["diff_first_last"] = diff_test(block_deltas["L%d" % rungs[0]],
                                          block_deltas["L%d" % rungs[-1]])
        c1 = bool(first["mean"] > 0 and first["mde"] is not None
                  and first["mean"] >= first["mde"]
                  and first["ci95"][0] is not None and first["ci95"][0] > 0)
        c2 = bool(last["mde"] is not None and abs(last["mean"]) < last["mde"])
        c3 = bool(res["diff_first_last"]["resolvable"])
        if device["degenerate"]:
            verdict = "ladder_degenerate"
        elif not device["ok"]:
            verdict = "ladder_device_broken"
        elif c1 and c2 and c3:
            verdict = "advantage_only_at_least_data"
        elif c1 and c2 and not c3:
            verdict = "advantage_not_resolvable_drop"
        elif (not c1) and c2:
            verdict = "advantage_absent"
        elif not c2:
            verdict = "advantage_persists"
        else:
            verdict = "advantage_not_resolvable_drop"
        res["verdict"] = {"word": verdict, "C1_first_clears": c1,
                          "C2_last_inside_gate": c2, "C3_drop_resolvable": c3,
                          "means": [round(m, 6) for m in means],
                          "descending_point_estimates": descending,
                          "predicted": "C1 and C2 and C3 -> advantage_only_at_least_data",
                          "prediction_holds": bool(
                              verdict == "advantage_only_at_least_data")}
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | fit gap %.6f (ok) | test gap %.6f | anchors %s"
          % (len(rows) * 2, gap_fit, gap_test, census_fit))
    for label, v in res["ladder"].items():
        print("%-4s fit %5d lives | d %+.6f [%+.6f,%+.6f] mde %.6f units %d %s"
              % (label, v["fit_lives"], v["mean"], v["ci95"][0], v["ci95"][1], v["mde"],
                 v["eval_units"], "GATE" if v["clears_gate"] else "below"))
    print("means", res["verdict"]["means"])
    if not only_last:
        print("diff L%d-L%d %+.6f mde_diff %.6f resolvable %s"
              % (rungs[0], rungs[-1], res["diff_first_last"]["mean"],
                 res["diff_first_last"]["mde"], res["diff_first_last"]["resolvable"]))
    print("verdict", verdict, "| prediction_holds", res["verdict"]["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
