"""docs/1218: v0.16 true-static zero-fire retest (fixed single world, no phase switch).

Resolves the docs/1212 adoption block: the registered band is a 7-condition
perturbation mix (NOT static), so v0.16 fired there. This retest uses a truly
static world (source/same_density, resources fixed, NO switch_phase for 300 steps)
and checks v0.16 zero-fire == v0.15 per-life. Zero new band (reuses consumed
band 5400000 seeds). src/ untouched (KBTriggerAgent is an existing scripts class).

Run: .venv/Scripts/python.exe scripts/v016_true_static_verify.py --workers 2
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import io
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import kb1052_device as K  # noqa: E402  (also wraps stdout)
from viability_agi.environment import ViabilityEnv  # noqa: E402

V015 = K.V015
BAND = K.BAND          # 5400000, consumed
STRIDE = K.STRIDE
TOTAL = K.TOTAL        # 300
FAMS = ["source", "same_density"]
N_SEED = 60


def run_life(arm, fam, seed):
    cfg = K.transfer_world(fam, K.phase_seed(seed, 0, BAND, STRIDE))
    # A1 static check: snapshot resource positions (fixed world, no switch)
    res_pos0 = tuple((r.entity_id, round(r.x, 6), round(r.y, 6)) for r in cfg.resources)
    env = ViabilityEnv(cfg)
    if arm == "v016":
        ag = K.KBTriggerAgent(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=3, **V015)
    else:
        ag = K.CuriosityAgent(cfg, **V015)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    trace = []
    for step in range(TOTAL):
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
    # A1: resource positions unchanged at end (static world)
    res_pos1 = tuple((r.entity_id, round(r.x, 6), round(r.y, 6)) for r in env.config.resources)
    n_fire = len(getattr(ag, "_trig_ledger", []))
    fire_kinds = {}
    for row in getattr(ag, "_trig_ledger", []):
        fire_kinds["fire"] = fire_kinds.get("fire", 0) + 1
    return {"arm": arm, "family": fam, "seed": seed,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4),
            "n_fire": n_fire, "static_positions_unchanged": res_pos0 == res_pos1,
            "trace": trace}


def worker(task):
    arm, fam, seed = task
    return run_life(arm, fam, seed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    dst = ROOT / "results/v016_true_static_verify_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, fam, s) for arm in ("v015", "v016") for fam in FAMS for s in range(N_SEED)]
    with Pool(args.workers) as pool:
        rows = pool.map(worker, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["arm"], r["family"], r["seed"]))

    by = {(r["arm"], r["family"], r["seed"]): r for r in rows}
    # A1 static gate
    a1_bad = [r for r in rows if not r["static_positions_unchanged"]]
    a1_pass = not a1_bad
    # A2 non-saturation: v015 has deaths per family
    a2 = {}
    for fam in FAMS:
        deaths = sum(1 for s in range(N_SEED) if by[("v015", fam, s)]["alive"] == 0)
        a2[fam] = deaths
    a2_pass = all(d > 0 for d in a2.values())

    per_fam = {}
    for fam in FAMS:
        fires = sum(by[("v016", fam, s)]["n_fire"] for s in range(N_SEED))
        equiv = 0
        mism = []
        for s in range(N_SEED):
            v15 = by[("v015", fam, s)]; v16 = by[("v016", fam, s)]
            same = all(v15[f] == v16[f] for f in ("alive", "steps", "meals", "energy_end"))
            same_trace = v15["trace"] == v16["trace"]
            if same and same_trace:
                equiv += 1
            else:
                mism.append({"seed": s, "fields_same": same, "trace_same": same_trace,
                             "v015_alive": v15["alive"], "v016_alive": v16["alive"],
                             "v016_fire": v16["n_fire"]})
        if not (a1_pass and a2_pass):
            verdict = "V4_floor"
        elif fires > 0:
            verdict = "V2_true_static_has_fire"
        elif equiv < N_SEED:
            verdict = "V3_zero_fire_but_drift"
        else:
            verdict = "V1_true_static_zero_fire_no_harm"
        per_fam[fam] = {"v016_total_fires": fires, "equiv_lives": equiv,
                        "n_seed": N_SEED, "mismatch_sample": mism[:6],
                        "v015_deaths": a2[fam], "verdict": verdict}

    overall = ("V1_true_static_zero_fire_no_harm"
               if all(p["verdict"] == "V1_true_static_zero_fire_no_harm" for p in per_fam.values())
               else "mixed_or_negative")
    payload = {"band": BAND, "n_seed": N_SEED, "families": FAMS,
               "A1_static_positions_unchanged": {"pass": a1_pass, "n_bad": len(a1_bad)},
               "A2_v015_deaths": a2, "A2_pass": a2_pass,
               "per_family": per_fam, "overall_verdict": overall,
               "adoption_note": "本轮只验静态零火，不执行采纳；扰动带伤带(1212 -0.0625)须事前口径决定+两限定",
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"A1_static={a1_pass} A2_deaths={a2} A2_pass={a2_pass}")
    for fam, p in per_fam.items():
        print(f"  {fam}: fires={p['v016_total_fires']} equiv={p['equiv_lives']}/{N_SEED} -> {p['verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())