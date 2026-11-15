"""docs/1211: v0.15 ratification + v0.16(K=3) adoption verification.

C0 three anchors bit-for-bit (registered band 7x80, zero new band) + static-band
zero-fire no-harm (v0.16 == v0.15 per-life, trigger ledger empty) + verdict tree.

Reuses hf_adop1022_run engine verbatim for v014/v015; v016 arm uses KBTriggerAgent
(scripts/kb1052_device.py, existing class) with the same engine loop. src/ untouched,
no default changed. Archive: results/harvest_first_confirm_off0.json.

Run: .venv/Scripts/python.exe scripts/v016_adoption_verify.py --workers 2
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import io
import json
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from scripts.hf_adop1022_run import run as hf_run, ARMS, CONDS, leg_of, LEGS  # noqa: E402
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


def run_v016(task):
    cond, seed = task
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = K.KBTriggerAgent(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=3, **V015)
    ag.reset()
    obs = env.reset()
    mv = {b: 0 for b in LEGS}
    gained = 0.0
    bites = 0
    prev_branch = "spawn"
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
        prev_branch = branch
    n_fire = len(getattr(ag, "_trig_ledger", []))
    return dict(cond=cond, seed=seed, arm="v016", surv=int(bool(obs.alive)),
                death_step=obs.step, end_energy=obs.energy,
                moves_total=sum(mv.values()), moves_harvest=mv["harvest"],
                moves_explore=mv["explore"], bites=bites, gained=gained,
                coverage_end=len(ag.obs_cells) / (GRID_N * GRID_N),
                discovered=ag.discovered,
                blocks=ag.census.get("harvest_first_block", 0),
                n_fire=n_fire)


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
            mism.append({"cond": r["cond"], "seed": r["seed"], "err": "missing_in_archive"})
            continue
        for f in FIELDS:
            rv, av = r[f], a[f]
            if isinstance(rv, float) or isinstance(av, float):
                ok = abs(float(rv) - float(av)) <= 1e-9
            else:
                ok = rv == av
            if not ok:
                mism.append({"cond": r["cond"], "seed": r["seed"], "field": f,
                             "new": rv, "archive": av})
    return mism


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    t0 = time.time()
    archive = json.loads((ROOT / "results/harvest_first_confirm_off0.json").read_text(encoding="utf-8"))
    seeds = {c: list(SEED_BANDS[c]) for c in CONDS}

    out = {}
    # v014 / v015 via reused engine
    for arm in ("v014", "v015"):
        tasks = [(c, s, arm) for c in CONDS for s in seeds[c]]
        with Pool(args.workers) as pool:
            rows = pool.map(hf_run, tasks, chunksize=4)
        rows.sort(key=lambda r: (r["cond"], r["seed"]))
        bs = band_sum(rows)
        want, arch_arm = EXPECT[arm]
        mism = compare_perlife(rows, archive, arch_arm)
        out[arm] = {"band_sum_fraction": f"{bs.numerator}/{bs.denominator}",
                    "band_sum_float": float(bs), "expected": str(want),
                    "sum_match": bs == want, "perlife_mismatch_n": len(mism),
                    "perlife_mismatch_sample": mism[:8],
                    "pass": bs == want and not mism}
        print(f"{arm}: sum={float(bs):.4f} match={bs==want} mism={len(mism)}", flush=True)

    # v011 anchor
    tasks = [(c, s) for c in CONDS for s in seeds[c]]
    with Pool(args.workers) as pool:
        rows11 = pool.map(run_v011, tasks, chunksize=4)
    rows11.sort(key=lambda r: (r["cond"], r["seed"]))
    bs11 = band_sum(rows11)
    want11, arch_arm11 = EXPECT["v011"]
    arch11 = {(r["cond"], r["seed"]): r["surv"] for r in archive["per_life"] if r["arm"] == arch_arm11}
    mism11 = [{"cond": r["cond"], "seed": r["seed"], "new": r["surv"], "archive": arch11.get((r["cond"], r["seed"]))}
              for r in rows11 if r["surv"] != arch11.get((r["cond"], r["seed"]))]
    out["v011"] = {"band_sum_float": float(bs11), "expected": str(want11),
                   "sum_match": bs11 == want11, "perlife_mismatch_n": len(mism11),
                   "pass": bs11 == want11 and not mism11}
    print(f"v011: sum={float(bs11):.4f} match={bs11==want11} mism={len(mism11)}", flush=True)

    # v016 static zero-fire no-harm
    tasks = [(c, s) for c in CONDS for s in seeds[c]]
    with Pool(args.workers) as pool:
        rows16 = pool.map(run_v016, tasks, chunksize=4)
    rows16.sort(key=lambda r: (r["cond"], r["seed"]))
    bs16 = band_sum(rows16)
    total_fire = sum(r["n_fire"] for r in rows16)
    mism16 = compare_perlife(rows16, archive, "harvest_first")
    out["v016"] = {"band_sum_float": float(bs16), "expected_v015": "77/20",
                   "sum_match_v015": bs16 == Fraction(77, 20),
                   "total_trigger_fires": total_fire,
                   "perlife_mismatch_vs_v015_n": len(mism16),
                   "perlife_mismatch_sample": mism16[:8],
                   "zero_fire": total_fire == 0,
                   "equiv_v015": bs16 == Fraction(77, 20) and not mism16,
                   "pass": bs16 == Fraction(77, 20) and not mism16 and total_fire == 0}
    print(f"v016: sum={float(bs16):.4f} fires={total_fire} mism_vs_v015={len(mism16)}", flush=True)

    # verdict tree
    c0_ok = out["v014"]["pass"] and out["v015"]["pass"] and out["v011"]["pass"]
    static_ok = out["v016"]["pass"]
    if not c0_ok:
        verdict = "A2_anchor_drift"
    elif not static_ok:
        verdict = "A3_static_harm" if (out["v016"]["total_trigger_fires"] > 0 or
                                       out["v016"]["perlife_mismatch_vs_v015_n"] > 0) else "A3_static_harm"
    else:
        verdict = "A1_adoption_holds"
    out["verdict"] = verdict
    out["c0_all_pass"] = c0_ok
    out["static_zero_fire_no_harm"] = static_ok
    out["two_qualifications"] = ["留一带脆弱(五带池去任一带CI跨0;三带D_trig稳健)",
                                 "strong禁外推(strong留出削弱+28.3pp几乎全short6;验证来源无影响仅weak)"]
    out["elapsed_s"] = round(time.time() - t0, 1)

    dst = ROOT / "results/v016_adoption_verify_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"VERDICT={verdict} c0={c0_ok} static={static_ok} elapsed={out['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())