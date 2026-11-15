"""docs/1109 Stage11 headroom pre-gate for the chain->action loop (hard rule 10).

scripts-layer only (src/ and the device read-only).  Before implementing the
chain->action feedback loop (docs/1108 option A), measure whether there is ANY
survival headroom on the drift device: oracle_S (omniscient optimal) vs v015_S
(default recommended baseline).  If oracle - dflt < 5pp or the paired bootstrap
CI lower bound <= 0, no decision improvement (including chain feedback) can add
>=5pp survival -> the loop survival experiment is not worth running.  Reuses
multitrig1039_device.run_life frozen.  Verdict tree frozen docs/1109 s3.
Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import random
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1109_预注册_Stage11_链动作闭环有空间前置_oracle对默认存活差_"
                          "带2206100.md")
OUT = ROOT / "results" / "stage11_headroom_2206100_20261113.json"
BAND = 2_206_100
STRIDE = D.PHASE_STRIDE          # 600
N_SEED = 100
FAMS = D.FAMILIES                # sparse_8, sparse_short6
N_BOOT = 10000
HEADROOM_PP = 0.05


def boot_ci(diffs, n_boot=N_BOOT, seed=12345):
    """Paired percentile bootstrap CI of the mean difference."""
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot)]
    return (lo, hi)


def run_arm(fam, seed, cell):
    row = D.run_life(fam, seed, cell, band=BAND, stride=STRIDE)
    return int(row["alive"]), int(row["steps"])


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1109 on disk first"
    t0 = time.time()

    # ---- C0 device determinism (5 lives rerun bitexact) ----------------------
    c0_bad = []
    for seed in range(5):
        a1, s1 = run_arm(FAMS[0], seed, "v015_S")
        a2, s2 = run_arm(FAMS[0], seed, "v015_S")
        if (a1, s1) != (a2, s2):
            c0_bad.append(seed)
    c0_pass = not c0_bad

    # ---- two-arm paired survival ---------------------------------------------
    per_fam = {}
    all_diffs = []
    rows = []
    for fam in FAMS:
        diffs = []
        oracle_alive = dflt_alive = 0
        for seed in range(N_SEED):
            ao, so = run_arm(fam, seed, "oracle_S")
            ad, sd = run_arm(fam, seed, "v015_S")
            d = ao - ad
            diffs.append(d)
            all_diffs.append(d)
            oracle_alive += ao
            dflt_alive += ad
            rows.append({"family": fam, "seed": seed,
                         "oracle_alive": ao, "oracle_steps": so,
                         "dflt_alive": ad, "dflt_steps": sd, "diff": d})
        mean_d = sum(diffs) / len(diffs)
        lo, hi = boot_ci(diffs)
        per_fam[fam] = {"n": N_SEED,
                        "oracle_rate": oracle_alive / N_SEED,
                        "dflt_rate": dflt_alive / N_SEED,
                        "mean_diff": mean_d, "ci_lo": lo, "ci_hi": hi}

    pooled_mean = sum(all_diffs) / len(all_diffs)
    plo, phi = boot_ci(all_diffs)
    c1_pass = (pooled_mean >= HEADROOM_PP) and (plo > 0.0)

    gates = {"C0_device_determinism": {"pass": c0_pass, "bad": c0_bad},
             "C1_headroom": {"pass": c1_pass, "pooled_mean_diff": pooled_mean,
                             "pooled_ci_lo": plo, "pooled_ci_hi": phi,
                             "threshold_pp": HEADROOM_PP}}

    if not c0_pass:
        verdict = "device_nondeterministic_refuted"
    elif c1_pass:
        verdict = "stage11_headroom_confirmed"
    else:
        verdict = "stage11_no_headroom"

    payload = {"probe": "stage11_headroom", "prereg": "docs/1109",
               "verdict": verdict, "verdict_tree": "docs/1109 s3 first match frozen",
               "band": BAND, "stride": STRIDE, "n_seed": N_SEED,
               "n_boot": N_BOOT, "total_steps": D.TOTAL,
               "src_modified": False, "device_modified": False,
               "baseline_unchanged": True,
               "gates": gates, "per_family": per_fam,
               "pooled": {"n": len(all_diffs), "mean_diff": pooled_mean,
                          "ci_lo": plo, "ci_hi": phi},
               "rows": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_pass, "C1:", c1_pass)
    for fam, st in per_fam.items():
        print(f"{fam}: oracle {st['oracle_rate']:.3f} dflt {st['dflt_rate']:.3f} "
              f"diff {st['mean_diff']:+.3f} CI[{st['ci_lo']:+.3f},{st['ci_hi']:+.3f}]")
    print(f"pooled: diff {pooled_mean:+.4f} CI[{plo:+.4f},{phi:+.4f}] "
          f"(threshold {HEADROOM_PP})")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())