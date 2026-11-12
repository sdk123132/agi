"""docs/890: C1 replication - the sweep-cutoff candidate versus baseline inside the pure-decay
gradient (docs/880-881 device: fixed boundaries 100/200, gamma 0.5, in-place halving).

delta_definition = "candidate_minus_baseline_on_decay".
output: results/s2_c1_replication_20261112.json
usage : python scripts/s2_s4_crossover.py
"""
from __future__ import annotations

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

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = 2_175_000
SEEDS = 200
FAMILIES = ["sparse_short6", "sparse_8"]
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
BOOT = 10000
BLOCK = 8
MDE = 0.05

BASE_THETA = dict(THETA)


def kw_for(candidate: dict) -> dict:
    theta = dict(BASE_THETA)
    theta.update(candidate.get("theta", {}))
    return dict(theta=theta, sense_prior=candidate.get("sense_prior", 4.0),
                mark_mode="lo", plan=True, plan_min_lo=True, frontier_pick="cells")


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
CONFIGS = [{"id": "baseline"}, CANDIDATES[0]]


def run_one(job) -> dict:
    family, seed, cid = job
    cand = next(c for c in CONFIGS if c["id"] == cid)
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, **kw_for(cand))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = meals = 0
    meals_seg = [0] * PHASES
    switches = []
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                for r in cfg.resources)
    for step in range(TOTAL):
        phase = step // STEPS_PER_PHASE
        if step > 0 and step % STEPS_PER_PHASE == 0:
            before = dict(env._remaining)
            for k in env._remaining:
                env._remaining[k] *= GAMMA
            assert all(abs(env._remaining[k] - before[k] * GAMMA) < 1e-9
                       for k in before), "decay assertion failed"
            switches.append({"phase": phase,
                             "total": round(sum(env._remaining.values()), 4)})
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            meals_seg[phase] += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "config": cid, "alive": alive,
            "steps": steps, "death_step": None if alive else steps,
            "spawn": round(spawn, 9), "meals_total": meals,
            "meals_per_segment": meals_seg, "switches": switches,
            "energy_end": round(obs.energy, 4), "integrity_end": round(obs.integrity, 4)}


def boot(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    blocks = [round(float(diffs[i:i + BLOCK].mean()), 4) for i in range(0, n, BLOCK)]
    return {"mean": round(float(diffs.mean()), 4),
            "ci95": [round(float(np.percentile(m, 2.5)), 4),
                     round(float(np.percentile(m, 97.5)), 4)],
            "blocks": len(blocks), "block_values": blocks}


def main() -> int:
    t0 = time.time()
    out_path = os.path.join(ROOT, "results", "s2_c1_replication_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    jobs = [(f, BAND + s, c["id"]) for f in FAMILIES for s in range(SEEDS)
            for c in CONFIGS]
    with Pool(6) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)

    rng = np.random.default_rng(20261112)
    fams = {}
    best = {}
    for fi, fam in enumerate(FAMILIES):
        bmap = {r["seed"]: r for r in rows
                if r["family"] == fam and r["config"] == "baseline"}
        bvec = np.array([int(bmap[BAND + s]["alive"]) for s in range(SEEDS)])
        cands = {}
        for ci, c in enumerate(CONFIGS[1:]):
            cmap = {r["seed"]: r for r in rows
                    if r["family"] == fam and r["config"] == c["id"]}
            cvec = np.array([int(cmap[BAND + s]["alive"]) for s in range(SEEDS)])
            d = boot(cvec - bvec, np.random.default_rng([20261112, fi, ci]))
            d["mean_survival"] = round(float(cvec.mean()), 4)
            lo, hi = d["ci95"]
            d["ci_clears"] = bool(lo > 0 and d["mean"] >= MDE)
            cands[c["id"]] = d
        # P1 primary: best by decay delta, tie -> list order
        bid = max(cands.items(), key=lambda kv: (kv[1]["mean"], -int(kv[0][1:])))[0]
        best[fam] = {"candidate": bid, "delta": cands[bid],
                     "reveals": bool(cands[bid]["ci_clears"])}
        fams[fam] = {"baseline_survival": round(float(bvec.mean()), 4),
                     "candidates": cands, "best": bid,
                     "best_delta": cands[bid]}

    reveals = [f for f in FAMILIES if best[f]["reveals"]]
    same = (len(reveals) == 2
            and best[FAMILIES[0]]["candidate"] == best[FAMILIES[1]]["candidate"])
    if not reveals:
        verdict = "no_decay_differentiation"
    elif same:
        verdict = "decay_reveals_candidates"
    elif len(reveals) == 2:
        verdict = "decay_reveals_candidates_family_specific"
    else:
        verdict = "partial_single_family"

    out = {"registry": "docs/890", "band": BAND, "gamma": GAMMA,
           "families": FAMILIES, "candidates": [c["id"] for c in CANDIDATES],
           "delta_definition": "C1_minus_baseline_on_decay",
           "mde": MDE, "rng_bootstrap": "default_rng([20261112, fam_idx, cand_idx])",
           "families": fams, "verdict": verdict,
           "expected_verdict": "partial_single_family",
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "C1_sweep085", "control": "baseline",
                          "anchor": 300, "question_id": "S2_decay_crossover"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = fams[fam]
        top = sorted(e["candidates"].items(), key=lambda kv: -kv[1]["mean"])[:3]
        print("%-14s baseline %.3f | best %s %+0.4f %s | top3: %s"
              % (fam, e["baseline_survival"], e["best"],
                 e["best_delta"]["mean"], e["best_delta"]["ci95"],
                 " ".join("%s %+0.3f" % (k, v["mean"]) for k, v in top)))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
