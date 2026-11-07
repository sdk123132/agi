"""Feasibility: can uv5 lives run in a Pool and still be bit-identical to serial?

docs/207 registered 6 workers. The runner is currently serial. Before changing it,
prove that parallelism does not change a single field: same 4 (condition, seed) units,
once serially and once through a Pool whose initializer binds the frozen engine the
same way the main process does.

Fields compared: steps, survived, energy, integrity, discovered, final_digest.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from multiprocessing import Pool

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FIELDS = ("steps", "survived", "energy", "integrity", "discovered", "final_digest")
CONDITIONS = ("clean", "p_body")


def _init() -> None:
    from al26_bind import bind_module
    bind_module()


def _run(task):
    cond, seed = task
    from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life
    r = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                   injector=None, verify_every=100, verify_channels="CB"))
    return {k: r.get(k) for k in FIELDS}


def main() -> int:
    from al26_bind import bind_module
    bind_module()
    from viability_agi.perturbations import SEED_BANDS

    tasks = []
    for cond in CONDITIONS:
        base = int(SEED_BANDS[cond].start)
        tasks.extend([(cond, base + i) for i in range(2)])

    t0 = time.time()
    serial = [_run(t) for t in tasks]
    t_serial = time.time() - t0

    t1 = time.time()
    with Pool(4, initializer=_init) as pool:
        parallel = pool.map(_run, tasks)
    t_parallel = time.time() - t1

    diff = [i for i, (a, b) in enumerate(zip(serial, parallel)) if a != b]
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "what": "serial vs Pool(4) bit-equality for uv5 lives",
        "tasks": [{"condition": c, "seed": s} for c, s in tasks],
        "fields": list(FIELDS),
        "identical": len(tasks) - len(diff),
        "total": len(tasks),
        "mismatch_indices": diff,
        "serial_seconds": round(t_serial, 2),
        "parallel_seconds": round(t_parallel, 2),
        "sample": serial[:1],
        "parallel_sample": parallel[:1],
    }
    out = ROOT / "results" / "uv5_pool_feasibility_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"identical {payload['identical']}/{payload['total']}  "
          f"serial={payload['serial_seconds']}s parallel={payload['parallel_seconds']}s")
    if diff:
        print("mismatch at", diff)
        print("serial ", json.dumps(serial[diff[0]], ensure_ascii=False)[:300])
        print("parallel", json.dumps(parallel[diff[0]], ensure_ascii=False)[:300])
    print("wrote", out)
    return 0 if not diff else 1


if __name__ == "__main__":
    raise SystemExit(main())
