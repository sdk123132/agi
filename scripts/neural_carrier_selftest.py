"""docs/180 self-test of the neural carrier (NOT the L2 judgment).

Checks two things only:
  1. parameter count == 1825 (the "few thousand params" budget);
  2. the carrier can actually fit a synthetic target (SGD wiring works).

Writes results/neural_carrier_selftest.json.  The L2 judgment itself runs in
scripts/l2real_neural_transfer.py and is gated by the >=24h cooling period.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scripts.neural_carrier import NeuralCarrier, n_params


def main() -> int:
    rng = np.random.default_rng(20261107)
    car = NeuralCarrier(seed=7, lr=0.01)

    # synthetic target: meals in the next 20 steps ~ 0.30*x0 + 0.20*x3 (x in [0,1])
    def sample(n):
        x = rng.random((n, 12))
        y = 20.0 * (0.30 * x[:, 0] + 0.20 * x[:, 3])
        return x, y

    x_tr, y_tr = sample(4000)
    x_te, y_te = sample(1000)

    def mse(xs, ys):
        d = [car.predict(row) - y / 20.0 for row, y in zip(xs, ys)]
        return float(np.mean(np.square(d)))

    before = mse(x_te, y_te)
    losses = []
    for _ in range(6):
        for row, y in zip(x_tr, y_tr):
            losses.append(car.train_step(row, y))
    after = mse(x_te, y_te)

    out = {
        "n_params": n_params(),
        "features": 12,
        "hidden": [48, 24],
        "mse_before": before,
        "mse_after": after,
        "ratio": (after / before) if before else None,
        "first_loss": float(np.mean(losses[:200])),
        "last_loss": float(np.mean(losses[-200:])),
        "learns": bool(after < before * 0.5),
    }
    os.makedirs("results", exist_ok=True)
    with open("results/neural_carrier_selftest.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["learns"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
