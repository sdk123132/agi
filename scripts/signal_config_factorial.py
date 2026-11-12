"""docs/896: the 2x2 factorial - quantized bearing signal x C1 config, all four
arms inside the pure-decay gradient (docs/880-881 device).

Arms: A baseline no signal; B baseline + q90 bearing; C C1 config no signal;
D C1 + q90 bearing.  Interaction I = mean(D-A) - mean(B-A) - mean(C-A),
bootstrapped per seed over the paired quadruple.

delta definitions: "B_minus_A_signal", "C_minus_A_config", "D_minus_A_both".
output: results/axisA_s2_s4_factorial_20261112_b.json
usage : python scripts/signal_config_factorial.py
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

BAND = int(os.environ.get("AXIS_BAND", "1867000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "200"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES = 3
STEPS_PER_PHASE = 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
K = 15
CUT = 50
GRID = math.pi / 2          # q90: snap to four cardinal directions
BOOT = 10000
BLOCK = 8
MDE = 0.05

BASE_THETA = dict(THETA)
C1_THETA = dict(BASE_THETA, sweep_cutoff=0.85)
ARMS = {
    "A": {"theta": BASE_THETA, "signal": False},
    "B": {"theta": BASE_THETA, "signal": True},
    "C": {"theta": C1_THETA, "signal": False},
    "D": {"theta": C1_THETA, "signal": True},
}


def run_one(job) -> dict:
    family, seed, arm, apply_decay = job
    spec = ARMS[arm]
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(spec["theta"]), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = meals = overrides = 0
    first_meal = None
    meals_seg = [0] * PHASES
    switches = []
    spawn = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                for r in cfg.resources)
    for step in range(TOTAL):
        phase = step // STEPS_PER_PHASE
        if apply_decay and step > 0 and step % STEPS_PER_PHASE == 0:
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
        if spec["signal"] and steps < K and not obs.visible_resources:
            live = [r for r in cfg.resources if env.resource_remaining(r.entity_id) > 0]
            if live:
                x, y = obs.position
                t = min(live, key=lambda r: math.hypot(r.x - x, r.y - y))
                theta = math.atan2(t.y - y, t.x - x)
                theta = round(theta / GRID) * GRID
                a = Action.move(math.cos(theta) * cfg.max_move_distance,
                                math.sin(theta) * cfg.max_move_distance)
                overrides += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            meals_seg[phase] += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "arm": arm, "alive": alive,
            "steps": steps, "death_step": None if alive else steps,
            "spawn": round(spawn, 9), "meals_total": meals,
            "meals_per_segment": meals_seg, "first_meal_step": first_meal,
            "overrides": overrides, "switches": switches,
            "energy_end": round(obs.energy, 4), "integrity_end": round(obs.integrity, 4)}


def died(life: dict, cut: int) -> int:
    return int(life["death_step"] is not None and life["death_step"] < cut)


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
    out_path = os.path.join(ROOT, "results",
                            "axisA_factorial_2175000_20261112%s.json"
                            % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    jobs = [(f, BAND + s, a, True) for f in FAMILIES for s in range(SEEDS) for a in ARMS]
    with Pool(6) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)
        # docs/900: the anchor is defined on seeds 2150000..2150199 (200 lives, expected 36).
        # Scaling it with SEEDS made a 400-seed run compare 400 lives against an expectation of 36.
        anchor = [pool.apply_async(run_one, (("sparse_short5", 2_150_000 + s, "A", False),))
                  for s in range(200)]
        anchor_rows = [h.get() for h in anchor]

    anchor_deaths = sum(1 for r in anchor_rows if not r["alive"])
    anchor_ok = anchor_deaths == 36

    lives = {(r["family"], r["seed"], r["arm"]): r for r in rows}
    fams = {}
    words = []
    for fi, fam in enumerate(FAMILIES):
        vec = {a: np.array([died(lives[(fam, BAND + s, a)], CUT) for s in range(SEEDS)],
                           dtype=float) for a in ARMS}
        dB = boot(vec["B"] - vec["A"], np.random.default_rng([20261112, fi, 1]))
        dC = boot(vec["C"] - vec["A"], np.random.default_rng([20261112, fi, 2]))
        dD = boot(vec["D"] - vec["A"], np.random.default_rng([20261112, fi, 3]))
        dI = boot(vec["D"] - vec["A"] - (vec["B"] - vec["A"]) - (vec["C"] - vec["A"]),
                  np.random.default_rng([20261112, fi, 4]))
        ilo, ihi = dI["ci95"]
        # docs/900: |I| below the pre-registered resolution (0.11 at n=400) is not a direction.
        degenerate = bool(np.all(vec["C"] == vec["A"]))
        if degenerate:
            word = "degenerate_no_c1"
        elif abs(dI["mean"]) < 0.11:
            word = "below_resolution"
        elif ilo > 0:
            word = "synergistic"
        elif ihi < 0:
            word = "subadditive"
        else:
            word = "indeterminate"
        words.append(word)
        fams[fam] = {
            "mortality50": {a: round(float(vec[a].mean()), 4) for a in ARMS},
            "delta_signal": dB, "delta_config": dC, "delta_both": dD,
            "interaction": dI, "verdict": word,
            "meals_seg": {a: [round(float(np.mean([lives[(fam, BAND + s, a)]["meals_per_segment"][p]
                                                   for s in range(SEEDS)])), 4) for p in range(PHASES)]
                          for a in ARMS},
        }

    # docs/900 G2: the C1 replication of docs/890 used the same band, seeds 0-199, the same arms
    # and the same decay; those cells must come back bit-identical or the device moved.
    g2 = {"family": "sparse_8", "seeds": 200,
          "expected_survival_A": 0.14, "expected_delta_C": 0.075}
    if "sparse_8" in FAMILIES and SEEDS >= 200:
        sa = [lives[("sparse_8", BAND + s, "A")]["alive"] for s in range(200)]
        sc = [lives[("sparse_8", BAND + s, "C")]["alive"] for s in range(200)]
        surv_a = sum(sa) / len(sa)
        delta_c = sum(sc) / len(sc) - surv_a
        g2.update({"measured_survival_A": round(surv_a, 4),
                   "measured_delta_C": round(delta_c, 4),
                   "pass": bool(abs(surv_a - 0.14) < 1e-9 and abs(delta_c - 0.075) < 1e-9)})
        g2_ok = bool(g2["pass"])
    else:
        g2["pass"] = None
        g2_ok = True

    same = len(set(words)) == 1
    judged = [w for w in words if w != "degenerate_no_c1"]
    if not anchor_ok:
        verdict = "device_invalid"
    elif not g2_ok:
        verdict = "anchor_drift"
    elif not judged:
        verdict = "degenerate_no_c1"
    elif len(set(judged)) == 1:
        verdict = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        verdict = "family_split_" + "_".join(sorted(set(judged)))

    out = {"registry": "docs/900", "band": BAND, "families": FAMILIES,
           "arms": list(ARMS), "gamma": GAMMA, "k_window": K, "cutoff": CUT,
           "delta_definitions": {"signal": "B_minus_A_signal",
                                 "config": "C_minus_A_config",
                                 "both": "D_minus_A_both",
                                 "interaction": "I = (D-A) - (B-A) - (C-A)"},
           "mde": MDE, "rng_bootstrap": "default_rng([20261112, fam_idx, eff_idx])",
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": 36,
                      "anchor_pass": anchor_ok,
                      "G2_zero_drift": g2},
           "families": fams, "verdict": verdict,
           "expected_verdict": "subadditive",
           "seconds": round(time.time() - t0, 1),
           "seed_rows": rows,
           "comparison": {"arm": "D_signal_plus_C1", "control": "A_baseline",
                          "anchor": CUT, "question_id": "signal_config_factorial"}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s mort A %.3f B %.3f C %.3f D %.3f | dB %+0.3f dC %+0.3f "
              "dD %+0.3f | I %+0.4f %s -> %s"
              % (fam, e["mortality50"]["A"], e["mortality50"]["B"],
                 e["mortality50"]["C"], e["mortality50"]["D"],
                 e["delta_signal"]["mean"], e["delta_config"]["mean"],
                 e["delta_both"]["mean"], e["interaction"]["mean"],
                 e["interaction"]["ci95"], e["verdict"]))
    print("verdict %s | %.1fs | json %s" % (verdict, out["seconds"],
                                            os.path.relpath(out_path, ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
