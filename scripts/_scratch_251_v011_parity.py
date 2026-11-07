"""docs/251: bit-fidelity check for the V011Combo port.

The port is a byte-identical copy (md5 verified), so this check is really about
whether the two *import paths* produce the same agent. Both modules are loaded and
run on the same registered band and seeds; five fields per life are compared.

output: results/v011_port_parity_20261107.json
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")
BAND = 973_200
N = 80


def _lab_module():
    if "lab_arms" in sys.modules:
        return sys.modules["lab_arms"]
    spec = importlib.util.spec_from_file_location(
        "lab_arms", str(ROOT / "algo_lab" / "tmp" / "al23" / "al23_v011arms.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab_arms"] = mod
    spec.loader.exec_module(mod)
    return mod


def _run(cls, cfg):
    from viability_agi.environment import ViabilityEnv
    agent = cls(cfg)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(300):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"steps": steps, "survived": bool(obs.alive),
            "energy": round(float(obs.energy), 9),
            "integrity": round(float(obs.integrity), 9),
            "discovered": getattr(agent, "discovered", None)}


def one(task):
    cond, seed = task
    from viability_agi.perturbations import perturbed_world
    from viability_agi.v011.arms import V011Combo as Ported
    Lab = _lab_module().V011Combo
    cfg = perturbed_world(cond, seed)
    a = _run(Lab, cfg)
    b = _run(Ported, cfg)
    return {"condition": cond, "seed": seed,
            "lab": a, "ported": b, "identical": a == b}


def main() -> int:
    t0 = time.time()
    tasks = [(c, BAND + i) for c in CONDITIONS for i in range(N)]
    with Pool(6) as pool:
        rows = pool.map(one, tasks, chunksize=4)
    same = sum(1 for r in rows if r["identical"])
    diffs = [r for r in rows if not r["identical"]][:5]
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/251",
        "object": "V011Combo (lab algo_lab/tmp/al23/al23_v011arms.py vs src/viability_agi/v011/arms.py)",
        "bands": {"band": BAND, "conditions": list(CONDITIONS), "seeds_each": N},
        "lives": len(rows) * 2,
        "identical": same,
        "total": len(rows),
        "all_identical": same == len(rows),
        "mismatch_examples": diffs,
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "v011_port_parity_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"identical {same}/{len(rows)}  all={payload['all_identical']}  "
          f"seconds={payload['seconds']}")
    if diffs:
        print("first mismatches:", diffs)
    return 0 if payload["all_identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
