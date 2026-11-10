"""docs/730: the direction gate borrows its sign from a pooled estimate across bands.

The six stored bands on sparse_8 vary from +0.005 to +0.141, so a single band's sign is a coin
flip.  This runner pools the five bands that carry an interval with a DerSimonian-Laird random
effects model, hands that to the engine, and reports the three-way direction verdict.

output: results/causal_chain_framework_v5_20261119.json
        results/causal_chain_ledger_v5_20261119.jsonl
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
from viability_agi.causal import MEDIATORS, ChainEngine, EvidenceLedger, LifeRecord
from viability_agi.causal.gates import random_effects
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS, SEEDS = 48, 8
ANCHORS = (20, 60, 180)
WORLDS = {"effect": ("sparse_8", 1855000), "null": ("sparse_short6", 1865000)}
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
LOW_E = 0.15
SIX = os.path.join(ROOT, "results", "axisA_six_bands_20261119_b.json")


def pool_from_stored() -> dict:
    d = json.load(open(SIX, encoding="utf-8"))
    ds, ses, used, dropped = [], [], [], []
    for b in d["bands"]:
        ci = b.get("ci95")
        if not ci or ci[0] is None:
            dropped.append(b["band"])
            continue
        ds.append(b["mean"])
        ses.append((ci[1] - ci[0]) / (2 * 2.069))
        used.append(b["band"])
    ro = random_effects(ds, ses)
    ro["bands_used"] = used
    ro["bands_dropped_no_interval"] = dropped
    return ro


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
    e_min, low_steps, turning = obs.energy, 0, 0
    last_vec = None
    states = {}
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dx, dy = npos[0] - pos[0], npos[1] - pos[1]
        seg = math.hypot(dx, dy)
        dist += seg
        if seg > 1e-9:
            if last_vec is not None and (dx * last_vec[0] + dy * last_vec[1]) < 0:
                turning += 1
            last_vec = (dx, dy)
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
                             "cov": float(len(agent.obs_cells)), "dist": round(dist, 3),
                             "turning": float(turning)}
    return {"alive": int(steps >= HORIZON and obs.alive), "spawn_d": round(spawn_d, 3),
            "energy0": round(energy0, 3), "states": states}


def cell(args):
    tag, family, band, b, s = args
    return {"world": tag, "family": family, "block": b, "seed": s,
            "arms": {k: run_life(family, band + 100 * b + s, v) for k, v in ARMS.items()}}


def main() -> int:
    out_json = os.path.join(ROOT, "results", "causal_chain_framework_v5_20261119.json")
    if os.path.exists(out_json):
        print("REFUSING to overwrite", out_json)
        return 2
    pooled = pool_from_stored()
    print("pooled over %d bands: %s" % (pooled["k"], pooled["ci95"]))
    print("  tau %.4f | dropped (no interval): %s"
          % (pooled["tau"], pooled["bands_dropped_no_interval"] or "none"))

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

    engine = ChainEngine(arms=("base", "cand"), perm=1000, pooled_effect=pooled)
    report = engine.run(records, {t: t for t in WORLDS})
    for tag, (fam, band) in WORLDS.items():
        report["worlds"][tag]["family"] = fam
        report["worlds"][tag]["band"] = band
    report["pooled_reference"] = pooled
    report["registry"] = "docs/730"
    report["blocks"] = BLOCKS
    report["seeds"] = SEEDS
    report["lives"] = len(records)
    report["chain_validation"] = {m.name: engine.validate(m) for m in MEDIATORS}
    report["seconds"] = round(time.time() - t0, 1)

    ledger = EvidenceLedger(os.path.join(ROOT, "results",
                                         "causal_chain_ledger_v5_20261119.jsonl"))
    for name, ev in report["chains"].items():
        ledger.append({"registry": "docs/730", "chain": name, "anchor": ev["mediator"]["anchor"],
                       "verdict": ev["verdict"], "D_mode": ev["D_mode"],
                       "break_at": ev["break_at"], "D": ev["D_direction"]})
    report["ledger"] = EvidenceLedger.verify(ledger.path)
    json.dump(report, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=str)

    for tag, w in report["worlds"].items():
        t = w["total_effect"]
        print("%-6s %-14s survival %s total %+.4f [%+.4f,%+.4f]"
              % (tag, w["family"], w["survival"], t["mean"] or 0.0,
                 t["ci95"][0] or 0.0, t["ci95"][1] or 0.0))
    for name, ev in report["chains"].items():
        print("%-13s A %-4s B %-4s C %-4s D %-22s E2 %-4s F %.3f -> %s"
              % (name,
                 "ok" if ev["A_parent_to_child"]["pass"] else "no",
                 "ok" if ev["B_child_to_outcome"]["pass"] else "no",
                 "ok" if ev["C_biological_sign"]["pass"] else "no",
                 ev["D_mode"], "ok" if ev["E_specificity"]["E2_quantified"]["pass"] else "no",
                 ev["F_selection"]["gap"], ev["verdict"]))
    print("supported:", report["supported"] or "none", "|", report["engine_verdict"])
    print("ledger:", report["ledger"], "|", report["seconds"], "s")
    print("json", out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
