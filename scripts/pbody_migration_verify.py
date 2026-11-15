"""docs/1260: cross-implementation p_body migration verification.

Replays base/R5c on p_body 800 official seeds with the FORMAL HazardFlagAgent in
plain config (certify_constraint=False => pure CuriosityAgent path) + V015_PLAIN.
base G0 vs official product rows; R5c aggregate vs GLM migration_pbody_v10.

Run: .venv/Scripts/python.exe scripts/pbody_migration_verify.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src", ROOT / "inbox"):
    sys.path.insert(0, str(p))

from curiosity_exploration import CuriosityAgent, HORIZON, GRID_N  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from hazard_flag_agent import HazardFlagAgent  # noqa: E402
from glm_v8_migrate_20261114 import band_of, product_row, FIELDS, leg_of  # noqa: E402

V015_PLAIN = dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                  sweep_cutoff=0.95, deep_sweep=False, harvest_first=True)
_OFF = dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
            v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
            v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp")
ARMS = {"base": dict(_OFF),
        "R5c": dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
                    v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest")}
ALL_SEEDS = list(range(900, 980)) + list(range(3700900, 3700980)) + \
    list(range(3800900, 3800980)) + list(range(4300700, 4300780)) + \
    list(range(4400900, 4401140)) + list(range(5000900, 5001140))
BANDS = ("confirm0", "confirm3700000", "confirm3800000", "enum1026_s2",
         "ds1030_4400000", "ds1030_5000000")
GLM_CLAIM = {"dead": 443, "base_dead": 533, "net": -90,
             "band_net": {"confirm0": -9, "confirm3700000": -8, "confirm3800000": -5,
                          "enum1026_s2": -16, "ds1030_4400000": -30, "ds1030_5000000": -22}}


def run_one(seed, flags):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = HazardFlagAgent(cfg, certify_constraint=False, **flags, **V015_PLAIN)
    ag.reset()
    obs = env.reset()
    mv = {b: 0 for b in ("harvest", "explore", "other", "spawn")}
    gained = 0.0
    bites = 0
    for t in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        branch = (ag.last_focus or {}).get("branch", "?")
        if a.kind is ActionType.MOVE:
            mv[leg_of(branch)] += 1
        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if g > 0:
            bites += 1
            gained += g
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return dict(band=band_of(seed), seed=seed, surv=int(bool(obs.alive)),
                death_step=obs.step, end_energy=obs.energy,
                moves_total=sum(mv.values()), moves_harvest=mv["harvest"],
                moves_explore=mv["explore"], bites=bites, gained=gained,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                discovered=ag.discovered, blocks=ag.census.get("harvest_first_block", 0),
                integrity_death=bool(obs.integrity <= 0.0),
                n_hzs_snaps=len(ag.v8_hzs_snaps), n_r5_fires=len(ag.v3_r5_fires))


def replay_one(task):
    arm, seed = task
    return arm, seed, run_one(seed, ARMS[arm])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/pbody_migration_verify_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, s) for arm in ARMS for s in ALL_SEEDS]
    with Pool(args.workers) as pool:
        results = pool.map(replay_one, tasks)
    mine = {arm: {} for arm in ARMS}
    for arm, seed, rec in results:
        mine[arm][seed] = rec
    # base G0 vs official product rows
    g0_bad = []
    for s in ALL_SEEDS:
        row = product_row(s)
        rec = mine["base"][s]
        bad = []
        for f in FIELDS:
            a, b = rec[f], row[f]
            if isinstance(a, float) or isinstance(b, float):
                if abs(float(a) - float(b)) > 1e-9:
                    bad.append(f)
            elif a != b:
                bad.append(f)
        if bad:
            g0_bad.append({"seed": s, "bad": bad})
    g0_pass = not g0_bad
    # R5c aggregate
    base = mine["base"]; r5c = mine["R5c"]
    bdead = {s for s in ALL_SEEDS if base[s]["surv"] == 0}
    dead = {s for s in ALL_SEEDS if r5c[s]["surv"] == 0}
    net = len(dead) - len(bdead)
    per_band = {}
    for band in BANDS:
        ss = [s for s in ALL_SEEDS if band_of(s) == band]
        bd = sum(1 for s in ss if base[s]["surv"] == 0)
        ad = sum(1 for s in ss if r5c[s]["surv"] == 0)
        per_band[band] = {"n": len(ss), "base_dead": bd, "arm_dead": ad, "net": ad - bd}
    n_hz_snap = sum(r5c[s]["n_hzs_snaps"] for s in ALL_SEEDS)
    n_fires = sum(r5c[s]["n_r5_fires"] for s in ALL_SEEDS)
    agg_match = (len(dead) == GLM_CLAIM["dead"] and len(bdead) == GLM_CLAIM["base_dead"]
                 and net == GLM_CLAIM["net"]
                 and all(per_band[b]["net"] == GLM_CLAIM["band_net"][b] for b in BANDS))
    all_neg = all(per_band[b]["net"] < 0 for b in BANDS)
    if not g0_pass:
        verdict = "M3_g0_fail"
    elif agg_match and all_neg:
        verdict = "M1_migration_replicates"
    else:
        verdict = "M2_partial_drift"
    payload = {"n_seeds": len(ALL_SEEDS), "g0_pass": g0_pass, "g0_n_bad": len(g0_bad),
               "g0_bad_sample": g0_bad[:8],
               "r5c": {"dead": len(dead), "base_dead": len(bdead), "net": net,
                       "n_hzs_snaps": n_hz_snap, "n_r5_fires": n_fires},
               "per_band": per_band, "glm_claim": GLM_CLAIM,
               "aggregate_match": agg_match, "all_bands_negative": all_neg,
               "verdict": verdict, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("G0 base vs official: pass=%s n_bad=%s" % (g0_pass, len(g0_bad)))
    print("R5c: dead=%s base_dead=%s net=%s hz_snap=%s fires=%s" % (
        len(dead), len(bdead), net, n_hz_snap, n_fires))
    for band, pb in per_band.items():
        print("  %s: base_dead=%s arm_dead=%s net=%s (glm %s)" % (
            band, pb["base_dead"], pb["arm_dead"], pb["net"], GLM_CLAIM["band_net"][band]))
    print("agg_match=%s all_neg=%s -> %s elapsed=%ss" % (agg_match, all_neg, verdict, payload["elapsed_s"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())