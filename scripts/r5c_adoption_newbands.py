"""docs/1252: R5c two-independent-new-band formal adoption round (hard rule 3).

Five arms (base/R5c/R5b/R4a/R4x) on new bands 2260100/2261100, 160 lives each
(2 families x 80 seeds). Paired per-seed alive diff + bootstrap B=10000 percentile
95% CI. Verdict tree + stop rules frozen in docs/1252. HazardFlagAgent formal module.

Run: .venv/Scripts/python.exe scripts/r5c_adoption_newbands.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import math
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src", ROOT / "inbox"):
    sys.path.insert(0, str(p))

from viability_agi.environment import ViabilityEnv  # noqa: E402
import multitrig1039_device as D  # noqa: E402
import glm_t2_dissect_20261114 as T2D  # noqa: E402
from hazard_flag_agent import HazardFlagAgent  # noqa: E402

FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
V015 = D.V015
BANDS = (2_260_100, 2_261_100)
N_SEED = 80
B_BOOT = 10000

_OFF = dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
            v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
            v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp")
ARMS = {
    "base": dict(_OFF),
    "R5c": dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
                v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest"),
    "R5b": dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
                v8_haz_snap=True, v3_r5=True, v3_r5_mode="clamp"),
    "R4a": dict(_OFF, v8_haz_snap=True),
    "R4x": dict(_OFF, v8_chaos_rest=True),
}


def run_life(fam, seed, band, flags):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, band, D.PHASE_STRIDE))
    assert cfg0.passive_energy_cost == T2D.PASSIVE and cfg0.move_energy_cost == T2D.MOVE, fam
    assert cfg0.max_move_distance == T2D.TRUE_STRIDE
    env = ViabilityEnv(cfg0)
    agent = HazardFlagAgent(cfg0, **flags, **V015)
    agent.reset()
    obs = env.reset()
    steps = 0
    n_bites = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, band, D.PHASE_STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        sr = env.step(a)
        if a.kind.value == "forage" and float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            n_bites += 1
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    integrity_death = bool((not alive) and obs.integrity <= 0.0)
    return {"family": fam, "seed": seed, "band": band, "alive": alive,
            "steps": steps, "integrity_death": integrity_death, "n_bites": n_bites}


def replay_one(task):
    arm, fam, seed, band = task
    return arm, band, fam, seed, run_life(fam, seed, band, ARMS[arm])


def boot_ci(diffs, b=B_BOOT):
    rng = random.Random(12345)
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    means = []
    for _ in range(b):
        s = sum(diffs[rng.randrange(n)] for _ in range(n))
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * b)]
    hi = means[int(0.975 * b)]
    return (round(lo, 4), round(hi, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/r5c_adoption_newbands_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    keys = [(b, f, s) for b in BANDS for f in FAMS for s in range(N_SEED)]
    tasks = [(arm, f, s, b) for arm in ARMS for (b, f, s) in keys]
    with Pool(args.workers) as pool:
        results = pool.map(replay_one, tasks)
    mine = {arm: {} for arm in ARMS}
    for arm, band, fam, seed, life in results:
        mine[arm][(band, fam, seed)] = life

    per_band = {}
    for band in BANDS:
        bk = [kk for kk in keys if kk[0] == band]
        base = mine["base"]
        base_dead = sum(1 for kk in bk if base[kk]["alive"] == 0)
        base_z = sum(1 for kk in bk if base[kk]["integrity_death"])
        base_alive_n = sum(1 for kk in bk if base[kk]["alive"] == 1)
        arms_out = {}
        for arm in ARMS:
            dead = sum(1 for kk in bk if mine[arm][kk]["alive"] == 0)
            z = sum(1 for kk in bk if mine[arm][kk]["integrity_death"])
            rescued = sum(1 for kk in bk if base[kk]["alive"] == 0 and mine[arm][kk]["alive"] == 1)
            regressed = sum(1 for kk in bk if base[kk]["alive"] == 1 and mine[arm][kk]["alive"] == 0)
            regs_z = sum(1 for kk in bk if base[kk]["alive"] == 1 and mine[arm][kk]["alive"] == 0
                         and mine[arm][kk]["integrity_death"])
            diffs = [mine[arm][kk]["alive"] - base[kk]["alive"] for kk in bk]
            net = dead - base_dead
            ci = boot_ci(diffs) if arm != "base" else (0.0, 0.0)
            reg_rate = round(regressed / base_alive_n, 4) if base_alive_n else None
            arms_out[arm] = {"dead": dead, "net_deaths": net, "z_count": z,
                             "rescued": rescued, "regressed": regressed, "regs_z": regs_z,
                             "reg_rate": reg_rate, "alive_diff_mean": round(sum(diffs) / len(diffs), 4),
                             "ci95": ci}
        r4x_reg = arms_out["R4x"]["reg_rate"]
        # per-band verdict for R5c
        r5c = arms_out["R5c"]
        if base_alive_n == 0:
            v = "A6_device_error"
        elif r5c["reg_rate"] is not None and r4x_reg is not None and r5c["reg_rate"] > r4x_reg:
            v = "A4_chaos_regression"
        elif r5c["regs_z"] > 0:
            v = "A4_chaos_regression"
        elif r5c["z_count"] > base_z:
            v = "A5_Z_rise"
        elif r5c["net_deaths"] <= -3 and r5c["ci95"][1] < 0:
            v = "A1_band_adoptable"
        elif r5c["net_deaths"] > -3 or r5c["ci95"][1] >= 0:
            v = "A3_no_gain"
        else:
            v = "A3_no_gain"
        per_band[str(band)] = {"base_dead": base_dead, "base_z": base_z,
                               "base_alive_n": base_alive_n, "r4x_chaos_baseline": r4x_reg,
                               "arms": arms_out, "r5c_band_verdict": v}
    # cross-band verdict
    vs = [per_band[str(b)]["r5c_band_verdict"] for b in BANDS]
    if all(v == "A6_device_error" for v in vs):
        overall = "A6_device_error"
    elif any(v == "A4_chaos_regression" for v in vs):
        overall = "A4_chaos_regression"
    elif any(v == "A5_Z_rise" for v in vs):
        overall = "A5_Z_rise"
    elif all(v == "A1_band_adoptable" for v in vs):
        overall = "A1_adoptable"
    elif any(v == "A1_band_adoptable" for v in vs):
        overall = "A2_single_band_only"
    else:
        overall = "A3_no_gain"
    payload = {"bands": list(BANDS), "n_seed": N_SEED, "arms": list(ARMS),
               "b_bootstrap": B_BOOT, "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for band in BANDS:
        p = per_band[str(band)]
        r5c = p["arms"]["R5c"]; base = p["arms"]["base"]
        print(f"band {band}: base_dead={p['base_dead']} base_z={p['base_z']} "
              f"R5c dead={r5c['dead']} net={r5c['net_deaths']} Z={r5c['z_count']} "
              f"regs={r5c['regressed']} regs_z={r5c['regs_z']} ci={r5c['ci95']} "
              f"r4x_base={p['r4x_chaos_baseline']} -> {p['r5c_band_verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())