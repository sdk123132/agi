"""docs/1222: v0.16 S-protocol phase-switch zero-fire test (zero new band).

S protocol = switch to a NEW static layout each phase (steps 100/200). Within a
phase resources are static, but across phases positions change => phase-boundary
transient miss may fire the trigger. Complements docs/1219 (T protocol = fixed
single world, zero fire). Reuses consumed band 5404500 (STATIC_STRIDE 200).

Run: .venv/Scripts/python.exe scripts/v016_s_protocol_verify.py --workers 4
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
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import kb1052_device as K  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402

V015 = K.V015
BAND = K.STATIC_BAND       # 5404500 consumed
STRIDE = K.STATIC_STRIDE   # 200
TOTAL = K.TOTAL            # 300
SP = K.STEPS_PER_PHASE     # 100
FAMS = ["source", "same_density"]
N_SEED = 60


def run_life(arm, fam, seed):
    cfg = K.transfer_world(fam, K.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg)
    if arm == "v016":
        ag = K.KBTriggerAgent(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=3, **V015)
    else:
        ag = K.CuriosityAgent(cfg, **V015)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    switches = 0
    layouts = [tuple(round(r.x, 4) for r in cfg.resources)]
    trace = []
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            ph = step // SP
            K.switch_phase(env, fam, K.phase_seed(seed, ph, BAND, STRIDE))
            switches += 1
            layouts.append(tuple(round(r.x, 4) for r in env.config.resources))
            obs = env._observe()
        if not obs.alive:
            break
        a = ag.act(obs)
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        trace.append((round(obs.energy, 4), round(obs.position[0], 4),
                      round(obs.position[1], 4), a.kind.value))
        if sr.done:
            break
    ledger = getattr(ag, "_trig_ledger", [])
    fire_steps = [row.get("step") for row in ledger]
    boundary = sum(1 for s in fire_steps if s is not None and
                   (95 <= s <= 105 or 195 <= s <= 205))
    return {"arm": arm, "family": fam, "seed": seed,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4),
            "n_fire": len(ledger), "fire_steps": fire_steps,
            "boundary_fires": boundary, "switches": switches,
            "layout_changed": layouts[0] != layouts[-1],
            "trace": trace}


def worker(task):
    return run_life(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/v016_s_protocol_verify_20261114_v2.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, fam, s) for arm in ("v015", "v016") for fam in FAMS for s in range(N_SEED)]
    with Pool(args.workers) as pool:
        rows = pool.map(worker, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["arm"], r["family"], r["seed"]))
    by = {(r["arm"], r["family"], r["seed"]): r for r in rows}

    # A1: only survivors reach step 200 => switches==2; early-death lives have
    # switches<2 by design (not a device failure). Check survivors only.
    a1_bad = [r for r in rows if r["arm"] == "v016" and r["alive"] == 1 and
              (r["switches"] != 2 or not r["layout_changed"])]
    a1_pass = not a1_bad
    a2 = {fam: sum(1 for s in range(N_SEED) if by[("v015", fam, s)]["alive"] == 0)
          for fam in FAMS}
    a2_pass = all(d > 0 for d in a2.values())

    per_fam = {}
    for fam in FAMS:
        fires = sum(by[("v016", fam, s)]["n_fire"] for s in range(N_SEED))
        boundary = sum(by[("v016", fam, s)]["boundary_fires"] for s in range(N_SEED))
        equiv = 0
        mism = []
        for s in range(N_SEED):
            v15 = by[("v015", fam, s)]; v16 = by[("v016", fam, s)]
            same = all(v15[f] == v16[f] for f in ("alive", "steps", "meals", "energy_end"))
            same_trace = v15["trace"] == v16["trace"]
            if same and same_trace:
                equiv += 1
            else:
                mism.append({"seed": s, "v016_fire": v16["n_fire"],
                             "fields_same": same, "trace_same": same_trace})
        if not (a1_pass and a2_pass):
            verdict = "V4_floor"
        elif fires == 0 and equiv == N_SEED:
            verdict = "V1_s_protocol_zero_fire_no_harm"
        elif fires > 0 and boundary / fires >= 0.5:
            verdict = "V2_phase_boundary_fire"
        elif fires > 0:
            verdict = "V3_non_boundary_fire"
        else:
            verdict = "V3_zero_fire_but_drift"
        per_fam[fam] = {"v016_total_fires": fires, "boundary_fires": boundary,
                        "equiv_lives": equiv, "n_seed": N_SEED,
                        "mismatch_sample": mism[:6], "v015_deaths": a2[fam],
                        "verdict": verdict}
    overall = ("V1_s_protocol_zero_fire_no_harm"
               if all(p["verdict"] == "V1_s_protocol_zero_fire_no_harm" for p in per_fam.values())
               else "mixed_or_negative")
    payload = {"band": BAND, "stride": STRIDE, "protocol": "S (phase switch)",
               "A1_switch_and_layout_change": {"pass": a1_pass, "n_bad": len(a1_bad)},
               "A2_v015_deaths": a2, "A2_pass": a2_pass,
               "per_family": per_fam, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"A1_switch_layout={a1_pass} A2_deaths={a2}")
    for fam, p in per_fam.items():
        print(f"  {fam}: fires={p['v016_total_fires']} boundary={p['boundary_fires']} "
              f"equiv={p['equiv_lives']}/{N_SEED} -> {p['verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())