"""SCM v2 (docs/744): weighted fit, last-observed anchor, and two interaction terms.

Changes relative to v1, and only these:
  * every life contributes at its last observed anchor (5, 10 or 20) instead of being dropped
    if it died before 20;
  * equations are fitted by weighted least squares with w = 1 / P(anchor reached | arm);
  * E20 gets an A x S term and Y gets A x E20 and A x S terms.

The counterfactual machinery is unchanged: abduct the residual, intervene on A, recompute.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class WeightedSCM:
    coef: dict[str, np.ndarray] = field(default_factory=dict)
    interactions: bool = True

    def _design(self, node: str, d: dict[str, np.ndarray], a: np.ndarray | None = None,
                over: dict[str, np.ndarray] | None = None) -> np.ndarray:
        A = d["A"] if a is None else a
        S = d["S"]
        get = (lambda k: over[k] if over and k in over else d[k])
        if node == "E20":
            cols = [np.ones_like(A), A, S]
            if self.interactions:
                cols.append(A * S)
            return np.column_stack(cols)
        if node == "M20":
            return np.column_stack([np.ones_like(A), A, S, get("E20")])
        if node == "C20":
            return np.column_stack([np.ones_like(A), A, S, get("E20")])
        if node == "Y":
            E, M, C = get("E20"), get("M20"), get("C20")
            cols = [np.ones_like(A), A, S, E, M, C]
            if self.interactions:
                cols.extend([A * E, A * S])
            return np.column_stack(cols)
        raise KeyError(node)

    @staticmethod
    def _wls(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
        sw = np.sqrt(w)
        Xw, yw = X * sw[:, None], y * sw
        beta, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
        return beta

    def fit(self, d: dict[str, np.ndarray], w: np.ndarray) -> "WeightedSCM":
        for node in ("E20", "M20", "C20", "Y"):
            self.coef[node] = self._wls(self._design(node, d), d[node], w)
        return self

    def residuals(self, d, w=None) -> dict[str, np.ndarray]:
        return {n: d[n] - self._design(n, d) @ self.coef[n] for n in self.coef}

    def counterfactual(self, d, arm_to: float) -> dict[str, np.ndarray]:
        u = self.residuals(d)
        a = np.full_like(d["A"], arm_to, dtype=float)
        e = self._design("E20", d, a=a) @ self.coef["E20"] + u["E20"]
        m = self._design("M20", d, a=a, over={"E20": e}) @ self.coef["M20"] + u["M20"]
        c = self._design("C20", d, a=a, over={"E20": e}) @ self.coef["C20"] + u["C20"]
        y = self._design("Y", d, a=a, over={"E20": e, "M20": m, "C20": c}) @ self.coef["Y"] \
            + u["Y"]
        return {"E20": e, "M20": m, "C20": c, "Y": y}

    def ate(self, d) -> float:
        return float(self.counterfactual(d, 1.0)["Y"].mean()
                     - self.counterfactual(d, 0.0)["Y"].mean())
