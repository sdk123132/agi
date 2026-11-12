"""docs/892: the stack search - do the remaining knobs stack on top of C1?

All five configs run inside the pure-decay gradient (docs/880-881 device: fixed
boundaries 100/200, gamma 0.5, in-place halving).  B' = C1 (sweep_cutoff 0.85);
stacks add one knob each.  delta_definition = "stack_minus_C1_on_decay".
output: results/s2_stack_search_20261112.json
usage : python scripts/s2_stack_search.py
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

BAND = 2_176_000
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


STACKS = [
    {"id": "S1_sp3", "theta": {"sweep_cutoff": 0.85}, "sense_prior": 3.0},
    {"id": "S2_tk8", "theta": {"sweep_cutoff": 0.85, "top_k_frontier": 8}},
    {"id": "S3_frc3", "theta": {"sweep_cutoff": 0.85, "field_ratio_cap": 3.0}},
    {"id": "S4_fe12", "theta": {"sweep_cutoff": 0.85, "forage_est": 1.2}},
]
CONFIGS = [{"id": "C1_base", "theta": {"sweep_cutoff": 0.85}}] + STACKS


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
    out_path = os.path.join(ROOT, "results", "s2_stack_search_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    jobs = [(f, BAND + s, c["id"]) for f in FAMILIES for s in range(SEEDS)
            for c in CONFIGS]
    with Pool(6) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)

    fams = {}
    clears = {}
    for fi, fam in enumerate(FAMILIES):
        bmap = {r["seed"]: r for r in rows
                if r["family"] == fam and r["config"] == "C1_base"}
        bvec = np.array([int(bmap[BAND + s]["alive"]) for s in range(SEEDS)])
        cands = {}
        for si, st in enumerate(STACKS):
            smap = {r["seed"]: r for r in rows
                    if r["family"] == fam and r["config"] == st["id"]}
            svec = np.array([int(smap[BAND + s]["alive"]) for s in range(SEEDS)])
            d = boot(svec - bvec, np.random.default_rng([20261112, fi, si]))
            lo, hi = d["ci95"]
            d["verdict"] = "stacks" if (lo > 0 and d["mean"] >= MDE) else \
                           "stack_harmful" if hi < 0 else "no_stack"
            # phase-wise adaptation readout: stack-minus-C1 meals per segment
            seg = [round(float(np.mean([smap[BAND + s]["meals_per_segment"][p]
                                        - bmap[BAND + s]["meals_per_segment"][p]
                                        for s in range(SEEDS)])), 4) for p in range(PHASES)]
            d["meals_seg_delta"] = seg
            cands[st["id"]] = d
        fams[fam] = {"C1_base_survival": round(float(bvec.mean()), 4),
                     "stacks": cands}
        clears[fam] = [k for k, v in cands.items() if v["verdict"] == "stacks"]

    cross = set(clears[FAMILIES[0]]) & set(clears[FAMILIES[1]])
    harmful = [k for f in FAMILIES for k, v in fams[f]["stacks"].items()
               if v["verdict"] == "stack_harmful"]
    if not all(np.isfinite([1.0])):
        verdict = "device_invalid"
    elif cross:
        verdict = "stacks_cross_family"
    elif clears[FAMILIES[0]] or clears[FAMILIES[1]]:
        verdict = "partial_single_family"
    else:
        verdict = "saturates_at_C1"
    if harmful:
        verdict += "+stack_harmful_" + "_".join(sorted(set(harmful)))

    out = {"registry": "docs/892", "band": BAND, "gamma": GAMMA,
           "families": FAMILIES, "stacks": [s["id"] for s in STACKS],
           "delta_definition": "stack_minus_C1_on_decay",
           "mde": MDE, "rng_bootstrap": "default_rng([20261112, fam_idx, stack_idx])",
           "families": fams, "verdict": verdict,
           "expected_verdict": "saturates_at_C1",
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "stack_search_on_decay", "control": "C1_base",
                          "anchor": 300, "question_id": "S2_stack_search"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s C1_base %.3f | %s" % (fam, e["C1_base_survival"],
              " ".join("%s %+0.4f %s" % (k, v["mean"], v["verdict"])
                       for k, v in e["stacks"].items())))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
