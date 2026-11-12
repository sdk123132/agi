"""docs/922: does the early-harvest association survive holding spawn distance fixed?

docs/921 found short five's survival rising 24 points from the bottom to the top tercile of
intake before the first halving, with a caveat written into the pre-registration: lives that
spawn near food eat early and also live longer.  This re-runs with spawn distance recorded,
splits each family into near / middle / far spawn terciles, and inside each stratum compares
lives above and below the median early intake.

If the association persists inside strata it is not purely spawn luck; if it vanishes there,
the twenty four points were a spawn effect and the lever is the world rather than the policy.

output: results/harvest_stratified_20261112.json
usage : python scripts/harvest_stratified.py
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
from scripts.l2real_neural_transfer import THETA  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "2187000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "600"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
MIN_CELL, BOOT, MDE = 40, 10000, 0.05
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_one(job) -> dict:
    family, seed, apply_decay = job
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawnd = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg.resources)
    steps = 0
    i1 = 0.0
    total = 0.0
    while steps < TOTAL:
        if apply_decay and steps > 0 and steps % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        total += g
        if steps < STEPS_PER_PHASE:
            i1 += g
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps), "spawnd": round(spawnd, 4),
            "i1": round(i1, 3), "intake_total": round(total, 3),
            "passed_100": bool(steps > STEPS_PER_PHASE)}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "harvest_stratified_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, BAND + s, True) for f in FAMILIES for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)
        anchor = [p.get() for p in
                  [pool.apply_async(run_one, (("sparse_short5", ANCHOR_BAND + s, False),))
                   for s in range(200)]]

    anchor_deaths = sum(1 for r in anchor if not r["alive"])
    rng = np.random.default_rng(20261121)
    fams, words = {}, []
    for fam in FAMILIES:
        fr = [r for r in rows if r["family"] == fam]
        pop = [r for r in fr if r["passed_100"]]
        sp = np.array([r["spawnd"] for r in pop], float)
        i1 = np.array([r["i1"] for r in pop], float)
        al = np.array([r["alive"] for r in pop], float)
        corr = float(np.corrcoef(sp, i1)[0, 1]) if len(pop) > 2 else None
        edges = np.percentile(sp, [100 / 3, 200 / 3]) if len(pop) > 5 else None
        strata = {}
        for idx, name in enumerate(("near", "middle", "far")):
            if edges is None:
                strata[name] = {"n": 0, "word": "too_few"}
                continue
            lo = -np.inf if idx == 0 else edges[0] if idx == 1 else edges[1]
            hi = edges[0] if idx == 0 else edges[1] if idx == 1 else np.inf
            mask = (sp > lo) & (sp <= hi)
            n = int(mask.sum())
            if n < MIN_CELL * 2:
                strata[name] = {"n": n, "word": "too_few"}
                continue
            cut = np.median(i1[mask])
            hi_m = mask & (i1 > cut)
            lo_m = mask & (i1 <= cut)
            if hi_m.sum() < MIN_CELL or lo_m.sum() < MIN_CELL:
                strata[name] = {"n": n, "word": "too_few"}
                continue
            a_hi, a_lo = al[hi_m], al[lo_m]
            diff = float(a_hi.mean() - a_lo.mean())
            ih = rng.integers(0, len(a_hi), size=(BOOT, len(a_hi)))
            il = rng.integers(0, len(a_lo), size=(BOOT, len(a_lo)))
            b = a_hi[ih].mean(1) - a_lo[il].mean(1)
            ci = [round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4)]
            passes = bool(ci[0] > 0 and diff >= MDE)
            strata[name] = {"n": n, "n_high": int(hi_m.sum()), "n_low": int(lo_m.sum()),
                            "spawnd_median": round(float(np.median(sp[mask])), 3),
                            "i1_cut": round(float(cut), 2),
                            "survival_high": round(float(a_hi.mean()), 4),
                            "survival_low": round(float(a_lo.mean()), 4),
                            "diff": round(diff, 4), "ci95": ci, "passes": passes,
                            "word": "within_stratum_effect" if passes else "no_within_effect"}
        judged = [s for s in strata.values() if s.get("word") not in ("too_few",)]
        passing = [s for s in judged if s.get("passes")]
        if len(judged) < 2:
            word = "too_few_strata"
        elif len(passing) >= 2:
            word = "association_survives_stratification"
        elif len(passing) == 0:
            word = "association_explained_by_spawn"
        else:
            word = "partial_within_strata"
        words.append(word)
        fams[fam] = {"lives": len(fr), "population": len(pop),
                     "excluded_died_by_100": len(fr) - len(pop),
                     "corr_spawnd_i1": None if corr is None else round(corr, 4),
                     "strata": strata, "judged_strata": len(judged),
                     "passing_strata": len(passing), "word": word}

    g1 = bool(anchor_deaths == ANCHOR_EXPECT
              and sum(1 for r in rows if not r["alive"]) >= 40)
    judged_all = [w for w in words if w]
    if len(set(judged_all)) == 1:
        overall = judged_all[0] if len(judged_all) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged_all)))
    verdict = "device_invalid" if not g1 else overall

    out = {"registry": "docs/922", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "mde": MDE, "min_cell": MIN_CELL,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(1 for r in rows if not r["alive"]), "G1_pass": g1},
           "families": fams, "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s pop %3d | corr(spawnd,I1) %s | " % (fam, e["population"], e["corr_spawnd_i1"])
              + " | ".join("%s n=%s d=%s %s" % (k, v.get("n"), v.get("diff"), v.get("word"))
                           for k, v in e["strata"].items())
              + " -> %s" % e["word"])
    print("anchor %d/%d | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
