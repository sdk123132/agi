"""docs/860: is the early-death cliff a search-phase artefact?

Arithmetic first (verified from the live config, not assumed): E0 = 50, passive 1.0/step,
move 1.5/step (2.5 together), rest_energy_gain = 0.0.  A life that never eats therefore
cannot outlive 50 steps, and one that walks every step dies at 20.  docs/856 measured the
earliest deaths at step 23-25 and a median of 28, so every death in the 23-30 window is a
life that never got its first meal.

That turns the question into an intervention: if the first 15 steps are the search phase,
handing the agent the true bearing to the nearest remaining resource - only while its
sensor sees nothing - should move the early-death rate.  Step 16 onward the two arms are
identical, so the only difference is 15 steps of action.

Arm A  control : the same configuration every previous mortality probe used
Arm B  bearing : identical, but for steps < 15 with no visible resource, the action is
                 replaced by a unit move toward the true nearest remaining resource.

B is a DIAGNOSTIC, not a claim about a learnable algorithm.

output: results/axisA_death_race_20261121.json
usage : python scripts/axisA_death_race.py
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
from scripts.l2real_neural_transfer import HORIZON, THETA  # noqa: E402
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "1850000"))
SEEDS = 200
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
ARMS = ("A", "B")
# docs/860 §3: the control must be the arm docs/852/856 measured (results/ipw_probe_20261120.json
# is arms["cells"], causal_scm_v2_run.ARM_KW["cells"]).  The first attempt of this script left
# frontier_pick unset and the anchor read 83 deaths instead of 36 - recorded in docs/861 §1.
ARM_KW = {"A": dict(frontier_pick="cells"), "B": dict(frontier_pick="cells")}
K = 15            # intervention window; derived from E0 / 2.5 = 20, not tuned (docs/860 §1)
CUT = 50          # mortality cutoff of interest (docs/856: the cliff)
BLOCK = 8         # 25 blocks of 8 seeds, so the per-block vector can be recomputed
BOOT = 10000

ANCHOR_BAND = 2150000
ANCHOR_EXPECT = 36  # docs/852/856, sparse_short5, seeds 0-199, control arm


def run_life(family: str, seed: int, arm: str) -> dict:
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(ARM_KW[arm])
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg.resources)
    steps = meals = overrides = 0
    first_meal = None
    visible_first_k = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        if arm == "B" and steps < K and not obs.visible_resources:
            live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
            if live:
                x, y = obs.position
                t = min(live, key=lambda r: math.hypot(r.x - x, r.y - y))
                dx, dy = t.x - x, t.y - y
                d = math.hypot(dx, dy)
                if d > 1e-9:
                    a = Action.move(dx / d * cfg.max_move_distance,
                                    dy / d * cfg.max_move_distance)
                    overrides += 1
        if steps < K and obs.visible_resources:
            visible_first_k += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= HORIZON and obs.alive)
    return {"alive": alive, "steps": steps,
            "death_step": None if alive else steps,
            "spawn": spawn, "meals": meals, "first_meal_step": first_meal,
            "overrides": overrides, "visible_steps_first_k": visible_first_k,
            "energy_end": round(obs.energy, 4), "integrity_end": round(obs.integrity, 4)}


def cell(job) -> dict:
    family, seed = job
    return {"family": family, "seed": seed,
            "arms": {arm: run_life(family, seed, arm) for arm in ARMS}}


def died(life: dict, cut: int) -> int:
    return int(life["death_step"] is not None and life["death_step"] < cut)


def boot_ci(diffs: np.ndarray, rng: np.random.Generator) -> list[float]:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    means = diffs[idx].mean(axis=1)
    return [round(float(np.percentile(means, 2.5)), 4),
            round(float(np.percentile(means, 97.5)), 4)]


def rescue_block(frows: list[dict]) -> dict:
    """docs/864 Q1: the lives that never ate in A but did eat in B.

    Their B-arm first-meal step says whether the bearing simply fed them inside the
    15-step window (mechanical) or whether the override bent the whole later trajectory.
    """
    steps = [r["arms"]["B"]["first_meal_step"] for r in frows
             if r["arms"]["A"]["first_meal_step"] is None
             and r["arms"]["B"]["first_meal_step"] is not None]
    lost = [r["arms"]["A"]["first_meal_step"] for r in frows
            if r["arms"]["A"]["first_meal_step"] is not None
            and r["arms"]["B"]["first_meal_step"] is None]
    out = {"n": len(steps), "steps": sorted(steps), "lost": len(lost),
           "inside_window": int(sum(1 for x in steps if x <= K)),
           "median": float(statistics.median(steps)) if steps else None,
           "p25": float(np.percentile(steps, 25)) if steps else None,
           "p75": float(np.percentile(steps, 75)) if steps else None}
    if len(steps) < 10:
        out["judgement"] = "too_few"
    elif out["median"] <= K:
        out["judgement"] = "window_fed"
    else:
        out["judgement"] = "beyond_window"
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "axisA_death_race_20261121%s.json" % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, BAND + s) for f in FAMILIES for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=4)
        anchor_rows = [pool.apply_async(run_life, (FAMILIES[0], ANCHOR_BAND + s, "A"))
                       for s in range(SEEDS)]
        anchor = [h.get() for h in anchor_rows]

    anchor_deaths = sum(1 for a in anchor if not a["alive"])
    anchor_ok = anchor_deaths == ANCHOR_EXPECT

    rng = np.random.default_rng(20261121)
    fam_out = {}
    a_drops = []
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        n = len(frows)
        a50 = np.array([died(r["arms"]["A"], CUT) for r in frows], dtype=float)
        b50 = np.array([died(r["arms"]["B"], CUT) for r in frows], dtype=float)
        diffs = a50 - b50
        blocks = [float(diffs[i:i + BLOCK].mean()) for i in range(0, n, BLOCK)]

        def med_first(arm):
            v = [r["arms"][arm]["first_meal_step"] for r in frows
                 if r["arms"][arm]["first_meal_step"] is not None]
            return float(statistics.median(v)) if v else None

        def n_dead(arm, cut):
            return int(sum(died(r["arms"][arm], cut) for r in frows))

        over = sum(r["arms"]["B"]["overrides"] for r in frows)
        dose = over / (n * K)
        ae = sorted(r["arms"]["A"]["death_step"] for r in frows
                    if r["arms"]["A"]["death_step"] is not None)
        be = sorted(r["arms"]["B"]["death_step"] for r in frows
                    if r["arms"]["B"]["death_step"] is not None)
        fam_out[fam] = {
            "lives_per_arm": n,
            "deaths_final": {a: n_dead(a, 10 ** 6) for a in ARMS},
            "deaths_before_50": {a: n_dead(a, CUT) for a in ARMS},
            "mortality50": {a: round(n_dead(a, CUT) / n, 4) for a in ARMS},
            "death_step_median": {"A": float(statistics.median(ae)) if ae else None,
                                  "B": float(statistics.median(be)) if be else None},
            "death_step_min": {"A": ae[0] if ae else None, "B": be[0] if be else None},
            "first_meal_median": {"A": med_first("A"), "B": med_first("B")},
            "never_ate": {"A": int(sum(1 for r in frows
                                       if r["arms"]["A"]["first_meal_step"] is None)),
                          "B": int(sum(1 for r in frows
                                       if r["arms"]["B"]["first_meal_step"] is None))},
            "spawn_mean": round(float(np.mean([r["arms"]["A"]["spawn"] for r in frows])), 4),
            "dose_overrides": over, "dose_rate": round(dose, 4),
            "lives_touched": int(sum(1 for r in frows if r["arms"]["B"]["overrides"])),
            "rescue": rescue_block(frows),            "delta": {"mean": round(float(diffs.mean()), 4),
                      "ci95": boot_ci(diffs, rng),
                      "blocks": len(blocks), "block_values": [round(x, 4) for x in blocks],
                      "mde": 0.05},
        }
        e = fam_out[fam]
        e["G2_dose_ok"] = bool(dose >= 0.05)
        e["G3_first_meal_earlier"] = bool(
            e["first_meal_median"]["A"] is not None and e["first_meal_median"]["B"] is not None
            and e["first_meal_median"]["B"] < e["first_meal_median"]["A"])
        d = e["delta"]
        lo, hi = d["ci95"]
        if not e["G2_dose_ok"]:
            e["judgement"] = "empty_comparison"
        elif lo > 0 and d["mean"] >= d["mde"]:
            e["judgement"] = "cliff_is_search"
        elif hi < 0:
            e["judgement"] = "bearing_harmful"
        else:
            e["judgement"] = "indeterminate"
        a_drops.append(d["mean"])

    total_deaths_a = sum(fam_out[f]["deaths_final"]["A"] for f in FAMILIES)
    meds = [v for f in FAMILIES for v in [fam_out[f]["death_step_median"]["A"]] if v]
    g1 = bool(total_deaths_a >= 40 and meds and 20 <= statistics.median(meds) <= 45)

    hits = [f for f in FAMILIES if fam_out[f]["judgement"] == "cliff_is_search"]
    harmed = [f for f in FAMILIES if fam_out[f]["judgement"] == "bearing_harmful"]
    if not (g1 and anchor_ok):
        verdict = "device_invalid" if not g1 else "anchor_drift"
    elif len(hits) >= 2:
        verdict = "cliff_is_search"
    elif len(hits) == 1:
        verdict = "partial_single_family"
    elif harmed:
        verdict = "bearing_harmful"
    else:
        verdict = "indeterminate"

    out = {
        "registry": "docs/860", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
        "arms": list(ARMS), "k_window": K, "cutoff": CUT, "block_size": BLOCK,
        "lives": len(rows) * len(ARMS), "workers": int(os.environ.get("AXIS_WORKERS", "6")),
        "device": {"G1_total_deaths_A": total_deaths_a,
                   "G1_median_death_step_A": float(statistics.median(meds)) if meds else None,
                   "G1_pass": g1,
                   "anchor_band": ANCHOR_BAND, "anchor_deaths": anchor_deaths,
                   "anchor_expected": ANCHOR_EXPECT, "anchor_pass": anchor_ok},
        "parity": {"a_minus_b_means": {f: fam_out[f]["delta"]["mean"] for f in FAMILIES}},
        "families": fam_out,
        "verdict": verdict,
        "seconds": round(time.time() - t0, 1),
        "seed_rows": [{"family": r["family"], "seed": r["seed"],
                       **{f"death_{a}": r["arms"][a]["death_step"] for a in ARMS},
                       **{f"first_meal_{a}": r["arms"][a]["first_meal_step"] for a in ARMS},
                       **{f"overrides_{a}": r["arms"][a]["overrides"] for a in ARMS},
                       "spawn": round(r["arms"]["A"]["spawn"], 4)} for r in rows],
    }
    out["comparison"] = {"arm": "bearing_first15", "control": "control",
                         "anchor": CUT, "question_id": "death_race_at_cutoff"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fam_out[fam]
        d = e["delta"]
        print("%-14s mort50 A %.3f B %.3f | d %+.4f [%+.4f,%+.4f] | dose %.3f | "
              "1st meal A %s B %s | %s"
              % (fam, e["mortality50"]["A"], e["mortality50"]["B"], d["mean"],
                 d["ci95"][0], d["ci95"][1], e["dose_rate"],
                 e["first_meal_median"]["A"], e["first_meal_median"]["B"], e["judgement"]))
    print("G1 deaths A %d median %s | anchor %d (expect %d) | verdict %s | %.1fs"
          % (total_deaths_a, out["device"]["G1_median_death_step_A"],
             anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
