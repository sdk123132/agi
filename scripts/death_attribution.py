"""docs/906: when a life dies with energy still on the table, why did it not eat it?

At the death step, find the nearest resource that still holds energy, record how far away it
is and whether it ever entered this life's field of view at any point.  Four exclusive classes,
decided in the order the pre-registration fixes:

  nothing_left       no resource with energy remained at all
  never_saw          the nearest remaining one was never visible in the whole life
  in_sight_at_death  it had been seen and it is within sensor radius at death
  saw_but_far        it had been seen but it is out of sight at death

output: results/death_attribution_20261112.json
usage : python scripts/death_attribution.py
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

BAND = int(os.environ.get("AXIS_BAND", "2178000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36
CLASSES = ("nothing_left", "never_saw", "in_sight_at_death", "saw_but_far")
WORD = {"never_saw": "perception_limited", "in_sight_at_death": "decision_limited",
        "saw_but_far": "navigation_limited", "nothing_left": "world_exhausted"}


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
    seen = set()
    visible_last50 = 0
    for step in range(TOTAL):
        if apply_decay and step > 0 and step % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        if obs.visible_resources:
            visible_last50 += 1
        for e in obs.visible_resources:
            seen.add(e.entity_id)
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)

    klass, d_end, nearest_id = None, None, None
    if not alive:
        live = [(rid, val) for rid, val in env._remaining.items() if val > 0]
        if not live:
            klass = "nothing_left"
        else:
            x, y = obs.position
            coords = {r.entity_id: (r.x, r.y) for r in cfg.resources}
            nearest_id, d_end = min(
                ((rid, math.hypot(coords[rid][0] - x, coords[rid][1] - y)) for rid, _ in live),
                key=lambda t: t[1])
            if nearest_id not in seen:
                klass = "never_saw"
            elif d_end <= cfg.sensor_radius:
                klass = "in_sight_at_death"
            else:
                klass = "saw_but_far"
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps), "klass": klass,
            "d_end": None if d_end is None else round(d_end, 3),
            "sensor_radius": cfg.sensor_radius,
            "nearest_ever_seen": None if nearest_id is None else bool(nearest_id in seen),
            "visible_steps_total": len(seen), "visible_last50": visible_last50}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "death_attribution_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
        counts = {c: sum(1 for r in dead if r["klass"] == c) for c in CLASSES}
        total = sum(counts.values())
        share = {c: round(counts[c] / total, 4) if total else 0.0 for c in CLASSES}
        top = max(share, key=share.get) if total else None
        word = WORD[top] if (top and share[top] >= 0.50) else "mixed_no_dominant"
        words.append(word)
        fams[fam] = {
            "lives": len(fr), "deaths": total,
            "survival": round(1 - total / len(fr), 4),
            "counts": counts, "share": share, "top": top, "word": word,
            "d_end_median": (round(float(statistics.median([r["d_end"] for r in dead
                                                            if r["d_end"] is not None])), 2)
                             if total else None),
            "seen_share": round(sum(1 for r in dead if r["nearest_ever_seen"]) / total, 4)
            if total else None,
        }

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(f["deaths"] for f in fams.values()) >= 40)
    covered = all(sum(f["counts"].values()) == f["deaths"] for f in fams.values())
    judged = [w for w in words if w]
    if len(set(judged)) == 1:
        overall = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged)))
    verdict = "device_invalid" if not g1 else ("classifier_broken" if not covered else overall)

    out = {"registry": "docs/906", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "classes": list(CLASSES),
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(f["deaths"] for f in fams.values()),
                      "G1_pass": g1, "G2_covered": covered},
           "families": fams, "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s deaths %3d | never_saw %5.1f%% | in_sight %5.1f%% | saw_far %5.1f%% | "
              "nothing_left %5.1f%% | d_end med %s | -> %s"
              % (fam, e["deaths"], 100 * e["share"]["never_saw"],
                 100 * e["share"]["in_sight_at_death"], 100 * e["share"]["saw_but_far"],
                 100 * e["share"]["nothing_left"], e["d_end_median"], e["word"]))
    print("anchor %d/%d | covered %s | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, covered, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
