"""docs/1279: R5c six-flag adoption finalize (rejudge 1253 + C0 + default branch).

Rejudges docs/1253 two-band data under the refined regs_Z gate (regs_z <= R4x
chaos baseline, evidence-driven by docs/1257 D1), re-verifies C0 three anchors
(defaults unchanged), and verifies the default branch (six flags off) bit-matches
v0.15. Zero new band. Adoption per D-2026-11-14-01 + hard rule 1.

Run: .venv/Scripts/python.exe scripts/r5c_adoption_finalize.py --workers 4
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
from scripts.v016_k3_adoption_verify import run_v011, band_sum, compare_perlife, EXPECT  # noqa: E402
from viability_agi.perturbations import SEED_BANDS  # noqa: E402
from curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from hazard_flag_agent import HazardFlagAgent  # noqa: E402

V015 = dict(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)
ADOPT_SRC = ROOT / "results/r5c_adoption_newbands_20261114.json"


def rejudge_1253():
    d = json.loads(ADOPT_SRC.read_text(encoding="utf-8"))
    per_band = {}
    for band, p in d["per_band"].items():
        r5c = p["arms"]["R5c"]; r4x = p["arms"]["R4x"]
        base_z = p["base_z"]
        # ci95 is alive-diff (arm-base): positive=favorable, lower bound>0 => gain robust
        gain_ok = r5c["net_deaths"] <= -3 and r5c["ci95"][0] > 0
        z_ok = r5c["z_count"] <= base_z
        regsz_ok = r5c["regs_z"] <= r4x["regs_z"]  # refined gate
        regrate_ok = (r5c["reg_rate"] is not None and r4x["reg_rate"] is not None
                      and r5c["reg_rate"] <= r4x["reg_rate"])
        if r5c["regs_z"] > r4x["regs_z"]:
            v = "A4_new_Z_channel"
        elif gain_ok and z_ok and regsz_ok and regrate_ok:
            v = "A1_band_adoptable"
        elif not gain_ok:
            v = "A3_no_gain"
        else:
            v = "A2_single_band"
        per_band[band] = {"net": r5c["net_deaths"], "ci": r5c["ci95"], "z": r5c["z_count"],
                          "base_z": base_z, "regs_z": r5c["regs_z"], "r4x_regs_z": r4x["regs_z"],
                          "reg_rate": r5c["reg_rate"], "r4x_reg_rate": r4x["reg_rate"],
                          "gain_ok": gain_ok, "z_ok": z_ok, "regsz_ok": regsz_ok,
                          "regrate_ok": regrate_ok, "verdict": v}
    return per_band


def c0_verify(workers):
    archive = json.loads((ROOT / "results/harvest_first_confirm_off0.json").read_text(encoding="utf-8"))
    seeds = {c: list(SEED_BANDS[c]) for c in CONDS}
    out = {}
    for arm in ("v014", "v015"):
        tasks = [(c, s, arm) for c in CONDS for s in seeds[c]]
        with Pool(workers) as pool:
            rows = pool.map(hf_run, tasks, chunksize=4)
        rows.sort(key=lambda r: (r["cond"], r["seed"]))
        bs = band_sum(rows)
        want, arch_arm = EXPECT[arm]
        mism = compare_perlife(rows, archive, arch_arm)
        out[arm] = {"sum": float(bs), "expected": str(want), "match": bs == want,
                    "mism": len(mism), "pass": bs == want and not mism}
    tasks = [(c, s) for c in CONDS for s in seeds[c]]
    with Pool(workers) as pool:
        rows11 = pool.map(run_v011, tasks, chunksize=4)
    bs11 = band_sum(rows11)
    want11, arch_arm11 = EXPECT["v011"]
    arch11 = {(r["cond"], r["seed"]): r["surv"] for r in archive["per_life"] if r["arm"] == arch_arm11}
    mism11 = [r for r in rows11 if r["surv"] != arch11.get((r["cond"], r["seed"]))]
    out["v011"] = {"sum": float(bs11), "expected": str(want11), "match": bs11 == want11,
                   "mism": len(mism11), "pass": bs11 == want11 and not mism11}
    return out


def default_branch_one(seed):
    cfg = perturbed_world("clean", seed)
    traces = {}
    for tag, ag in (("v015", CuriosityAgent(cfg, **V015)),
                    ("flagoff", HazardFlagAgent(cfg, **V015))):
        env = ViabilityEnv(cfg)
        ag.reset()
        obs = env.reset()
        tr = []
        for _ in range(HORIZON):
            if not obs.alive:
                break
            a = ag.act(obs)
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
            tr.append((round(obs.energy, 4), round(obs.position[0], 4),
                       round(obs.position[1], 4), a.kind.value))
        traces[tag] = (int(bool(obs.alive)), tr)
    same = traces["v015"] == traces["flagoff"]
    return {"seed": seed, "same": same}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/r5c_adoption_finalize_20261114_v2.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    rejudge = rejudge_1253()
    c0 = c0_verify(args.workers)
    c0_ok = all(c0[a]["pass"] for a in ("v011", "v014", "v015"))
    # default branch on clean band seeds (subset for speed)
    clean_seeds = list(SEED_BANDS["clean"])[:40]
    with Pool(args.workers) as pool:
        db = pool.map(default_branch_one, clean_seeds)
    db_bad = [r["seed"] for r in db if not r["same"]]
    db_ok = not db_bad
    band_vs = [p["verdict"] for p in rejudge.values()]
    if not c0_ok:
        verdict = "A5_anchor_drift"
    elif not db_ok:
        verdict = "A6_default_harm"
    elif any(v == "A4_new_Z_channel" for v in band_vs):
        verdict = "A4_new_Z_channel"
    elif all(v == "A1_band_adoptable" for v in band_vs):
        verdict = "A1_adoptable"
    elif any(v == "A1_band_adoptable" for v in band_vs):
        verdict = "A2_single_band"
    else:
        verdict = "A3_no_gain"
    payload = {"rejudge_1253": rejudge, "c0": c0, "c0_all_pass": c0_ok,
               "default_branch": {"n_seed": len(clean_seeds), "n_bad": len(db_bad),
                                  "bad_sample": db_bad[:8], "pass": db_ok},
               "verdict": verdict, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for band, p in rejudge.items():
        print("band %s: net=%s ci=%s Z=%s regs_z=%s<=%s reg_rate=%s<=%s -> %s" % (
            band, p["net"], p["ci"], p["z"], p["regs_z"], p["r4x_regs_z"],
            p["reg_rate"], p["r4x_reg_rate"], p["verdict"]))
    for a in ("v011", "v014", "v015"):
        print("C0 %s: sum=%s match=%s mism=%s" % (a, c0[a]["sum"], c0[a]["match"], c0[a]["mism"]))
    print("default_branch: n=%s bad=%s pass=%s" % (len(clean_seeds), len(db_bad), db_ok))
    print("VERDICT=%s elapsed=%ss -> %s" % (verdict, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())