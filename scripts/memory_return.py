"""docs/912: at the same low-fuel threshold, walk to where the food was remembered instead of
where it is currently seen.

docs/911 killed the "walk at what you can see" rule.  docs/907's modal death in the short
families is saw_but_far - the resource had been seen earlier and was far away at death - which
suggests the missing piece is memory rather than eyes.  Three arms, identical in everything
else:

  A  baseline, no rule
  V  visible  (the docs/911 arm B), threshold 5
  M  memory   threshold 5, walks to the nearest position where a resource was last seen with
              energy still in it; inherits the 0.2 sensor noise, so memory holds what was
              observed, not the truth

output: results/memory_return_20261112.json
usage : python scripts/memory_return.py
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
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "2181000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "400"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
ARMS = ("A", "V", "M")
T = 5.0
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
CUT = 50
BOOT, BLOCK, MDE = 10000, 8, 0.05
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_one(job) -> dict:
    family, seed, arm, apply_decay = job
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    memory = {}                     # entity_id -> (x, y, remaining when last seen)
    steps = overrides = blind_overrides = 0
    while steps < TOTAL:
        if apply_decay and steps > 0 and steps % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        for e in obs.visible_resources:
            memory[e.entity_id] = (e.x, e.y, e.remaining_energy)
        a = agent.act(obs)
        if arm != "A" and obs.energy <= T:
            x, y = obs.position
            target = None
            if arm == "V" and obs.visible_resources:
                e = min(obs.visible_resources, key=lambda o: math.hypot(o.x - x, o.y - y))
                target = (e.x, e.y)
            elif arm == "M" and not obs.visible_resources:
                live = [(pos[0], pos[1]) for pos in memory.values()
                        if pos[2] is None or pos[2] > 0]
                if live:
                    px, py = min(live, key=lambda p: math.hypot(p[0] - x, p[1] - y))
                    target = (px, py)
                    blind_overrides += 1
            if target is not None:
                dx, dy = target[0] - x, target[1] - y
                d = math.hypot(dx, dy)
                if d > 1e-9:
                    a = Action.move(dx / d * cfg.max_move_distance,
                                    dy / d * cfg.max_move_distance)
                    overrides += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "arm": arm, "alive": alive,
            "steps": int(steps), "death_step": None if alive else int(steps),
            "overrides": overrides, "blind_overrides": blind_overrides,
            "memory_size": len(memory)}


def died(r: dict, cut: int) -> int:
    return int(r["death_step"] is not None and r["death_step"] < cut)


def boot(d: np.ndarray, rng) -> dict:
    n = len(d)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = d[idx].mean(axis=1)
    return {"mean": round(float(d.mean()), 4),
            "ci95": [round(float(np.percentile(m, 2.5)), 4),
                     round(float(np.percentile(m, 97.5)), 4)],
            "blocks": n // BLOCK,
            "block_values": [round(float(d[i:i + BLOCK].mean()), 4)
                             for i in range(0, n - n % BLOCK, BLOCK)]}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "memory_return_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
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
    L = {(r["family"], r["seed"], r["arm"]): r for r in rows}
    rng = np.random.default_rng(20261121)
    fams = {}
    for fam in FAMILIES:
        alive = {a: np.array([L[(fam, BAND + s, a)]["alive"] for s in range(SEEDS)], float)
                 for a in ARMS}
        m50 = {a: np.array([died(L[(fam, BAND + s, a)], CUT) for s in range(SEEDS)], float)
               for a in ARMS}
        dose = {a: round(float(np.mean([L[(fam, BAND + s, a)]["overrides"] > 0
                                        for s in range(SEEDS)])), 4) for a in ("V", "M")}
        blind = round(float(np.mean([L[(fam, BAND + s, "M")]["blind_overrides"] > 0
                                     for s in range(SEEDS)])), 4)
        e = {"survival": {a: round(float(alive[a].mean()), 4) for a in ARMS},
             "mortality50": {a: round(float(m50[a].mean()), 4) for a in ARMS},
             "dose": dose, "M_fired_blind_share": blind, "delta": {}}
        for label, x, y in (("M_minus_A", "M", "A"), ("V_minus_A", "V", "A"),
                            ("M_minus_V", "M", "V")):
            b = boot(alive[x] - alive[y], rng)
            b["pass"] = bool(b["ci95"][0] > 0 and b["mean"] >= MDE)
            e["delta"][label] = b
        for a in ("V", "M"):
            h = boot(m50[a] - m50["A"], rng)
            e[f"harm_{a}"] = bool(h["ci95"][0] > 0 and h["mean"] >= MDE)
            e[f"harm_{a}_detail"] = h
        fams[fam] = e

    g1 = bool(anchor_deaths == ANCHOR_EXPECT and sum(
        1 for r in rows if r["arm"] == "A" and not r["alive"]) >= 40)
    m_dose_ok = all(fams[f]["dose"]["M"] >= 0.05 for f in FAMILIES)
    harms = [f for f in FAMILIES if fams[f]["harm_M"]]
    p1 = [f for f in FAMILIES if fams[f]["delta"]["M_minus_A"]["pass"]]
    p2 = [f for f in FAMILIES if fams[f]["delta"]["M_minus_V"]["pass"]]
    if not g1:
        verdict = "device_invalid"
    elif not m_dose_ok:
        verdict = "memory_never_fires"
    elif harms:
        verdict = "rule_burns_fuel"
    elif p2:
        verdict = "memory_beats_sight" if len(p2) >= 1 else "indeterminate"
    elif p1:
        verdict = "memory_helps_but_not_over_sight"
    else:
        verdict = "memory_no_edge"

    out = {"registry": "docs/912", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "arms": list(ARMS), "threshold": T, "gamma": GAMMA, "cutoff": CUT, "mde": MDE,
           "lives": len(rows), "device": {"anchor_deaths": anchor_deaths,
                                          "anchor_expected": ANCHOR_EXPECT,
                                          "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                                          "G1_pass": g1},
           "families": fams, "P1_families": p1, "P2_families": p2, "harms": harms,
           "verdict": verdict, "seconds": round(time.time() - t0, 1), "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        print("%-14s surv A %.3f V %.3f M %.3f | M-A %+.3f %s | M-V %+.3f %s | dose M %.2f | harm %s"
              % (fam, e["survival"]["A"], e["survival"]["V"], e["survival"]["M"],
                 e["delta"]["M_minus_A"]["mean"], e["delta"]["M_minus_A"]["ci95"],
                 e["delta"]["M_minus_V"]["mean"], e["delta"]["M_minus_V"]["ci95"],
                 e["dose"]["M"], e["harm_M"]))
    print("anchor %d/%d | verdict %s | %.1fs" % (anchor_deaths, ANCHOR_EXPECT, verdict,
                                                 out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
