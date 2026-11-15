"""docs/1230: v0.16(K=3) adoption verification (hard rule 1 full battery).

C0 three anchors bit-for-bit (registered band 7x80, zero new band) + default
branch bit-for-bit (T-protocol static world v0.16 == v0.15) + verdict tree.
Reuses hf_adop1022_run engine for v014/v015/v011; v016 uses KBTriggerAgent
(existing scripts class). src/ untouched, no default changed.

Run: .venv/Scripts/python.exe scripts/v016_k3_adoption_verify.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from scripts.hf_adop1022_run import run as hf_run, CONDS  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, GRID_N, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402
import kb1052_device as K  # noqa: E402

_PLAN[0] = True
V015 = dict(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)
V011_KW = dict(plan=True)
FIELDS = ("surv", "death_step", "end_energy", "moves_total", "moves_harvest",
          "moves_explore", "bites", "gained", "coverage_end", "discovered", "blocks")
EXPECT = {"v014": (Fraction(57, 16), "v014"),
          "v015": (Fraction(77, 20), "harvest_first"),
          "v011": (Fraction(241, 80), "v011")}


def run_v016_static(task):
    """T-protocol fixed single world (clean), v0.16 vs v0.15 bit-for-bit."""
    cond, seed, arm = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    if arm == "v016":
        ag = K.KBTriggerAgent(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=3, **V015)
    else:
        ag = CuriosityAgent(cfg, **V015)
    ag.reset()
    obs = env.reset()
    trace = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        trace.append((round(obs.energy, 4), round(obs.position[0], 4),
                      round(obs.position[1], 4), a.kind.value))
    n_fire = len(getattr(ag, "_trig_ledger", []))
    return dict(cond=cond, seed=seed, arm=arm, surv=int(bool(obs.alive)),
                death_step=obs.step, n_fire=n_fire, trace=trace)


def run_v011(task):
    cond, seed = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **V011_KW)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return dict(cond=cond, seed=seed, arm="v011", surv=int(bool(obs.alive)))


def band_sum(rows):
    return sum(Fraction(sum(r["surv"] for r in rows if r["cond"] == c), 80) for c in CONDS)


def compare_perlife(rows, archive, arch_arm):
    arch_by = {(r["cond"], r["seed"]): r for r in archive["per_life"] if r["arm"] == arch_arm}
    mism = []
    for r in rows:
        a = arch_by.get((r["cond"], r["seed"]))
        if a is None:
            mism.append({"cond": r["cond"], "seed": r["seed"], "err": "missing"})
            continue
        for f in FIELDS:
            rv, av = r[f], a[f]
            ok = abs(float(rv) - float(av)) <= 1e-9 if isinstance(rv, float) or isinstance(av, float) else rv == av
            if not ok:
                mism.append({"cond": r["cond"], "seed": r["seed"], "field": f, "new": rv, "archive": av})
    return mism


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/v016_k3_adoption_verify_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    archive = json.loads((ROOT / "results/harvest_first_confirm_off0.json").read_text(encoding="utf-8"))
    seeds = {c: list(SEED_BANDS[c]) for c in CONDS}
    out = {}

    # C0a/C0b via reused engine
    for arm in ("v014", "v015"):
        tasks = [(c, s, arm) for c in CONDS for s in seeds[c]]
        with Pool(args.workers) as pool:
            rows = pool.map(hf_run, tasks, chunksize=4)
        rows.sort(key=lambda r: (r["cond"], r["seed"]))
        bs = band_sum(rows)
        want, arch_arm = EXPECT[arm]
        mism = compare_perlife(rows, archive, arch_arm)
        out[arm] = {"band_sum_float": float(bs), "expected": str(want),
                    "sum_match": bs == want, "perlife_mismatch_n": len(mism),
                    "perlife_mismatch_sample": mism[:6],
                    "pass": bs == want and not mism}
        print(f"{arm}: sum={float(bs):.4f} match={bs==want} mism={len(mism)}", flush=True)

    # C0c v011
    tasks = [(c, s) for c in CONDS for s in seeds[c]]
    with Pool(args.workers) as pool:
        rows11 = pool.map(run_v011, tasks, chunksize=4)
    bs11 = band_sum(rows11)
    want11, arch_arm11 = EXPECT["v011"]
    arch11 = {(r["cond"], r["seed"]): r["surv"] for r in archive["per_life"] if r["arm"] == arch_arm11}
    mism11 = [r for r in rows11 if r["surv"] != arch11.get((r["cond"], r["seed"]))]
    out["v011"] = {"band_sum_float": float(bs11), "expected": str(want11),
                   "sum_match": bs11 == want11, "perlife_mismatch_n": len(mism11),
                   "pass": bs11 == want11 and not mism11}
    print(f"v011: sum={float(bs11):.4f} match={bs11==want11} mism={len(mism11)}", flush=True)

    # default branch: T-protocol static (clean) v016 vs v015 bit-for-bit
    clean_seeds = seeds["clean"]
    tasks = [("clean", s, arm) for arm in ("v015", "v016") for s in clean_seeds]
    with Pool(args.workers) as pool:
        rows_static = pool.map(run_v016_static, tasks, chunksize=4)
    by = {(r["arm"], r["seed"]): r for r in rows_static}
    static_mism = []
    total_fire = 0
    for s in clean_seeds:
        v15 = by[("v015", s)]; v16 = by[("v016", s)]
        total_fire += v16["n_fire"]
        if v15["trace"] != v16["trace"] or v15["surv"] != v16["surv"]:
            static_mism.append({"seed": s, "v016_fire": v16["n_fire"]})
    out["default_branch_static"] = {"n_seed": len(clean_seeds),
                                    "v016_total_fires": total_fire,
                                    "perlife_mismatch_n": len(static_mism),
                                    "mismatch_sample": static_mism[:6],
                                    "pass": total_fire == 0 and not static_mism}
    print(f"default_branch_static: fires={total_fire} mism={len(static_mism)}", flush=True)

    # verdict tree
    c0_ok = out["v014"]["pass"] and out["v015"]["pass"] and out["v011"]["pass"]
    static_ok = out["default_branch_static"]["pass"]
    if not c0_ok:
        verdict = "A2_anchor_drift"
    elif not static_ok:
        verdict = "A3_default_branch_harm"
    else:
        verdict = "A1_adoption_holds"
    out["verdict"] = verdict
    out["c0_all_pass"] = c0_ok
    out["two_qualifications"] = ["留一带脆弱(五带池去任一带CI跨0;三带D_trig稳健)",
                                 "strong禁外推(strong留出削弱+28.3pp几乎全short6;验证来源无影响仅weak)"]
    out["adoption_scope"] = "接受T静态不伤/S相位边界有火/扰动带略降;漂移收益三带(1046)承担;K=3采纳K=1监测"
    out["elapsed_s"] = round(time.time() - t0, 1)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"VERDICT={verdict} c0={c0_ok} static={static_ok} elapsed={out['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())