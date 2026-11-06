"""docs/180: the minimal learnable carrier (neural stack, CPU, numpy only).

A tiny MLP that replaces ONE hand-written decision component of CuriosityAgent:
the frontier-value term `new_cells * rho_hat * meal`.  Everything else in the
agent (chain harvest, reflexes, recording) stays untouched, so any measured
advantage has to come from this carrier -- that is the L2 requirement that the
advantage "cannot be explained by hand-written priors".

Parameter budget: 12 -> 48 -> 24 -> 1 = 1825 parameters (n_params()).
Training: online SGD on the realised "meals gained within the next W steps"
after a frontier pursuit.  No autograd, no external deps.
"""
from __future__ import annotations

import numpy as np

FEATURES = 12
HIDDEN = (48, 24)
PARAM_COUNT = FEATURES * HIDDEN[0] + HIDDEN[0] \
    + HIDDEN[0] * HIDDEN[1] + HIDDEN[1] + HIDDEN[1] + 1


def n_params() -> int:
    return PARAM_COUNT


def _unpack(theta: np.ndarray):
    i = 0
    w1 = theta[i:i + FEATURES * HIDDEN[0]].reshape(HIDDEN[0], FEATURES); i += w1.size
    b1 = theta[i:i + HIDDEN[0]]; i += HIDDEN[0]
    w2 = theta[i:i + HIDDEN[0] * HIDDEN[1]].reshape(HIDDEN[1], HIDDEN[0]); i += w2.size
    b2 = theta[i:i + HIDDEN[1]]; i += HIDDEN[1]
    w3 = theta[i:i + HIDDEN[1]]; i += HIDDEN[1]
    b3 = theta[i:i + 1]
    return w1, b1, w2, b2, w3, b3


def init_weights(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    w1, b1, w2, b2, w3, b3 = _unpack(np.zeros(PARAM_COUNT))
    theta = np.concatenate([
        rng.normal(0.0, 1.0 / np.sqrt(FEATURES), w1.shape).ravel(),
        np.zeros(HIDDEN[0]),
        rng.normal(0.0, 1.0 / np.sqrt(HIDDEN[0]), w2.shape).ravel(),
        np.zeros(HIDDEN[1]),
        rng.normal(0.0, 1.0 / np.sqrt(HIDDEN[1]), w3.shape),
        np.zeros(1),
    ])
    return theta


class NeuralCarrier:
    """Predicts meals gained in the next W steps for a candidate frontier."""

    def __init__(self, theta: np.ndarray | None = None, seed: int = 0,
                 lr: float = 0.01):
        self.theta = init_weights(seed) if theta is None else np.array(theta, dtype=float)
        if self.theta.size != PARAM_COUNT:
            raise ValueError(f"expected {PARAM_COUNT} params, got {self.theta.size}")
        self.lr = float(lr)

    def _forward(self, x: np.ndarray):
        w1, b1, w2, b2, w3, b3 = _unpack(self.theta)
        h1 = np.tanh(w1 @ x + b1)
        h2 = np.tanh(w2 @ h1 + b2)
        y = float(w3 @ h2 + b3[0])
        return y, h1, h2

    def predict(self, x) -> float:
        y, _h1, _h2 = self._forward(np.asarray(x, dtype=float))
        return float(max(0.0, y))

    def train_step(self, x, y_true: float, w_steps: float = 20.0) -> float:
        """One SGD step on squared error; target normalised by W (meals/20 steps)."""
        x = np.asarray(x, dtype=float)
        w1, b1, w2, b2, w3, b3 = _unpack(self.theta)
        h1 = np.tanh(w1 @ x + b1)
        h2 = np.tanh(w2 @ h1 + b2)
        pred = float(w3 @ h2 + b3[0])
        target = float(y_true) / max(1.0, w_steps)
        err = pred - target
        # backward (squared error)
        d3 = 2.0 * err * w3
        d2 = (w3 @ (1.0 - h2 ** 2)) * d3
        d1 = (w2.T @ d2) * (1.0 - h1 ** 2)
        g_w3 = err * 2.0 * h2
        g_b3 = np.array([2.0 * err])
        g_w2 = np.outer(d2, h1)
        g_b2 = d2.copy()
        g_w1 = np.outer(d1, x)
        g_b1 = d1.copy()
        grad = np.concatenate([g_w1.ravel(), g_b1, g_w2.ravel(), g_b2,
                               g_w3, g_b3])
        # clip for stability
        np.clip(grad, -5.0, 5.0, out=grad)
        self.theta = self.theta - self.lr * grad
        return float(err * err)

    def snapshot(self) -> np.ndarray:
        return self.theta.copy()

    @staticmethod
    def from_snapshot(theta, lr: float = 0.01) -> "NeuralCarrier":
        return NeuralCarrier(theta=theta, lr=lr)
