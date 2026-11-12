"""docs/904: per-life energy ledger and the feasibility floor for a 300-step survival.

docs/903 found that most deaths happen at step 244-278 with the tank empty, so the question is
whether the world still holds enough energy at that point for any policy to reach step 300.

For every life this records what it ate, what the two halvings destroyed (measured, not
assumed) and what is still sitting in the resources at the end.  The identity
intake + decayed + left == initial total must hold exactly; if it does not, the ledger is
wrong and nothing else in the run counts.

For each dead life the upper bound is
    available = 50 + intake + left + decayed
against
    required  = 300 + 1.5 * 300 * move_rate - 50
available assumes every joule in the world could have been eaten before the halvings, so it is
an upper bound on feasibility, NOT a claim about what any learnable policy can reach.

output: results/energy_ledger_20261112.json
usage : python scripts/energy_ledger.py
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

BAND = int(os.environ.get("AXIS_BAND", "2177000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
PASSIVE, MOVE = 1.0, 1.5
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_one(job) -> dict:
    family, seed, apply_decay = job
    cfg = transfer_world(family, seed)
    initial = float(sum(r.energy for r in cfg.resources))
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = moving = intake = 0.0
    decayed = 0.0
    decay_events = []
    for step in range(TOTAL):
        if apply_decay and step > 0 and step % STEPS_PER_PHASE == 0:
            before = sum(env._remaining.values())
            for k in env._remaining:
                env._remaining[k] *= GAMMA
            after = sum(env._remaining.values())
            decayed += before - after
            decay_events.append({"step": step, "before": round(before, 4),
                                 "after": round(after, 4)})
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if a.kind.value == "move":
            moving += 1
        intake += float(r.info.get("energy_gained", 0.0) or 0.0)
    left = float(sum(env._remaining.values()))
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps),
            "initial": round(initial, 6), "intake": round(intake, 6),
            "decayed": round(decayed, 6), "left": round(left, 6),
            "identity_residual": round(intake + decayed + left - initial, 9),
            "moving_steps": int(moving), "move_rate": round(moving / max(1, steps), 4),
            "decay_events": decay_events}


def required_300(move_rate: float) -> float:
    return 300.0 + MOVE * 300.0 * move_rate - 50.0


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "energy_ledger_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
    worst_residual = max(abs(r["identity_residual"]) for r in rows)
    g2 = bool(worst_residual < 1e-6)

    fams = {}
    floor_words, policy_shares = [], []
    for fam in FAMILIES:
        fr = [r for r in rows if r["family"] == fam]
        dead = [r for r in fr if not r["alive"]]
        alive = [r for r in fr if r["alive"]]
        scored = []
        for r in dead:
            avail = 50.0 + r["intake"] + r["left"] + r["decayed"]
            req = required_300(r["move_rate"])
            scored.append((avail < req, req - avail))
        infeasible = sum(1 for flag, _ in scored if flag)
        share = infeasible / len(scored) if scored else None
        word = None
        if share is not None:
            word = ("floor_infeasible" if share >= 0.50 else
                    "floor_not_binding" if share < 0.20 else "floor_partial")
        floor_words.append(word)
        policy_shares.append(1 - share if share is not None else None)
        fams[fam] = {
            "lives": len(fr), "deaths": len(dead), "survival": round(len(alive) / len(fr), 4),
            "intake_median": round(float(statistics.median([r["intake"] for r in fr])), 2),
            "intake_median_survivors": (round(float(statistics.median([r["intake"] for r in alive])), 2)
                                        if alive else None),
            "decayed_median": round(float(statistics.median([r["decayed"] for r in fr])), 2),
            "left_median": round(float(statistics.median([r["left"] for r in fr])), 2),
            "left_share_survivors": (round(float(np.median([r["left"] / r["initial"] for r in alive])), 4)
                                     if alive else None),
            "decayed_share": round(float(np.median([r["decayed"] / r["initial"] for r in fr])), 4),
            "move_rate_median": round(float(statistics.median([r["move_rate"] for r in fr])), 4),
            "floor_share": None if share is None else round(share, 4),
            "policy_share": None if share is None else round(1 - share, 4),
            "required_300_median": round(float(statistics.median(
                [required_300(r["move_rate"]) for r in fr])), 1),
            "available_median_dead": (round(float(statistics.median(
                [50 + r["intake"] + r["left"] + r["decayed"] for r in dead])), 1)
                if dead else None),
            "word": word,
        }

    judged = [w for w in floor_words if w]
    if not judged:
        v1 = "too_few"
    elif len(set(judged)) == 1:
        v1 = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        v1 = "family_split_" + "_".join(sorted(set(judged)))

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(f["deaths"] for f in fams.values()) >= 40)
    verdict = "device_invalid" if not g1 else ("accounting_broken" if not g2 else v1)

    out = {"registry": "docs/904", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "passive": PASSIVE, "move": MOVE,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(f["deaths"] for f in fams.values()),
                      "worst_identity_residual": worst_residual, "G2_accounting": g2,
                      "G1_pass": g1},
           "families": fams, "floor_verdict": v1,
           "policy_share_mean": (round(float(np.mean([p for p in policy_shares if p is not None])), 4)
                                 if any(p is not None for p in policy_shares) else None),
           "verdict": verdict, "seconds": round(time.time() - t0, 1), "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv %.3f | intake med %s (surv %s) | decayed %s (%.0f%%) | left %s | "
              "move_rate %.2f | required %.0f | avail(dead) %s | floor %s -> %s"
              % (fam, e["survival"], e["intake_median"], e["intake_median_survivors"],
                 e["decayed_median"], 100 * e["decayed_share"], e["left_median"],
                 e["move_rate_median"], e["required_300_median"], e["available_median_dead"],
                 e["floor_share"], e["word"]))
    print("identity worst residual %.2e | anchor %d/%d | verdict %s | %.1fs"
          % (worst_residual, anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
