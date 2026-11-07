"""docs/221: split the uv5 advantage into the self-model part and the hard-coded
verification gate part.

uv5's agent is UV4Agent(**UV4V2_KWARGS), i.e. exactly the uv4v2 arm's agent, so the
only difference between the two is whether the verification loop runs. That makes a
gate-on/gate-off ablation clean: uv5_nogate (verify_every=None) vs uv5_gate (100).

4 arms x 7 conditions x 80 seeds x band 960100-960179 = 2,240 lives.

output: results/uv5_ablate_gate_20261107.json
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")
NEW_BASE = 960_100
N_SEEDS = 80
WORKERS = 6
EXPECT = {"v011": 243, "uv4v2": 275, "uv5_gate": 319}     # docs/214 new band


def _rx():
    if "uv4_rx" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "uv4_rx", str(ROOT / "algo_lab" / "algorithms" / "uv4" / "run_experiment.py"))
        rx = importlib.util.module_from_spec(spec)
        sys.modules["uv4_rx"] = rx
        spec.loader.exec_module(rx)
    return sys.modules["uv4_rx"]


def one_unit(task):
    cond, seed = task
    from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life
    rx = _rx()
    out = {"condition": cond, "seed": seed}
    gate = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                      injector=None, verify_every=100,
                                      verify_channels="CB"))
    nogate = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                        injector=None, verify_every=None))
    out["uv5_gate"] = int(bool(gate["survived"]))
    out["uv5_nogate"] = int(bool(nogate["survived"]))
    for k in ("steps", "energy", "integrity", "discovered"):
        out[f"gate_{k}"] = gate.get(k)
        out[f"nogate_{k}"] = nogate.get(k)
    arms = rx.make_arms()
    cfg = rx.perturbed_world(cond, seed)
    for name, key in (("v011", "v011"), ("uv4v2", "uv4_gateoff")):
        r = rx.run_one(arms[key], cfg)
        out[name] = int(bool(r["survived"]))
        for k in ("steps", "energy", "integrity", "discovered"):
            out[f"{name}_{k}"] = r.get(k)
    return out


def boot(d: np.ndarray, n: int = 20000, seed: int = 20261107):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    means = d[idx].mean(axis=1)
    return float(d.mean()), (float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975)))


def main() -> int:
    from al26_bind import bind_module
    bind = bind_module()

    t0 = time.time()
    tasks = [(c, NEW_BASE + i) for c in CONDITIONS for i in range(N_SEEDS)]
    with Pool(WORKERS) as pool:
        rows = pool.map(one_unit, tasks, chunksize=4)

    # serial cross-check on two units (Pool vs serial)
    serial = [one_unit(t) for t in tasks[:2]]
    pool_ok = all(serial[i] == rows[i] for i in range(2))

    cols = ("v011", "uv4v2", "uv5_gate", "uv5_nogate")
    counts = {c: int(sum(r[c] for r in rows)) for c in cols}
    means = {c: counts[c] / len(rows) for c in cols}

    gaps = {}
    for a, b, tag in (("uv5_gate", "v011", "total_gate_vs_v011"),
                      ("uv5_gate", "uv5_nogate", "gate_effect"),
                      ("uv5_nogate", "v011", "selfmodel_effect"),
                      ("uv5_gate", "uv4v2", "uv5_vs_uv4v2"),
                      ("uv5_nogate", "uv4v2", "nogate_vs_uv4v2")):
        d = np.array([r[a] - r[b] for r in rows], dtype=float)
        m, ci = boot(d)
        gaps[tag] = {"mean": m, "ci": list(ci), "n": len(d)}

    # A3: outcome-level identity of uv5_nogate vs uv4v2 (five-tuple)
    mism = [r for r in rows
            if any(r[f"nogate_{k}"] != r[f"uv4v2_{k}"]
                   for k in ("steps", "energy", "integrity", "discovered"))]
    a3 = {"identical": len(rows) - len(mism), "total": len(rows),
          "mismatch_examples": [{"condition": m_["condition"], "seed": m_["seed"]}
                                for m_ in mism[:5]]}

    r1 = {k: {"observed": counts[k], "expected": v, "match": counts[k] == v}
          for k, v in EXPECT.items()}

    dg = gaps["gate_effect"]["mean"]
    ds = gaps["selfmodel_effect"]["mean"]
    dt = gaps["total_gate_vs_v011"]["mean"]
    share_gate = (dg / dt) if dt else None
    share_self = (ds / dt) if dt else None
    if share_gate is None:
        verdict = "total is zero; shares undefined"
    elif share_gate >= 0.5:
        verdict = "majority of the advantage comes from the hard-coded gate"
    elif share_self is not None and share_self >= 0.5:
        verdict = "majority of the advantage comes from the self-model part"
    else:
        verdict = "cannot be split at the 50% line"

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/221",
        "engine_binding": {k: bind.get(k) for k in ("bound", "frozen_crlf_md5")},
        "design": {"band": [NEW_BASE, NEW_BASE + N_SEEDS - 1],
                   "conditions": list(CONDITIONS), "seeds_each": N_SEEDS,
                   "units": len(rows), "arms": list(cols), "lives": len(rows) * 4,
                   "workers": WORKERS,
                   "arms_def": {"v011": "CuriosityAgent(plan=True)",
                                "uv4v2": "UV4Agent(probe_anchor='estimate') gate off",
                                "uv5_gate": "UV4Agent(uv4v2 kwargs) + verify_every=100",
                                "uv5_nogate": "UV4Agent(uv4v2 kwargs) + verify_every=None"}},
        "R1_reproduction": r1,
        "counts": counts, "means": means,
        "gaps": gaps,
        "A3_identity_uv5nolate_vs_uv4v2": a3,
        "shares": {"gate": share_gate, "selfmodel": share_self, "total": dt},
        "verdict": verdict,
        "pool_serial_parity_2units": pool_ok,
        "rows": rows,
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "uv5_ablate_gate_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("counts", counts, "expect", {k: v for k, v in EXPECT.items()})
    print("R1 all match:", all(v["match"] for v in r1.values()))
    for tag in ("total_gate_vs_v011", "gate_effect", "selfmodel_effect",
                "uv5_vs_uv4v2", "nogate_vs_uv4v2"):
        g = gaps[tag]
        print(f"  {tag:22s} {g['mean']:+.4f}  CI[{g['ci'][0]:+.4f},{g['ci'][1]:+.4f}]")
    print("A3 identity", a3["identical"], "/", a3["total"])
    print("shares gate/self/total", share_gate, share_self, dt)
    print("verdict:", verdict)
    print("pool==serial(2):", pool_ok, " seconds", payload["seconds"], "->", out)
    return 0 if all(v["match"] for v in r1.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
