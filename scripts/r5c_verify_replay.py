"""docs/1242: independent verification of GLM V10 R5c flagset (adopt step 1).

Imports the GLM device (run_life) and replays base/R4b/R5c on the consumed bands
2210100/2212100 (160 lives each), then bit-compares against GLM artifacts and
independently recomputes net deaths / Z / rescues / regressions. Zero src change,
zero new band. This loop uses the FRONT 16 cores (0xFFFF), unlike GLM's back 16.

Run: .venv/Scripts/python.exe scripts/r5c_verify_replay.py --workers 4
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

import glm_v10_run_20261114 as G  # noqa: E402  (device import; no main run)

ARMS_VERIFY = ("base", "R4b", "R5c")
GLM_OUT = ROOT / "inbox" / "glm_v10_out_20261114"
SUMMARY_FIELDS = ("alive", "steps", "death", "n_moves", "n_rests", "n_forage",
                  "intake", "meals", "n_bites", "phases_intake",
                  "discovered_final", "n_drift_fires", "n_snaps", "n_rejects",
                  "n_rest_relocs")
# GLM claimed readings (from v10_r5_summary, to be independently confirmed)
CLAIM = {"base": {"dead": 85, "z": 6}, "R4b": {"dead": 47, "net": -38, "z": 2},
         "R5c": {"dead": 48, "net": -37, "z": 1, "regressed": 6}}


def replay_one(task):
    arm, fam, seed, band = task
    life = G.run_life(fam, seed, band, G.ARMS[arm])
    return arm, band, fam, seed, life


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/r5c_verify_replay_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    keys = [(b, f, s) for b in G.BANDS for f in G.FAMS for s in range(40)]
    tasks = [(arm, f, s, b) for arm in ARMS_VERIFY for (b, f, s) in keys]
    with Pool(args.workers) as pool:
        results = pool.map(replay_one, tasks)
    # group by arm
    mine = {arm: {} for arm in ARMS_VERIFY}
    for arm, band, fam, seed, life in results:
        mine[arm][(band, fam, seed)] = life

    per_arm = {}
    base_lives = mine["base"]
    base_dead = {kk for kk, l in base_lives.items() if l["alive"] == 0}
    for arm in ARMS_VERIFY:
        ref = json.loads((GLM_OUT / f"arm_{arm}_20261114.json").read_text(encoding="utf-8"))
        ref_map = {(l["band"], l["family"], l["seed"]): l for l in ref["lives"]}
        drift = []
        for kk, l in mine[arm].items():
            r = ref_map.get(kk)
            if r is None:
                drift.append({"key": list(kk), "why": ["missing_in_ref"]}); continue
            diff = [f for f in SUMMARY_FIELDS if l.get(f) != r.get(f)]
            if l.get("steps_log") != r.get("steps_log"):
                diff.append("steps_log")
            if diff:
                drift.append({"key": list(kk), "why": diff})
        dead = {kk for kk, l in mine[arm].items() if l["alive"] == 0}
        z = sum(1 for l in mine[arm].values()
                if l["alive"] == 0 and l.get("death") and l["death"].get("integrity_death"))
        rescued = len(base_dead - dead)
        regressed = len(dead - base_dead)
        regs_z = sum(1 for kk in (dead - base_dead)
                     if mine[arm][kk].get("death") and mine[arm][kk]["death"].get("integrity_death"))
        net = len(dead) - len(base_dead)
        per_arm[arm] = {
            "n_lives": len(mine[arm]), "n_drift": len(drift),
            "drift_frac": round(len(drift) / len(mine[arm]), 4),
            "drift_sample": drift[:10],
            "dead": len(dead), "net_deaths": net, "z_count": z,
            "rescued": rescued, "regressed": regressed, "regs_z": regs_z,
            "claim": CLAIM[arm],
        }
    # verdict
    total_drift = sum(p["n_drift"] for p in per_arm.values())
    total_lives = sum(p["n_lives"] for p in per_arm.values())
    drift_frac = total_drift / total_lives if total_lives else 1.0
    claim_ok = (per_arm["base"]["dead"] == 85 and per_arm["base"]["z_count"] == 6
                and per_arm["R4b"]["net_deaths"] == -38 and per_arm["R4b"]["z_count"] == 2
                and per_arm["R5c"]["net_deaths"] == -37 and per_arm["R5c"]["z_count"] == 1
                and per_arm["R5c"]["regressed"] == 6 and per_arm["R5c"]["regs_z"] == 0)
    if total_drift == 0 and claim_ok:
        verdict = "R1_verification_replicates"
    elif drift_frac <= 0.05 and per_arm["R5c"]["net_deaths"] < 0:
        verdict = "R2_partial_drift"
    else:
        verdict = "R3_verification_fails"
    payload = {"arms_verified": list(ARMS_VERIFY), "bands": list(G.BANDS),
               "per_arm": per_arm, "total_drift": total_drift,
               "total_lives": total_lives, "drift_frac": round(drift_frac, 4),
               "claim_match": claim_ok, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for arm, p in per_arm.items():
        print(f"{arm}: n_drift={p['n_drift']}/{p['n_lives']} dead={p['dead']} "
              f"net={p['net_deaths']} Z={p['z_count']} rescued={p['rescued']} "
              f"regressed={p['regressed']} regs_z={p['regs_z']} claim={p['claim']}")
    print(f"total_drift={total_drift}/{total_lives} claim_match={claim_ok} "
          f"-> {verdict} elapsed={payload['elapsed_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())