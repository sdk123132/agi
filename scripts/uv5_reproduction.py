"""docs/207 runner: uv5 main-tree reproduction judgment.

Three arms x 7 conditions x 80 paired seeds x 2 bands = 3,360 lives.

  anchor band : viability_agi.perturbations.SEED_BANDS (the registered band, same
                definition as the published v0.11 table)
  new band    : 960100 + 0..79 (docs/201 double-ledger candidate)

  uv5          -> ported viability_agi.uv5.loop_uv5 (bit-equal to the lab copy,
                  docs/206: 560/560)
  v011, uv4v2  -> lab originals via uv4/run_experiment.make_arms()
  engine       -> frozen copy bound by al26_bind (CRLF md5 814c252d...), same as AL26/AL35

Criteria (copied verbatim from AL35, docs/207 section 2):
  Q1  uv5 - uv4v2  paired bootstrap CI lower bound >= -0.1
  Q2  uv5 - v011   paired bootstrap CI lower bound > 0
Q3/Q4 (injection detection / rollback bit-equality) are stage 2, not in this file.

Cooling: refuses before 2026-11-08 11:45 unless UV5_FORCE=1.

usage:
  python scripts/uv5_reproduction.py            # refuses during cooling
  python scripts/uv5_reproduction.py --smoke    # 1 condition x 2 seeds, no judgment output
  UV5_FORCE=1 python scripts/uv5_reproduction.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

EARLIEST = datetime(2026, 11, 8, 11, 45)
CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")
NEW_BASE = 960_100
N_SEEDS = 80
ARMS = ("v011", "uv4v2", "uv5")
WORKERS = 6          # docs/207 section 1


def _worker_init() -> None:
    """Each worker must bind the frozen engine the same way the parent does."""
    from al26_bind import bind_module
    bind_module()


def _run_unit(task):
    """One (band, condition, seed) unit: run all three arms on the same world."""
    band_name, cond, seed = task
    import importlib.util
    from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life
    if "uv4_rx" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "uv4_rx", str(ROOT / "algo_lab" / "algorithms" / "uv4" / "run_experiment.py"))
        rx = importlib.util.module_from_spec(spec)
        sys.modules["uv4_rx"] = rx
        spec.loader.exec_module(rx)
    rx = sys.modules["uv4_rx"]
    gains = {a: rx.make_arms()[a] for a in ("v011", "uv4_gateoff")}
    out = {"band": band_name, "condition": cond, "seed": seed}
    out["uv5"] = int(bool(run_uv5_life(UV5LifeConfig(
        condition=cond, seed=seed, treatment="loop", injector=None,
        verify_every=100, verify_channels="CB"))["survived"]))
    for arm, key in (("v011", "v011"), ("uv4v2", "uv4_gateoff")):
        cfg = rx.perturbed_world(cond, seed)
        out[arm] = int(bool(rx.run_one(gains[key], cfg)["survived"]))
    return out


def bootstrap_ci(d: np.ndarray, n_boot: int = 20000, seed: int = 20261107) -> tuple[float, tuple[float, float]]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    return float(d.mean()), (float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975)))


def main() -> int:
    smoke = "--smoke" in sys.argv
    if not smoke and datetime.now() < EARLIEST and os.environ.get("UV5_FORCE") != "1":
        print(f"cooling: registered 2026-11-07 11:45 (docs/207), earliest execution "
              f"{EARLIEST.isoformat(sep=' ')}. Set UV5_FORCE=1 only after the cooling period.",
              flush=True)
        return 3

    from al26_bind import bind_module
    bind = bind_module()

    from viability_agi.perturbations import SEED_BANDS
    from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "uv4_rx", str(ROOT / "algo_lab" / "algorithms" / "uv4" / "run_experiment.py"))
    rx = importlib.util.module_from_spec(spec)
    sys.modules["uv4_rx"] = rx
    spec.loader.exec_module(rx)

    gains = {a: rx.make_arms()[a] for a in ("v011", "uv4_gateoff")}  # uv4_gateoff == uv4v2

    conds = ("clean",) if smoke else CONDITIONS
    n_seeds = 2 if smoke else N_SEEDS
    workers = int(os.environ.get("UV5_WORKERS", WORKERS))
    t0 = time.time()
    tasks = []
    for band_name in ("anchor", "new"):
        for cond in conds:
            base = SEED_BANDS[cond].start if band_name == "anchor" else NEW_BASE
            for i in range(n_seeds):
                tasks.append((band_name, cond, int(base) + i))

    from multiprocessing import Pool
    if workers > 1:
        with Pool(workers, initializer=_worker_init) as pool:
            rows = pool.map(_run_unit, tasks, chunksize=8)
    else:
        rows = [_run_unit(t) for t in tasks]
    for band_name in ("anchor", "new"):
        print(f"band={band_name} done rows={sum(1 for r in rows if r['band']==band_name)}", flush=True)

    arr = {k: np.array([r[k] for r in rows], dtype=float) for k in ARMS}
    out = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "smoke": smoke, "lives": len(rows), "workers": workers,
           "engine_binding": {k: bind.get(k) for k in ("bound", "frozen_crlf_md5")},
           "bands": ["anchor", "new"], "conditions": list(conds), "seeds_per_condition": n_seeds}

    per_band = {}
    for band in ("anchor", "new"):
        m = np.array([r["band"] == band for r in rows])
        if m.sum() == 0:
            continue
        per_band[band] = {}
        for arm in ARMS:
            per_band[band][arm] = float(arr[arm][m].sum())  # total score = sum of 7 condition rates
        for base in ("uv4v2", "v011"):
            # total score = sum of the 7 condition rates = 7 x mean over balanced units
            d, ci = bootstrap_ci(arr["uv5"][m] - arr[base][m])
            per_band[band][f"uv5_minus_{base}"] = {"delta": round(d * 7, 4),
                                                   "ci": [round(ci[0] * 7, 4), round(ci[1] * 7, 4)]}
    out["per_band"] = per_band

    if not smoke:
        out["verdict"] = {
            "Q1_lower_ge_minus_0.1": all(
                per_band[b]["uv5_minus_uv4v2"]["ci"][0] >= -0.1 for b in per_band),
            "Q2_lower_gt_0": all(
                per_band[b]["uv5_minus_v011"]["ci"][0] > 0 for b in per_band),
            "wall_seconds": round(time.time() - t0, 1),
        }

    out_path = ROOT / "results" / ("uv5_repro_smoke_v2_20261107.json" if smoke
                                   else "uv5_reproduction_20261107.json")
    if out_path.exists():
        print(f"REFUSING to overwrite {out_path}", file=sys.stderr)
        return 2
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out.get("verdict", per_band), ensure_ascii=False)[:600])
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
