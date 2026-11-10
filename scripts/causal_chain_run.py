"""docs/714: run the biological chain framework end to end on two worlds.

Collects per-life state at fixed anchors, hands the table to the chain engine, and writes
the engine report, the append-only evidence ledger and a short markdown summary.  Nothing is
written to configs: the engine only reports which chains pass all five gates.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.causal import (MEDIATORS, ChainEngine, EvidenceLedger,
                                  LifeRecord)
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS, SEEDS = 48, 8
ANCHORS = (20, 60)
WORLDS = {"effect": ("sparse_8", 1685000), "null": ("sparse_short6", 1695000)}
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
LOW_E = 0.15


def run_life(family, seed, kw_extra):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn_d = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                  for r in cfg.resources)
    energy0 = obs.energy
    low_thr = LOW_E * cfg.max_energy
    pos, steps, meals, dist = obs.position, 0, 0, 0.0
    e_min = obs.energy
    low_steps = 0
    states: dict[int, dict[str, float]] = {}
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dist += math.hypot(npos[0] - pos[0], npos[1] - pos[1])
        pos = npos
        obs = r.observation
        steps += 1
        e_min = min(e_min, obs.energy)
        if obs.energy < low_thr:
            low_steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        if steps in ANCHORS:
            states[steps] = {"energy": round(obs.energy, 3), "e_min": round(e_min, 3),
                             "meals": float(meals), "low_e_steps": float(low_steps),
                             "cov": float(len(agent.obs_cells)), "dist": round(dist, 3)}
    alive = int(steps >= HORIZON and obs.alive)
    return {"alive": alive, "spawn_d": round(spawn_d, 3), "energy0": round(energy0, 3),
            "states": states}


def cell(args):
    tag, family, band, b, s = args
    return {"world": tag, "family": family, "block": b, "seed": s,
            "arms": {k: run_life(family, band + 100 * b + s, v) for k, v in ARMS.items()}}


def main() -> int:
    out_json = os.path.join(ROOT, "results", "causal_chain_framework_20261119.json")
    if os.path.exists(out_json):
        out_json = out_json.replace(".json", "_b.json")
    if os.path.exists(out_json):
        print("REFUSING to overwrite", out_json)
        return 2
    t0 = time.time()
    jobs = [(tag, fam, band, b, s) for tag, (fam, band) in WORLDS.items()
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    records = []
    for r in rows:
        for arm, v in r["arms"].items():
            records.append(LifeRecord(world=r["world"], family=r["family"], arm=arm,
                                      block=r["block"], seed=r["seed"], alive=v["alive"],
                                      spawn_d=v["spawn_d"], energy0=v["energy0"],
                                      states=v["states"]))

    engine = ChainEngine(arms=("base", "cand"), perm=1000)
    problems = {m.name: engine.validate(m) for m in MEDIATORS}
    report = engine.run(records, {tag: tag for tag in WORLDS})
    for tag, (fam, band) in WORLDS.items():
        report["worlds"][tag]["family"] = fam
        report["worlds"][tag]["band"] = band
    report["registry"] = "docs/714"
    report["blocks"] = BLOCKS
    report["seeds"] = SEEDS
    report["anchors"] = list(ANCHORS)
    report["horizon"] = HORIZON
    report["lives"] = len(records)
    report["chain_validation"] = problems
    report["seconds"] = round(time.time() - t0, 1)

    ledger = EvidenceLedger(os.path.join(ROOT, "results",
                                         "causal_chain_ledger_20261119.jsonl"))
    for name, ev in report["chains"].items():
        ledger.append({"registry": "docs/714", "chain": name,
                       "verdict": ev["verdict"], "break_at": ev["break_at"],
                       "A": ev["A_parent_to_child"], "B": ev["B_child_to_outcome"],
                       "C": ev["C_biological_sign"], "D": ev["D_direction"],
                       "E_specificity": {k: v for k, v in ev["E_specificity"].items()
                                         if k != "in_null_world"}})
    report["ledger"] = EvidenceLedger.verify(ledger.path)

    json.dump(report, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=str)

    for tag, w in report["worlds"].items():
        print("%-6s %-14s survival %s total %+.4f %s"
              % (tag, w["family"], w["survival"], w["total_effect"]["mean"] or 0.0,
                 w["total_effect"]["ci95"]))
    for name, ev in report["chains"].items():
        a, b = ev["A_parent_to_child"], ev["B_child_to_outcome"]
        print("%-11s A %+8.3f %-4s | B %+9.5f %-4s | C %-4s | D %-4s | E %-4s -> %s"
              % (name, a["contrast"]["mean"] or 0.0, "ok" if a["pass"] else "no",
                 b["fit"]["slope"] or 0.0, "ok" if b["pass"] else "no",
                 "ok" if ev["C_biological_sign"]["pass"] else "no",
                 "ok" if ev["D_direction"]["ok"] else "no",
                 "ok" if ev["E_specificity"]["pass"] else "no", ev["verdict"]))
    print("supported:", report["supported"] or "none", "|", report["engine_verdict"])
    print("ledger:", report["ledger"], "|", report["seconds"], "s")
    print("json", out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
