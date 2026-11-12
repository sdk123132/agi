"""docs/884: S4 replication round - same protocol, fresh bands.

Stage 1 (training band 2170000, seeds 0-99): nine configs (baseline + eight
single-knob candidates) x 100 seeds x 2 probe families; the winner per family is
the candidate with the highest mean survival minus baseline (tie -> list order).
Stage 2 (external band 2169000, seeds 0-149): winner vs baseline, paired, 150
seeds per arm - the only data that enters the verdict (docs/862 S4 wording,
n>=150 per docs/873).

delta definitions: stage 1 "candidate_minus_baseline_on_training",
stage 2 "candidate_minus_baseline_external".
output: results/s4_replication_20261112.json
usage : python scripts/s4_first_round.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import run_life_in  # noqa: E402
from scripts.l2real_neural_transfer import THETA  # noqa: E402

TRAIN_BAND = 2_171_000
EXT_BAND = 2_172_000
TRAIN_SEEDS = 100
EXT_SEEDS = 150
FAMILIES = ["sparse_short6", "sparse_8"]
BOOT = 10000
BLOCK = 8
MDE = 0.05

BASE_THETA = dict(THETA)


def kw_for(candidate: dict) -> dict:
    theta = dict(BASE_THETA)
    theta.update(candidate.get("theta", {}))
    kw = dict(theta=theta, sense_prior=candidate.get("sense_prior", 4.0),
              mark_mode="lo", plan=True, plan_min_lo=True, frontier_pick="cells")
    return kw


CANDIDATES = [
    {"id": "C1", "theta": {"sweep_cutoff": 0.85}},
    {"id": "C2", "theta": {"sweep_cutoff": 1.0}},
    {"id": "C3", "sense_prior": 3.0},
    {"id": "C4", "sense_prior": 5.0},
    {"id": "C5", "theta": {"top_k_frontier": 8}},
    {"id": "C6", "theta": {"top_k_frontier": 16}},
    {"id": "C7", "theta": {"field_ratio_cap": 3.0}},
    {"id": "C8", "theta": {"forage_est": 1.2}},
]
CONFIGS = [{"id": "baseline"}] + CANDIDATES


def boot(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    blocks = [round(float(diffs[i:i + BLOCK].mean()), 4) for i in range(0, n, BLOCK)]
    return {"mean": round(float(diffs.mean()), 4),
            "ci95": [round(float(np.percentile(m, 2.5)), 4),
                     round(float(np.percentile(m, 97.5)), 4)],
            "blocks": len(blocks), "block_values": blocks}


def run_one(job) -> dict:
    family, seed, cid = job
    cand = next(c for c in CONFIGS if c["id"] == cid)
    r = run_life_in(family, seed, kw_for(cand))
    return {"family": family, "seed": seed, "config": cid,
            "alive": int(r["alive"]), "steps": r["steps"],
            "death_step": r["death_step"], "spawn": round(r["spawn"], 9)}


def main() -> int:
    t0 = time.time()
    out_path = os.path.join(ROOT, "results", "s4_replication_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    # ---- stage 1: training band, all configs
    jobs1 = [(f, TRAIN_BAND + s, c["id"]) for f in FAMILIES
             for s in range(TRAIN_SEEDS) for c in CONFIGS]
    with Pool(6) as pool:
        rows1 = pool.map(run_one, jobs1, chunksize=4)

    rng = np.random.default_rng(20261112)
    stage1 = {}
    winners = {}
    for fi, fam in enumerate(FAMILIES):
        base = {s: r for r in rows1 if r["family"] == fam
                and r["config"] == "baseline" for s in [r["seed"]]}
        base = {r["seed"]: r for r in rows1
                if r["family"] == fam and r["config"] == "baseline"}
        base_vec = np.array([int(base[TRAIN_BAND + s]["alive"]) for s in range(TRAIN_SEEDS)])
        cands = {}
        for c in CANDIDATES:
            cmap = {r["seed"]: r for r in rows1
                    if r["family"] == fam and r["config"] == c["id"]}
            cvec = np.array([int(cmap[TRAIN_BAND + s]["alive"]) for s in range(TRAIN_SEEDS)])
            d = boot(cvec - base_vec, np.random.default_rng([20261112, 1, fi, len(cands)]))
            d["mean_survival"] = round(float(cvec.mean()), 4)
            cands[c["id"]] = d
        best = max(cands.items(), key=lambda kv: (kv[1]["mean"], -int(kv[0][1:])))
        winners[fam] = {"candidate": best[0], "training_delta": best[1]}
        stage1[fam] = {"baseline_survival": round(float(base_vec.mean()), 4),
                       "candidates": cands, "winner": best[0],
                       "winner_training_delta": best[1]}

    # ---- stage 2: external band, winner vs baseline (paired)
    jobs2 = []
    for fam in FAMILIES:
        jobs2 += [(fam, EXT_BAND + s, "baseline") for s in range(EXT_SEEDS)]
        jobs2 += [(fam, EXT_BAND + s, winners[fam]["candidate"]) for s in range(EXT_SEEDS)]
    with Pool(6) as pool:
        rows2 = pool.map(run_one, jobs2, chunksize=4)

    stage2 = {}
    ext = {}
    for fi, fam in enumerate(FAMILIES):
        bmap = {r["seed"]: r for r in rows2 if r["family"] == fam and r["config"] == "baseline"}
        wmap = {r["seed"]: r for r in rows2
                if r["family"] == fam and r["config"] == winners[fam]["candidate"]}
        bvec = np.array([int(bmap[EXT_BAND + s]["alive"]) for s in range(EXT_SEEDS)])
        wvec = np.array([int(wmap[EXT_BAND + s]["alive"]) for s in range(EXT_SEEDS)])
        d = boot(wvec - bvec, np.random.default_rng([20261112, 2, fi]))
        ext[fam] = d
        stage2[fam] = {
            "winner": winners[fam]["candidate"],
            "survival": {"baseline": round(float(bvec.mean()), 4),
                         "candidate": round(float(wvec.mean()), 4)},
            "delta": d,
        }
        lo, hi = d["ci95"]
        if lo > 0 and d["mean"] >= MDE:
            stage2[fam]["verdict"] = "external_gain"
        elif hi < 0:
            stage2[fam]["verdict"] = "external_harm"
        else:
            stage2[fam]["verdict"] = "self_gain_not_external"

    if not all(np.isfinite([e["mean"] for e in ext.values()])):
        verdict = "device_invalid"
    else:
        gains = [f for f in FAMILIES if stage2[f]["verdict"] == "external_gain"]
        harms = [f for f in FAMILIES if stage2[f]["verdict"] == "external_harm"]
        nogain = [f for f in FAMILIES if stage2[f]["verdict"] == "self_gain_not_external"]
        if all(stage1[f]["winner_training_delta"]["mean"] <= 0 for f in FAMILIES):
            verdict = "no_self_gain"
        elif len(gains) == 2:
            verdict = "self_improves_externally"
        elif len(gains) == 1:
            verdict = "partial_single_family"
        elif len(nogain) >= 1:
            verdict = "self_gain_not_external"
        elif len(harms) >= 1:
            verdict = "external_harm"
        else:
            verdict = "indeterminate"

    out = {"registry": "docs/884", "train_band": TRAIN_BAND, "ext_band": EXT_BAND,
           "families": FAMILIES, "candidates": [c["id"] for c in CANDIDATES],
           "delta_definitions": {"stage1": "candidate_minus_baseline_on_training",
                                 "stage2": "candidate_minus_baseline_external"},
           "mde": MDE, "rng_bootstrap": "default_rng([20261112, stage, fam_idx])",
           "stage1": stage1, "stage2": stage2, "verdict": verdict,
           "expected_verdict": "self_gain_not_external_replicated",
           "seconds": round(time.time() - t0, 1),
           "seed_rows_stage1": rows1, "seed_rows_stage2": rows2,
           "comparison": {"arm": winners[FAMILIES[0]]["candidate"],
                          "control": "baseline", "anchor": 300,
                          "question_id": "S4_first_round_external"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        s1, s2 = stage1[fam], stage2[fam]
        print("%-14s winner %s train %+0.4f | ext base %.3f cand %.3f d %+0.4f %s -> %s"
              % (fam, s1["winner"], s1["winner_training_delta"]["mean"],
                 s2["survival"]["baseline"], s2["survival"]["candidate"],
                 s2["delta"]["mean"], s2["delta"]["ci95"], s2["verdict"]))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
