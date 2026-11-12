"""docs/908: the last mile - for lives that die with food still in sight, how far short were they?

docs/907 found that 26.6 and 37.9 percent of deaths in the two short families happen while the
nearest energy-bearing resource is inside the sensor radius, with energy certainly at zero.
This splits that cell by what the body could still afford on its last living step:

  could_have_reached  shortfall <= 0      enough energy was left to walk into range
  one_step_short      1 <= shortfall <= 2 missing one or two moving steps
  far_short           shortfall >= 3      badly further than it could walk

shortfall = ceil(max(0, d - interaction) / stride) - floor(energy / (passive + move))

output: results/last_mile_20261112.json
usage : python scripts/last_mile.py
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

BAND = int(os.environ.get("AXIS_BAND", "2179000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36
CLASSES = ("could_have_reached", "one_step_short", "far_short")
WORD = {"could_have_reached": "reached_but_did_not_go", "one_step_short": "one_step_short",
        "far_short": "far_short"}


def nearest_remaining(env, cfg, pos):
    live = [(rid, val) for rid, val in env._remaining.items() if val > 0]
    if not live:
        return None, None
    coords = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    rid, d = min(((rid, math.hypot(coords[rid][0] - pos[0], coords[rid][1] - pos[1]))
                  for rid, _ in live), key=lambda t: t[1])
    return rid, d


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
    prev = None
    for step in range(TOTAL):
        if apply_decay and step > 0 and step % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        for e in obs.visible_resources:
            seen.add(e.entity_id)
        _, d_now = nearest_remaining(env, cfg, obs.position)
        prev = {"energy": obs.energy, "d": d_now, "pos": obs.position}
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)

    out = {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
           "death_step": None if alive else int(steps), "klass": None, "shortfall": None,
           "steps_needed": None, "steps_affordable": None}
    if not alive:
        rid, d_end = nearest_remaining(env, cfg, obs.position)
        if rid is None:
            out["klass"] = "nothing_left"
        elif rid not in seen:
            out["klass"] = "never_saw"
        elif d_end <= cfg.sensor_radius:
            out["klass"] = "in_sight_at_death"
            if prev is not None and prev["d"] is not None:
                need = math.ceil(max(0.0, prev["d"] - cfg.interaction_radius)
                                 / max(1e-9, cfg.max_move_distance))
                afford = math.floor(prev["energy"] / (cfg.passive_energy_cost
                                                      + cfg.move_energy_cost))
                out["steps_needed"] = int(need)
                out["steps_affordable"] = int(afford)
                out["shortfall"] = int(need - afford)
                sf = out["shortfall"]
                out["klass"] = ("could_have_reached" if sf <= 0 else
                                "one_step_short" if sf <= 2 else "far_short")
        else:
            out["klass"] = "saw_but_far"
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "last_mile_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
        sub = [r for r in dead if r["klass"] in CLASSES]
        counts = {c: sum(1 for r in sub if r["klass"] == c) for c in CLASSES}
        total = len(sub)
        share = {c: round(counts[c] / total, 4) if total else 0.0 for c in CLASSES}
        top = max(share, key=share.get) if total else None
        if total < 30:
            word = "too_few"
        elif top and share[top] >= 0.50:
            word = WORD[top]
        else:
            word = "mixed_no_dominant"
        words.append(word)
        fams[fam] = {"lives": len(fr), "deaths": len(dead), "in_sight": total,
                     "in_sight_share_of_deaths": round(total / len(dead), 4) if dead else None,
                     "counts": counts, "share": share, "top": top, "word": word,
                     "shortfall_median": (float(statistics.median([r["shortfall"] for r in sub]))
                                          if sub else None),
                     "shortfall_p25_p75": ([float(np.percentile([r["shortfall"] for r in sub], 25)),
                                            float(np.percentile([r["shortfall"] for r in sub], 75))]
                                           if sub else None)}

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(f["deaths"] for f in fams.values()) >= 40)
    covered = all(sum(f["counts"].values()) == f["in_sight"] for f in fams.values())
    judged = [w for w in words if w not in ("too_few",)]
    if len(set(judged)) == 1:
        overall = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged)))
    verdict = "device_invalid" if not g1 else ("subset_broken" if not covered else overall)

    out = {"registry": "docs/908", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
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
        print("%-14s deaths %3d | in_sight %3d (%.1f%%) | could_reach %5.1f%% | "
              "one_step %5.1f%% | far_short %5.1f%% | shortfall med %s | -> %s"
              % (fam, e["deaths"], e["in_sight"], 100 * (e["in_sight_share_of_deaths"] or 0),
                 100 * e["share"]["could_have_reached"], 100 * e["share"]["one_step_short"],
                 100 * e["share"]["far_short"], e["shortfall_median"], e["word"]))
    print("anchor %d/%d | covered %s | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, covered, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
