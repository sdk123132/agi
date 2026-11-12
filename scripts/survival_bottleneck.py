"""docs/902: what kills the lives that survive past step fifty?

docs/901 showed the early-death rescue barely converts into survival (26.9 points of early
death bought 1.25 points of survival), so the binding constraint for survival is somewhere
after step fifty.  This run measures, for every life, the energy and integrity at death, how
many steps had passed since the last meal, and how many meals landed in the final fifty steps,
so the two candidate constraints can be told apart:

  H1 foraging gap   the last meal was >= 20 steps before death
  H2 small tank     a meal landed < 20 steps before death and it still was not enough

Twenty comes from arithmetic, not fitting: one meal is at most 25 energy at 2.5 per step, i.e.
about ten moving steps, so twenty is twice what a single meal can carry.

output: results/survival_bottleneck_20261112.json
usage : python scripts/survival_bottleneck.py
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
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "2176000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
ARMS = {"A": False, "B": True}          # arm -> use the q90 bearing signal
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
K = 15
CUT = 50
GRID = math.pi / 2
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_one(job) -> dict:
    family, seed, arm, apply_decay = job
    use_signal = ARMS[arm]
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = meals = contacts = visible_steps = overrides = 0
    last_meal = None
    meal_steps = []
    for step in range(TOTAL):
        if apply_decay and step > 0 and step % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        if obs.visible_resources:
            visible_steps += 1
        before = obs.integrity
        a = agent.act(obs)
        if use_signal and steps < K and not obs.visible_resources:
            live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
            if live:
                x, y = obs.position
                t = min(live, key=lambda r: math.hypot(r.x - x, r.y - y))
                th = round(math.atan2(t.y - y, t.x - x) / GRID) * GRID
                a = Action.move(math.cos(th) * cfg.max_move_distance,
                                math.sin(th) * cfg.max_move_distance)
                overrides += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        drop = before - obs.integrity
        if drop > 0:
            contacts += int(round(drop / max(1e-9, cfg.hazard_damage)))
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            last_meal = steps
            meal_steps.append(steps)
    alive = int(steps >= TOTAL and obs.alive)
    since = (steps - last_meal) if last_meal is not None else steps + 1
    return {"family": family, "seed": seed, "arm": arm, "alive": alive,
            "steps": steps, "death_step": None if alive else steps,
            "energy_end": round(obs.energy, 4), "integrity_end": round(obs.integrity, 4),
            "since_meal_at_end": int(since),
            "meals_total": meals,
            "meals_last_50": int(sum(1 for m in meal_steps if m > steps - 50)),
            "contacts": contacts, "visible_steps": visible_steps,
            "overrides": overrides}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "survival_bottleneck_20261112%s.json"
                            % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, BAND + s, a, True) for f in FAMILIES for s in range(SEEDS) for a in ARMS]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)
        anchor = [p.get() for p in
                  [pool.apply_async(run_one, (("sparse_short5", ANCHOR_BAND + s, "A", False),))
                   for s in range(200)]]

    anchor_deaths = sum(1 for r in anchor if not r["alive"])
    lives = {(r["family"], r["seed"], r["arm"]): r for r in rows}
    fams = {}
    words_d1, words_d2 = [], []
    for fam in FAMILIES:
        a = [lives[(fam, BAND + s, "A")] for s in range(SEEDS)]
        b = [lives[(fam, BAND + s, "B")] for s in range(SEEDS)]
        late = [r for r in a if not r["alive"] and r["death_step"] > CUT]
        starved = [r for r in late if r["energy_end"] <= 0 and r["integrity_end"] > 0]
        hazard = [r for r in late if r["integrity_end"] <= 0]
        share_starve = (len(starved) / len(late)) if late else None
        gap_median = (float(statistics.median([r["since_meal_at_end"] for r in starved]))
                      if starved else None)
        resc = [s for s in range(SEEDS)
                if not lives[(fam, BAND + s, "A")]["alive"]
                and lives[(fam, BAND + s, "A")]["death_step"] <= CUT
                and (lives[(fam, BAND + s, "B")]["alive"]
                     or lives[(fam, BAND + s, "B")]["death_step"] > CUT)]
        resc_deaths = [lives[(fam, BAND + s, "B")]["death_step"] or TOTAL for s in resc]
        d1 = None if share_starve is None else ("late_death_is_starvation" if share_starve >= 0.70
                                                else "late_death_is_hazard")
        d2 = None if gap_median is None else ("foraging_gap" if gap_median >= 20
                                              else "tank_too_small")
        if len(late) < 30:
            d1, d2 = "too_few", "too_few"
        if d1:
            words_d1.append(d1)
        if d2:
            words_d2.append(d2)
        fams[fam] = {
            "deaths_A": sum(1 for r in a if not r["alive"]),
            "survival": {"A": round(float(np.mean([r["alive"] for r in a])), 4),
                         "B": round(float(np.mean([r["alive"] for r in b])), 4)},
            "late_deaths": len(late), "late_share_of_all": round(
                len(late) / max(1, sum(1 for r in a if not r["alive"])), 4),
            "share_starved": None if share_starve is None else round(share_starve, 4),
            "share_hazard": round(len(hazard) / len(late), 4) if late else None,
            "gap_median": gap_median,
            "gap_p25_p75": ([float(np.percentile([r["since_meal_at_end"] for r in starved], 25)),
                             float(np.percentile([r["since_meal_at_end"] for r in starved], 75))]
                            if starved else None),
            "meals_last50_median": (float(statistics.median([r["meals_last_50"] for r in starved]))
                                    if starved else None),
            "visible_share": round(float(np.mean([r["visible_steps"] / max(1, r["steps"])
                                                  for r in a])), 4),
            "D1": d1, "D2": d2,
            "rescue": {"n": len(resc), "alive_at_300": sum(
                1 for s in resc if lives[(fam, BAND + s, "B")]["alive"]),
                "death_p25": float(np.percentile(resc_deaths, 25)) if resc_deaths else None,
                "death_median": float(statistics.median(resc_deaths)) if resc_deaths else None,
                "death_p75": float(np.percentile(resc_deaths, 75)) if resc_deaths else None},
        }

    def overall(ws, split_word):
        judged = [w for w in ws if w not in ("too_few", None)]
        if not judged:
            return "too_few"
        if len(set(judged)) == 1:
            return judged[0] if len(judged) >= 2 else "partial_single_family"
        return split_word

    g1 = bool(anchor_deaths == ANCHOR_EXPECT
              and sum(f["deaths_A"] for f in fams.values()) >= 40)
    v1, v2 = overall(words_d1, "family_split_death_cause"), overall(words_d2, "family_split_constraint")
    verdict = "device_invalid" if not g1 else f"{v1} + {v2}"

    out = {"registry": "docs/902", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "arms": list(ARMS), "gamma": GAMMA, "k_window": K, "cutoff": CUT,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_A_total": sum(f["deaths_A"] for f in fams.values()),
                      "G1_pass": g1},
           "families": fams, "D1": v1, "D2": v2, "verdict": verdict,
           "seconds": round(time.time() - t0, 1),
           "comparison": {"arm": "baseline_cells", "control": "baseline_cells",
                          "anchor": CUT, "question_id": "survival_bottleneck"},
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv A %.3f | late deaths %d (%.0f%% of all) | starved share %s | "
              "gap med %s | D1 %s | D2 %s"
              % (fam, e["survival"]["A"], e["late_deaths"],
                 100 * (e["late_share_of_all"] or 0), e["share_starved"],
                 e["gap_median"], e["D1"], e["D2"]))
        print("    rescue n=%d alive@300=%d death p25/med/p75 %s"
              % (e["rescue"]["n"], e["rescue"]["alive_at_300"],
                 (e["rescue"]["death_p25"], e["rescue"]["death_median"], e["rescue"]["death_p75"])))
    print("anchor %d/%d | verdict %s | %.1fs" % (anchor_deaths, ANCHOR_EXPECT, verdict,
                                                 out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
