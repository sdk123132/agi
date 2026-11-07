"""Is the training label predictable from the 12 features at all?

docs/190 showed the carrier barely moves and option C drifts. Two explanations remain:
the optimiser/learning budget is too small, or the label carries almost no signal
about the features. This script separates them with a closed-form least-squares fit:

    y = meals gained over W steps / W          (what train_step regresses)
    X = the 12 features the carrier sees

An in-sample OLS R^2 is a *generous upper bound* on what any 1,825-param MLP could
reach on the same data: it is fitted on the very points it is scored on, with no
optimiser and no learning-rate. If that upper bound is near zero, no amount of
lr/capacity/update-budget tuning will make E2 measurable, and the honest move is to
change the apparatus rather than the knobs.

No hyperparameter is tuned here; OLS has none. Throwaway worlds only
(`transfer_world("source", seed)`, seeds 1..12), no registered band.

output: results/label_signal_20261107.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.perturbations import transfer_world  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.neural_carrier import NeuralCarrier  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402


class Frozen:
    """A carrier that always returns 0. With this hook most lives die at 50 steps,
    so it samples a degenerate behaviour. Kept as the `--mode frozen` probe."""

    def predict(self, x):
        return 0.0

    def train_step(self, x, y, w):
        return 0.0


class NullCarrier:
    """A real untrained carrier (seed=7, lr=0) that is never trained.
    This is behaviourally the `null` arm of the judgment, so its trajectories look
    like the ones the judgment will actually produce."""

    def __init__(self):
        self._c = NeuralCarrier(seed=7, lr=0.0)

    def predict(self, x):
        return self._c.predict(x)

    def train_step(self, x, y, w):
        return 0.0


def collect(seed: int, rows: list, mode: str) -> dict:
    box = {}
    hook = R.make_hook(Frozen() if mode == "frozen" else NullCarrier(), box)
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
        if pending is not None and t - pending[1] >= R.W:
            x, _, m0 = pending
            rows.append((x, float(meals - m0) / R.W, seed))
            pending = None
    return {"seed": seed, "steps": steps}


def main() -> int:
    mode = "null"
    if "--mode" in sys.argv:
        mode = sys.argv[sys.argv.index("--mode") + 1]
    rows: list = []
    lives = [collect(s, rows, mode) for s in range(1, 13)]
    X = np.stack([r[0] for r in rows])
    y = np.array([r[1] for r in rows], dtype=float)

    A = np.hstack([X, np.ones((len(X), 1))])
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    pred = A @ coef
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    n, p = len(y), A.shape[1]
    adj = 1.0 - (1.0 - r2) * (n - 1) / (n - p) if n > p else float("nan")

    corr = {}
    for j in range(X.shape[1]):
        col = X[:, j]
        if col.std() > 1e-12 and y.std() > 1e-12:
            corr[f"f{j}"] = float(np.corrcoef(col, y)[0, 1])
    top = sorted(corr.items(), key=lambda kv: -abs(kv[1]))[:4]

    # split-half: fit on even lives, score on odd lives (honest out-of-sample)
    seeds = np.array([r[2] for r in rows])
    tr = np.isin(seeds, [s for s in range(1, 13) if s % 2 == 0])
    te = ~tr
    if tr.sum() > p and te.sum() > 3:
        At, yt = A[tr], y[tr]
        c2, *_ = np.linalg.lstsq(At, yt, rcond=None)
        pr = A[te] @ c2
        ss_res2 = float(np.sum((y[te] - pr) ** 2))
        ss_tot2 = float(np.sum((y[te] - y[te].mean()) ** 2))
        r2_oos = 1.0 - ss_res2 / ss_tot2 if ss_tot2 > 0 else float("nan")
    else:
        r2_oos = float("nan")

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "label": "meals gained over W=20 steps, divided by W",
        "probe_mode": mode,
        "features": 12,
        "lives": lives,
        "n_samples": n,
        "y_mean": float(y.mean()),
        "y_std": float(y.std()),
        "ols": {"r2_in_sample": r2, "r2_adjusted": adj, "params": p},
        "r2_out_of_sample_even_to_odd": r2_oos,
        "top_feature_correlations": top,
        "interpretation_rule": "in-sample R2 is an optimistic upper bound for any model on these features",
        "note": "OLS has no hyperparameters to tune; throwaway worlds only, runner untouched",
    }
    out = ROOT / "results" / f"label_signal_20261107_{mode}.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
