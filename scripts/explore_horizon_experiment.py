"""docs/1238: exploration enhancement (frontier_horizon_mult) on p_body, two bands.

scripts-layer, src/ read-only. Three arms (base=1.0, h15=1.5, h20=2.0) all on
v0.16 explicit config (KBTriggerAgent miss3w100|multi2 k_b=3 + V015), only
frontier_horizon_mult varies. Endpoint: alive + discovered (info-failure proxy).
New bands 6200000/6300000 (grep-verified free, avoids funnel reserve).

Run: .venv/Scripts/python.exe scripts/explore_horizon_experiment.py --band 6200000 --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402
import kb1052_device as K  # noqa: E402

_PLAN[0] = True
COND = "p_body"
# v1 found frontier_horizon_mult ineffective under harvest_first=True (V015):
# harvest_first forces front_target=None, so mult never matters. v2 isolates:
#   base = v0.16 (harvest_first=True, mult=1.0)
#   nf10 = harvest_first=False, mult=1.0 (release harvest suppression)
#   nf15 = harvest_first=False, mult=1.5 (exploration enhanced)
#   nf20 = harvest_first=False, mult=2.0
ARMS = {"base": (True, 1.0), "nf10": (False, 1.0),
        "nf15": (False, 1.5), "nf20": (False, 2.0)}


def run(task):
    arm, seed, offset = task
    cfg = perturbed_world(COND, seed + offset)
    env = ViabilityEnv(cfg)
    hf, mult = ARMS[arm]
    kw = dict(K.V015)
    kw["harvest_first"] = hf
    ag = K.KBTriggerAgent(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=3,
                          frontier_horizon_mult=mult, **kw)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    gained = 0.0
    moves = rest = forage = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        if a.kind is ActionType.MOVE:
            moves += 1
        elif a.kind is ActionType.REST:
            rest += 1
        elif a.kind is ActionType.FORAGE:
            forage += 1
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if g > 0:
            meals += 1
            gained += g
        obs = r.observation
        steps += 1
        if r.done:
            break
    return {"arm": arm, "seed": seed, "offset": offset,
            "alive": int(bool(obs.alive)), "steps": steps, "meals": meals,
            "gained": round(gained, 2), "moves": moves, "rest": rest,
            "forage": forage, "discovered": ag.discovered,
            "coverage_end": round(len(ag.obs_cells) / (GRID_N * GRID_N), 4)}


def boot_ci(deltas, n_boot=2000, seed=1238):
    if not deltas:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(deltas)
    means = sorted(sum(deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    offset = args.band
    dst = ROOT / f"results/explore_horizon_{offset}_20261114_v2.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    seeds = list(SEED_BANDS[COND])
    tasks = [(arm, s, offset) for arm in ARMS for s in seeds]
    with Pool(args.workers) as pool:
        rows = pool.map(run, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["arm"], r["seed"]))
    by = {(r["arm"], r["seed"]): r for r in rows}

    per_arm = {}
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        per_arm[arm] = {"alive": sum(r["alive"] for r in rs),
                        "mean_discovered": round(sum(r["discovered"] for r in rs) / len(rs), 3),
                        "mean_coverage": round(sum(r["coverage_end"] for r in rs) / len(rs), 4),
                        "mean_rest": round(sum(r["rest"] for r in rs) / len(rs), 2),
                        "mean_gained": round(sum(r["gained"] for r in rs) / len(rs), 2)}
    # comparisons: nf15/nf20 vs nf10 (isolate mult effect, harvest_first=False)
    # plus nf10 vs base (harvest_first release effect)
    ref_alive = per_arm["nf10"]["alive"]
    ref_disc = per_arm["nf10"]["mean_discovered"]
    comparisons = {}
    for arm in ("nf15", "nf20"):
        deltas = [by[(arm, s)]["alive"] - by[("nf10", s)]["alive"] for s in seeds]
        ci = boot_ci(deltas)
        dA = per_arm[arm]["alive"] - ref_alive
        dD = per_arm[arm]["mean_discovered"] - ref_disc
        if dA >= 4 and ci[0] > 0 and dD > 0:
            verdict = "V1_explore_effective"
        elif dA <= -4 and ci[1] < 0:
            verdict = "V2_explore_harmful"
        elif dD > 0 and abs(dA) < 4:
            verdict = "V4_discovery_up_survival_flat"
        else:
            verdict = "V3_no_difference"
        comparisons[arm + "_vs_nf10"] = {"dAlive": dA, "ci": [round(ci[0], 4), round(ci[1], 4)],
                                         "dDiscovered": round(dD, 3), "verdict": verdict}
    # nf10 vs base (harvest_first release)
    deltas_nf = [by[("nf10", s)]["alive"] - by[("base", s)]["alive"] for s in seeds]
    ci_nf = boot_ci(deltas_nf)
    comparisons["nf10_vs_base"] = {"dAlive": per_arm["nf10"]["alive"] - per_arm["base"]["alive"],
                                   "ci": [round(ci_nf[0], 4), round(ci_nf[1], 4)],
                                   "dDiscovered": round(per_arm["nf10"]["mean_discovered"] - per_arm["base"]["mean_discovered"], 3)}
    disc_vals = [per_arm[a]["mean_discovered"] for a in ARMS]
    param_effective = len(set(disc_vals)) > 1
    overall = ("V1_explore_effective"
               if any(c.get("verdict") == "V1_explore_effective" for c in comparisons.values())
               else "mixed_or_other")
    payload = {"band": offset, "cond": COND, "n_seed": len(seeds),
               "arms_hf_mult": {a: list(v) for a, v in ARMS.items()}, "per_arm": per_arm,
               "comparisons": comparisons,
               "param_effective": param_effective,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for arm in ARMS:
        p = per_arm[arm]
        print(f"{arm}(hf={ARMS[arm][0]},mult={ARMS[arm][1]}): alive={p['alive']} disc={p['mean_discovered']} "
              f"cov={p['mean_coverage']} rest={p['mean_rest']} gained={p['mean_gained']}")
    for arm, c in comparisons.items():
        print(f"  {arm}: dAlive={c['dAlive']} CI={c['ci']} dDisc={c['dDiscovered']} -> {c.get('verdict','')}")
    print(f"param_effective={param_effective} OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())