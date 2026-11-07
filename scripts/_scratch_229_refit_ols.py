"""docs/229: refit the linear solution that docs/227 wants to freeze, and persist it.

Three fixes over docs/191:
  - the label uses W=20 explicitly (the module's R.W is now 5 after docs/193)
  - f12 is dropped (it is a constant, so the old 13-column design had rank 12 and
    the individual coefficients were not identifiable)
  - the coefficient vector is written out with an md5, so there is something to pin

Criteria (docs/229 section 3): n=75, in-sample R2 within 0.02 of 0.7823,
out-of-sample R2 within 0.02 of 0.7081.

output: results/ols_frozen_20261107.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "scripts", "src"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

W_LABEL = 20
SEEDS = list(range(1, 13))
EXPECT_N = 75
EXPECT_R2_IN = 0.7823
EXPECT_R2_OUT = 0.7081
TOL = 0.02


def main() -> int:
    from viability_agi.perturbations import transfer_world
    from viability_agi.environment import ViabilityEnv
    from scripts.curiosity_exploration import CuriosityAgent
    from scripts.neural_carrier import NeuralCarrier
    import l2real_neural_transfer as R

    class NullCarrier:
        def __init__(self):
            self._c = NeuralCarrier(seed=7, lr=0.0)

        def predict(self, x):
            return self._c.predict(x)

        def train_step(self, x, y, w):
            return 0.0

    rows = []
    lives = []
    for seed in SEEDS:
        box = {}
        hook = R.make_hook(NullCarrier(), box)
        cfg = transfer_world("source", seed)
        agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                               mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
        agent.reset()
        env = ViabilityEnv(cfg)
        obs = env.reset()
        pending = None
        steps = 0
        for t in range(R.HORIZON):
            if not obs.alive:
                break
            a = agent.act(obs)
            r = env.step(a)
            agent.learn_step(a, r.info, r.observation)
            obs = r.observation
            steps += 1
            meals = agent.census.get("forage", 0)
            if box.pop("hit", False) and pending is None:
                pending = (box["x"].copy(), t, meals)
            if pending is not None and t - pending[1] >= W_LABEL:
                x, _, m0 = pending
                rows.append((x, float(meals - m0) / W_LABEL, seed))
                pending = None
        lives.append({"seed": seed, "steps": steps})

    X_full = np.stack([r[0] for r in rows])
    y = np.array([r[1] for r in rows], dtype=float)
    X = X_full[:, :11]                      # drop f12 (constant) - docs/229 section 4
    A = np.hstack([X, np.ones((len(X), 1))])
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)

    pred = A @ coef
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2_in = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")

    seeds = np.array([r[2] for r in rows])
    tr = np.isin(seeds, [s for s in SEEDS if s % 2 == 0])
    te = ~tr
    c2, *_ = np.linalg.lstsq(A[tr], y[tr], rcond=None)
    pr = A[te] @ c2
    ssr2 = float(np.sum((y[te] - pr) ** 2))
    sst2 = float(np.sum((y[te] - y[te].mean()) ** 2))
    r2_out = 1.0 - ssr2 / sst2 if sst2 > 0 else float("nan")

    coef_list = [float(c) for c in coef]
    blob = json.dumps([round(c, 12) for c in coef_list]).encode()
    coef_md5 = hashlib.md5(blob).hexdigest()

    # the dropped f12 column must be genuinely constant, else the fix is wrong
    f12_std = float(X_full[:, 11].std()) if X_full.shape[1] > 11 else float("nan")

    checks = {
        "n_samples": {"observed": len(rows), "expected": EXPECT_N,
                      "pass": len(rows) == EXPECT_N},
        "r2_in_sample": {"observed": r2_in, "expected": EXPECT_R2_IN,
                         "delta": r2_in - EXPECT_R2_IN,
                         "pass": abs(r2_in - EXPECT_R2_IN) <= TOL},
        "r2_out_of_sample": {"observed": r2_out, "expected": EXPECT_R2_OUT,
                             "delta": r2_out - EXPECT_R2_OUT,
                             "pass": abs(r2_out - EXPECT_R2_OUT) <= TOL},
        "f12_is_constant": {"std": f12_std, "pass": abs(f12_std) < 1e-12},
    }
    passed = all(v["pass"] for v in checks.values())

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/229",
        "purpose": "produce a pinnable linear solution for the docs/227 interface probe",
        "design": {
            "worlds": "transfer_world('source', seeds 1..12)",
            "carrier": "NullCarrier (NeuralCarrier seed=7, lr=0, never trained)",
            "label": f"meals gained over W steps / W, W={W_LABEL} (hard-coded)",
            "features_used": "features()[:11] (f12 dropped) + intercept",
            "n_params": 12,
            "solver": "np.linalg.lstsq, rcond=None",
            "lives": lives,
        },
        "coef_slopes": coef_list[:11],
        "coef_intercept": coef_list[11],
        "coef_vector": coef_list,
        "coef_md5": coef_md5,
        "r2_in_sample": r2_in,
        "r2_out_of_sample": r2_out,
        "checks": checks,
        "verdict": "OK" if passed else "DRIFT",
        "lives_run": len(lives),
    }
    out = ROOT / "results" / "ols_frozen_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("lives", len(lives), "samples", len(rows))
    print(f"r2_in {r2_in:.4f} (exp {EXPECT_R2_IN})  r2_out {r2_out:.4f} (exp {EXPECT_R2_OUT})")
    print("f12 std", f12_std, "coef_md5", coef_md5)
    for k, v in checks.items():
        print(f"  {k:18s} pass={v['pass']}")
    print("verdict:", payload["verdict"])
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
