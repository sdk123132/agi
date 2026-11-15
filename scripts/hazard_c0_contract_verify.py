"""docs/1250: C0 three-anchor reproduction + contract summary (adopt hard-rule-1 prereq).

Reuses v016_k3_adoption_verify C0 engine (hf_run / run_v011 / band_sum /
compare_perlife). Verifies v014/v015/v011 anchors bit-for-bit against the frozen
archive (curiosity_exploration.py defaults unchanged => anchors must still hold,
also validates post-reboot environment determinism). Contract tests run separately
via pytest (tests/test_hazard_flag_contract.py); this script records their result.

Run: .venv/Scripts/python.exe scripts/hazard_c0_contract_verify.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import subprocess
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from scripts.hf_adop1022_run import run as hf_run, CONDS  # noqa: E402
from scripts.v016_k3_adoption_verify import (  # noqa: E402
    run_v011, band_sum, compare_perlife, EXPECT, FIELDS)
from viability_agi.perturbations import SEED_BANDS  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/hazard_c0_contract_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    archive = json.loads((ROOT / "results/harvest_first_confirm_off0.json").read_text(encoding="utf-8"))
    seeds = {c: list(SEED_BANDS[c]) for c in CONDS}
    out = {}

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

    # contract tests via pytest
    cp = subprocess.run([sys.executable, "-m", "pytest",
                         "tests/test_hazard_flag_contract.py", "-q"],
                        cwd=str(ROOT), capture_output=True, text=True)
    contract_pass = cp.returncode == 0
    out["contract_tests"] = {"pass": contract_pass, "returncode": cp.returncode,
                             "tail": cp.stdout.strip().splitlines()[-3:]}
    print(f"contract_tests: pass={contract_pass} rc={cp.returncode}", flush=True)

    c0_ok = out["v014"]["pass"] and out["v015"]["pass"] and out["v011"]["pass"]
    if not c0_ok:
        verdict = "C2_c0_drift"
    elif not contract_pass:
        verdict = "C3_contract_fail"
    else:
        verdict = "C1_c0_and_contract_pass"
    out["verdict"] = verdict
    out["c0_all_pass"] = c0_ok
    out["elapsed_s"] = round(time.time() - t0, 1)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"VERDICT={verdict} c0={c0_ok} contract={contract_pass} elapsed={out['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())