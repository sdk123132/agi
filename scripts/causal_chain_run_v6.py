"""docs/733: the parent link is pooled across six bands with a cluster-robust error.

Six bands per world, twenty-four blocks each, bands treated as clusters so that blocks inside
one band are not counted as independent evidence.  The direction gate keeps the pooled
reference from docs/730 and the rest of the gates are unchanged.

output: results/causal_chain_framework_v6_20261119.json
        results/causal_chain_ledger_v6_20261119.jsonl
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
from viability_agi.causal.gates import cluster_robust_mean, random_effects
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BLOCKS, SEEDS = 24, 8
ANCHORS = (20, 60, 180)
BANDS = {"effect": ("sparse_8", [1875000, 1880000, 1885000, 1890000, 1895000, 1905000]),
         "null": ("sparse_short6", [1920000, 1925000, 1930000, 1935000, 1940000, 1945000])}
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
LOW_E = 0.15


def pool_from_stored() -> dict:
    path = os.path.join(ROOT, "results", "axisA_six_bands_20261119_b.json")
    d = json.load(open(path, encoding="utf-8"))
    ds, ses = [], []
    for b in d["bands"]:
        ci = b.get("ci95")
        if not ci or ci[0] is None:
            continue
        ds.append(b["mean"])
        ses.append((ci[1] - ci[0]) / (2 * 2.069))
    return random_effects(ds, ses)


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
    return {"world": tag, "family": family, "band": band, "block": b, "seed": s,
            "arms": {k: run_life(family, band + 100 * b + s, v) for k, v in ARMS.items()}}


def main() -> int:
    out_json = os.path.join(ROOT, "results", "causal_chain_framework_v6_20261119.json")
    if os.path.exists(out_json):
        out_json = out_json.replace(".json", "_b.json")
    if os.path.exists(out_json):
        print("REFUSING to overwrite", out_json)
        return 2
    pooled = pool_from_stored()
    t0 = time.time()
    jobs = [(tag, fam, band, b, s) for tag, (fam, bands) in BANDS.items()
            for band in bands for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)

    records = []
    for r in rows:
        for arm, v in r["arms"].items():
            records.append(LifeRecord(world=r["world"], family=r["family"], arm=arm,
                                      block=r["block"], seed=r["seed"], alive=v["alive"],
                                      spawn_d=v["spawn_d"], energy0=v["energy0"],
                                      states=v["states"], band=r["band"]))

    engine = ChainEngine(arms=("base", "cand"), perm=1000, pooled_effect=pooled)
    report = engine.run(records, {t: t for t in BANDS})
    for tag, (fam, bands) in BANDS.items():
        report["worlds"][tag]["family"] = fam
        report["worlds"][tag]["bands"] = bands
    # per-band survival, so a reader can see whether the pool hides a bad band
    per_band = {}
    for tag, (fam, bands) in BANDS.items():
        per_band[tag] = {}
        for band in bands:
            rs = [r for r in rows if r["world"] == tag and r["band"] == band]
            per_band[tag][band] = {
                arm: round(sum(r["arms"][arm]["alive"] for r in rs) / len(rs), 4)
                for arm in ARMS}
    report["per_band_survival"] = per_band
    report["pooled_reference"] = pooled
    report["registry"] = "docs/733"
    report["blocks"] = BLOCKS
    report["seeds"] = SEEDS
    report["lives"] = len(records)
    report["chain_validation"] = {m.name: engine.validate(m) for m in MEDIATORS}
    report["seconds"] = round(time.time() - t0, 1)

    ledger = EvidenceLedger(os.path.join(ROOT, "results",
                                         "causal_chain_ledger_v6_b_20261119.jsonl"))
    for name, ev in report["chains"].items():
        ledger.append({"registry": "docs/733", "chain": name,
                       "anchor": ev["mediator"]["anchor"], "A_mode":
                       ev["A_parent_to_child"]["contrast"].get("mode"),
                       "A": ev["A_parent_to_child"]["contrast"],
                       "verdict": ev["verdict"], "break_at": ev["break_at"]})
    report["ledger"] = EvidenceLedger.verify(ledger.path)
    json.dump(report, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=str)

    for tag, w in report["worlds"].items():
        t = w["total_effect"]
        means = [v["cand"] - v["base"] for v in per_band[tag].values()]
        print("%-6s %-14s survival %s | per-band deltas %s | total %+.4f [%+.4f,%+.4f]"
              % (tag, w["family"], w["survival"],
                 " ".join("%+.3f" % m for m in means),
                 t["mean"] or 0.0, t["ci95"][0] or 0.0, t["ci95"][1] or 0.0))
    for name, ev in report["chains"].items():
        a = ev["A_parent_to_child"]["contrast"]
        print("%-13s a%3d A %-14s %+7.3f [%+7.3f,%+7.3f] %-4s | B %-4s C %-4s D %-4s "
              "E2 %-4s F %.3f -> %s"
              % (name, ev["mediator"]["anchor"], a.get("mode", "-"), a["mean"] or 0.0,
                 a["ci95"][0] or 0.0, a["ci95"][1] or 0.0,
                 "ok" if ev["A_parent_to_child"]["pass"] else "no",
                 "ok" if ev["B_child_to_outcome"]["pass"] else "no",
                 "ok" if ev["C_biological_sign"]["pass"] else "no",
                 "ok" if ev["D_direction"]["ok"] else "no",
                 "ok" if ev["E_specificity"]["E2_quantified"]["pass"] else "no",
                 ev["F_selection"]["gap"], ev["verdict"]))
    print("supported:", report["supported"] or "none", "|", report["engine_verdict"])
    print("ledger:", report["ledger"], "|", report["seconds"], "s")
    print("json", out_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
