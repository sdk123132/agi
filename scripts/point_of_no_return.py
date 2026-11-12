"""docs/914: when did the door actually close?

docs/911 and docs/913 both acted in the last few steps of a life and both failed.  Either the
door was already shut long before and those rounds were treating a symptom, or it was still
open and the action was simply wrong.  This walks each dead life backwards and finds the last
step at which, with the energy it actually held, it could still have reached the nearest
resource that still had energy and taken one bite:

    moves = ceil(max(0, d - interaction) / stride)
    cost  = 2.5 * moves + 1.0        (a moving step costs 2.5, the final forage costs 1.0)
    open  = energy > cost

The distance uses TRUE resource coordinates, so this is an upper bound on the window any
policy had; it is not a claim about what a learnable policy can reach.

output: results/point_of_no_return_20261112.json
usage : python scripts/point_of_no_return.py
"""
from __future__ import annotations

import json
import math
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

BAND = int(os.environ.get("AXIS_BAND", "2182000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
NARROW, WIDE = 10, 30
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def nearest_true(env, cfg, pos):
    live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
    if not live:
        return None, None
    r = min(live, key=lambda r: math.hypot(r.x - pos[0], r.y - pos[1]))
    return r.entity_id, math.hypot(r.x - pos[0], r.y - pos[1])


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
    last_open = None
    open_steps = 0
    last_open_energy = None
    last_open_d = None
    while steps < TOTAL:
        if apply_decay and steps > 0 and steps % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        _, d = nearest_true(env, cfg, obs.position)
        if d is not None:
            moves = math.ceil(max(0.0, d - cfg.interaction_radius) / max(1e-9, cfg.max_move_distance))
            cost = (cfg.passive_energy_cost + cfg.move_energy_cost) * moves + cfg.passive_energy_cost
            if obs.energy > cost:
                last_open = steps
                open_steps += 1
                last_open_energy = obs.energy
                last_open_d = d
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps),
            "last_open": last_open, "open_steps": open_steps,
            "gap": None if (alive or last_open is None) else int(steps - last_open),
            "last_open_energy": None if last_open_energy is None else round(last_open_energy, 3),
            "last_open_d": None if last_open_d is None else round(last_open_d, 3)}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "point_of_no_return_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
    fams, words = {}, []
    for fam in FAMILIES:
        fr = [r for r in rows if r["family"] == fam]
        dead = [r for r in fr if not r["alive"]]
        gaps = [r["gap"] for r in dead if r["gap"] is not None]
        never = sum(1 for r in dead if r["last_open"] is None)
        never_share = never / len(dead) if dead else None
        med = float(statistics.median(gaps)) if gaps else None
        if never_share is not None and never_share > 0.5:
            word = "never_dominant"
        elif med is None:
            word = "too_few"
        elif med <= NARROW:
            word = "window_narrow"
        elif med >= WIDE:
            word = "window_wide"
        else:
            word = "window_medium"
        words.append(word)
        fams[fam] = {"lives": len(fr), "deaths": len(dead), "never": never,
                     "never_share": None if never_share is None else round(never_share, 4),
                     "gap_median": med,
                     "gap_p25_p75": ([float(np.percentile(gaps, 25)), float(np.percentile(gaps, 75))]
                                     if gaps else None),
                     "share_gap_le5": round(sum(1 for g in gaps if g <= 5) / len(gaps), 4)
                     if gaps else None,
                     "share_gap_ge30": round(sum(1 for g in gaps if g >= 30) / len(gaps), 4)
                     if gaps else None,
                     "open_steps_median": float(statistics.median([r["open_steps"] for r in dead]))
                     if dead else None,
                     "word": word}

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(f["deaths"] for f in fams.values()) >= 40)
    judged = [w for w in words if w]
    if len(set(judged)) == 1:
        overall = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged)))
    verdict = "device_invalid" if not g1 else overall

    out = {"registry": "docs/914", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "narrow": NARROW, "wide": WIDE,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(f["deaths"] for f in fams.values()), "G1_pass": g1},
           "families": fams, "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s deaths %3d | never %5.1f%% | gap med %s %s | <=5 %s | >=30 %s | open steps med %s | %s"
              % (fam, e["deaths"], 100 * (e["never_share"] or 0), e["gap_median"],
                 e["gap_p25_p75"], e["share_gap_le5"], e["share_gap_ge30"],
                 e["open_steps_median"], e["word"]))
    print("anchor %d/%d | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
