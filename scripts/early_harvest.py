"""docs/920: does eating more before the first halving actually predict surviving?

docs/919 showed the third phase holds six to eight percent of the world's energy, so the
question moves to the first hundred steps.  For every life that reached step one hundred, this
records how much it ate before the first halving and whether it reached step three hundred,
then compares survival between the top and bottom terciles of early intake.

This is an association, not a cause: lives that eat a lot early may simply have been luckier in
where they spawned.  The pre-registration forbids reading it as "early harvest causes survival"
and only allows it to nominate an intervention for a later round.

output: results/early_harvest_20261112.json
usage : python scripts/early_harvest.py
"""
from __future__ import annotations

import json
import os
import statistics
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

BAND = int(os.environ.get("AXIS_BAND", "2186000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
MIN_GROUP = 60
BOOT, MDE = 10000, 0.05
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
        gain = float(r.info.get("energy_gained", 0.0) or 0.0)
        total += gain
        if steps < STEPS_PER_PHASE:
            i1 += gain
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps),
            "i1": round(i1, 3), "intake_total": round(total, 3),
            "passed_100": bool(steps > STEPS_PER_PHASE)}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "early_harvest_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
        excluded = len(fr) - len(pop)
        i1 = np.array([r["i1"] for r in pop], float)
        alive = np.array([r["alive"] for r in pop], float)
        cut_lo, cut_hi = np.percentile(i1, [100 / 3, 200 / 3])
        lo_mask, hi_mask = i1 <= cut_lo, i1 >= cut_hi
        n_lo, n_hi = int(lo_mask.sum()), int(hi_mask.sum())
        if n_lo < MIN_GROUP or n_hi < MIN_GROUP:
            word = "too_few"
            d = {"mean": None, "ci95": [None, None]}
        else:
            a_hi, a_lo = alive[hi_mask], alive[lo_mask]
            diff = float(a_hi.mean() - a_lo.mean())
            idx_hi = rng.integers(0, len(a_hi), size=(BOOT, len(a_hi)))
            idx_lo = rng.integers(0, len(a_lo), size=(BOOT, len(a_lo)))
            boots = a_hi[idx_hi].mean(axis=1) - a_lo[idx_lo].mean(axis=1)
            ci = [round(float(np.percentile(boots, 2.5)), 4),
                  round(float(np.percentile(boots, 97.5)), 4)]
            d = {"mean": round(diff, 4), "ci95": ci}
            if ci[0] > 0 and diff >= MDE:
                word = "early_harvest_association"
            elif ci[1] < 0 and diff <= -MDE:
                word = "early_harvest_reversed"
            else:
                word = "no_early_harvest_edge"
        words.append(word)
        fams[fam] = {"lives": len(fr), "population": len(pop), "excluded_died_by_100": excluded,
                     "cut_lo": round(float(cut_lo), 3), "cut_hi": round(float(cut_hi), 3),
                     "n_low": n_lo, "n_high": n_hi,
                     "i1_median_low": round(float(np.median(i1[lo_mask])), 2) if n_lo else None,
                     "i1_median_high": round(float(np.median(i1[hi_mask])), 2) if n_hi else None,
                     "survival_low": round(float(alive[lo_mask].mean()), 4) if n_lo else None,
                     "survival_high": round(float(alive[hi_mask].mean()), 4) if n_hi else None,
                     "diff_high_minus_low": d, "word": word,
                     "corr_i1_total": round(float(np.corrcoef(i1, [r["intake_total"] for r in pop])[0, 1]), 4)}
    g1 = bool(anchor_deaths == ANCHOR_EXPECT
              and sum(1 for r in rows if not r["alive"]) >= 40)
    judged = [w for w in words if w]
    if len(set(judged)) == 1:
        overall = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged)))
    verdict = "device_invalid" if not g1 else overall

    out = {"registry": "docs/920", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "mde": MDE, "min_group": MIN_GROUP,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(1 for r in rows if not r["alive"]), "G1_pass": g1},
           "families": fams, "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s pop %3d (excl %d) | I1 low %s high %s | surv low %.3f high %.3f | diff %s %s | %s"
              % (fam, e["population"], e["excluded_died_by_100"], e["i1_median_low"],
                 e["i1_median_high"], e["survival_low"] or 0, e["survival_high"] or 0,
                 e["diff_high_minus_low"]["mean"], e["diff_high_minus_low"]["ci95"], e["word"]))
    print("anchor %d/%d | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
