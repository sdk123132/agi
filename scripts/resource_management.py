"""docs/918: did it eat its own neighbourhood empty and strand itself?

docs/917 closed the last-phase action line.  The remaining concrete suspicion is spatial: the
agent harvests what is near it early, then phase three begins with the nearest energy-bearing
resource already pushed out of walking range.  This records, at the start of each phase (after
the halving has been applied), the distance to the nearest resource that still holds energy,
how many such resources remain, and how much energy the world still holds.

Main quantity: dd = d3 - d1.  Five units is the pre-registered line: in a 20x20 world with
sensor radii of 2.5 to 6 and about ten walking steps per meal, five units turns a one-meal trip
into a two-meal trip.

output: results/resource_management_20261112.json
usage : python scripts/resource_management.py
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

BAND = int(os.environ.get("AXIS_BAND", "2184000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
STRAND, SAFE = 5.0, 2.0
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def snapshot(env, cfg, pos):
    live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
    if not live:
        return None, 0, 0.0
    d = min(math.hypot(r.x - pos[0], r.y - pos[1]) for r in live)
    return d, len(live), float(sum(env._remaining.values()))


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
    marks = {}
    phase_intake = [0.0] * PHASES
    phase_moves = [0] * PHASES
    while steps < TOTAL:
        if apply_decay and steps > 0 and steps % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if steps in (0, STEPS_PER_PHASE, 2 * STEPS_PER_PHASE):
            d, n, e = snapshot(env, cfg, obs.position)
            marks[steps] = {"d": None if d is None else round(d, 4), "n": n, "e": round(e, 4)}
        if not obs.alive:
            break
        ph = steps // STEPS_PER_PHASE
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        phase_intake[ph] += float(r.info.get("energy_gained", 0.0) or 0.0)
        if a.kind.value == "move":
            phase_moves[ph] += 1
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    m0, m1, m2 = marks.get(0, {}), marks.get(100, {}), marks.get(200, {})
    d1, d3 = m0.get("d"), m2.get("d")
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps),
            "d1": d1, "d2": m1.get("d"), "d3": d3,
            "dd": None if (d1 is None or d3 is None) else round(d3 - d1, 4),
            "n1": m0.get("n"), "n2": m1.get("n"), "n3": m2.get("n"),
            "e1": m0.get("e"), "e2": m1.get("e"), "e3": m2.get("e"),
            "intake_phases": [round(x, 3) for x in phase_intake],
            "moves_phases": phase_moves}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "resource_management_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
        dds = [r["dd"] for r in fr if r["dd"] is not None]
        med = float(statistics.median(dds)) if dds else None
        word = (None if med is None else
                "self_stranding" if med >= STRAND else
                "not_stranding" if med < SAFE else "partial_stranding")
        words.append(word)
        alive = [r for r in fr if r["alive"]]
        dead = [r for r in fr if not r["alive"]]
        total_intake = [sum(r["intake_phases"]) for r in fr]
        fams[fam] = {
            "lives": len(fr), "deaths": len(dead),
            "survival": round(len(alive) / len(fr), 4),
            "d1_median": round(float(statistics.median([r["d1"] for r in fr if r["d1"] is not None])), 3)
            if dds else None,
            "d3_median": round(float(statistics.median([r["d3"] for r in fr if r["d3"] is not None])), 3)
            if dds else None,
            "dd_median": med,
            "dd_p25_p75": ([float(np.percentile(dds, 25)), float(np.percentile(dds, 75))]
                           if dds else None),
            "dd_alive_median": (float(statistics.median([r["dd"] for r in alive if r["dd"] is not None]))
                                if alive else None),
            "dd_dead_median": (float(statistics.median([r["dd"] for r in dead if r["dd"] is not None]))
                               if dead else None),
            "n_medians": [float(np.median([r[f"n{i}"] for r in fr if r[f"n{i}"] is not None]))
                           if any(r[f"n{i}"] is not None for r in fr) else None
                           for i in (1, 2, 3)],
            "e_medians": [round(float(np.median([r[f"e{i}"] for r in fr if r[f"e{i}"] is not None])), 2)
                          if any(r[f"e{i}"] is not None for r in fr) else None
                          for i in (1, 2, 3)],
            "phase3_intake_share": round(float(np.median(
                [r["intake_phases"][2] / t if t > 0 else 0.0 for r, t in zip(fr, total_intake)])), 4),
            "moves_medians": [float(np.median([r["moves_phases"][p] for r in fr])) for p in range(PHASES)],
            "word": word}
    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(f["deaths"] for f in fams.values()) >= 40)
    n3_ok = all((fams[f]["n_medians"][2] or 0) > 0 for f in FAMILIES)
    judged = [w for w in words if w]
    if len(set(judged)) == 1:
        overall = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged)))
    verdict = ("device_invalid" if not g1 else
               "geometry_undefined" if not n3_ok else overall)

    out = {"registry": "docs/918", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "strand_threshold": STRAND, "safe_threshold": SAFE,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(f["deaths"] for f in fams.values()), "G1_pass": g1},
           "families": fams, "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv %.3f | d1 %s -> d3 %s | dd med %s %s | alive %s dead %s | n %s | e %s | 3rd intake %s | %s"
              % (fam, e["survival"], e["d1_median"], e["d3_median"], e["dd_median"],
                 e["dd_p25_p75"], e["dd_alive_median"], e["dd_dead_median"],
                 e["n_medians"], e["e_medians"], e["phase3_intake_share"], e["word"]))
    print("anchor %d/%d | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
