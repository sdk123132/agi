"""A real structural causal model, not a pile of gate statistics.

The framework up to docs/737 could say "this link holds" or "this link breaks".  It could not
answer the two questions that make a causal model causal:

* what happens under an intervention that was never run (``do``), and
* what would have happened to *this* life under the other arm (counterfactual).

Both need a structural model with exogenous noise, so this module implements a
linear-Gaussian SCM over the variables the runner can measure:

    E20 = f_E(A, S) + u_E            energy at step 20
    M20 = f_M(A, S, E20) + u_M       meals by step 20
    C20 = f_C(A, S, E20) + u_C       cells seen by step 20
    Y   = f_Y(A, S, E20, M20, C20) + u_Y    survived to the horizon

with ``A`` the assigned arm and ``S`` the spawn distance from the nearest resource.  The
three-step counterfactual (abduction, action, prediction) is implemented literally, and the
model is falsifiable in a way that costs nothing extra: fit it on one set of bands, then use
it to predict the *other* arm's survival on held-out bands.  If the counterfactual machinery
is wrong, that prediction misses.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

VARS = ("E20", "M20", "C20", "Y")


@dataclass
class LinearGaussianSCM:
    """Structural equations estimated by ordinary least squares, one equation per node."""

    coef: dict[str, np.ndarray] = field(default_factory=dict)
    parents: dict[str, tuple[str, ...]] = field(default_factory=lambda: {
        "E20": ("A", "S"),
        "M20": ("A", "S", "E20"),
        "C20": ("A", "S", "E20"),
        "Y": ("A", "S", "E20", "M20", "C20"),
    })

    # -- fitting ---------------------------------------------------------
    def _design(self, node: str, data: dict[str, np.ndarray], a: np.ndarray | None = None,
                overrides: dict[str, np.ndarray] | None = None) -> np.ndarray:
        cols = [np.ones_like(data["A"])]
        for p in self.parents[node]:
            if overrides and p in overrides:
                cols.append(overrides[p])
            else:
                cols.append(data[p])
        return np.column_stack(cols)

    def fit(self, data: dict[str, np.ndarray]) -> "LinearGaussianSCM":
        for node in VARS:
            X = self._design(node, data)
            y = data[node]
            beta, *_ = np.linalg.lstsq(X, y, rcond=None)
            self.coef[node] = beta
        return self

    # -- structural prediction -------------------------------------------
    def _predict_node(self, node: str, data: dict[str, np.ndarray],
                      a: np.ndarray | None = None,
                      overrides: dict[str, np.ndarray] | None = None) -> np.ndarray:
        d = dict(data)
        if a is not None:
            d = dict(d, A=a)
        X = self._design(node, d, overrides=overrides)
        return X @ self.coef[node]

    def residuals(self, data: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        """Abduction: the exogenous noise each life must have carried."""
        out = {}
        for node in VARS:
            out[node] = data[node] - self._predict_node(node, data)
        return out

    def counterfactual(self, data: dict[str, np.ndarray], arm_to: float) -> dict[str, np.ndarray]:
        """do(A = arm_to) applied to every life, keeping its abducted noise."""
        u = self.residuals(data)
        a = np.full_like(data["A"], arm_to, dtype=float)
        e = self._predict_node("E20", data, a=a) + u["E20"]
        m = self._predict_node("M20", data, a=a, overrides={"E20": e}) + u["M20"]
        c = self._predict_node("C20", data, a=a, overrides={"E20": e}) + u["C20"]
        y = self._predict_node("Y", data, a=a,
                               overrides={"E20": e, "M20": m, "C20": c}) + u["Y"]
        return {"E20": e, "M20": m, "C20": c, "Y": y}

    def average_treatment_effect(self, data: dict[str, np.ndarray]) -> float:
        y1 = self.counterfactual(data, 1.0)["Y"].mean()
        y0 = self.counterfactual(data, 0.0)["Y"].mean()
        return float(y1 - y0)

    def path_decomposition(self) -> dict[str, float]:
        """Direct effect plus each one-step and two-step mediated path, in outcome units."""
        bE, bM, bC, bY = (self.coef["E20"], self.coef["M20"], self.coef["C20"],
                         self.coef["Y"])
        aE = bE[1]
        aM, eM = bM[1], bM[3]
        aC, eC = bC[1], bC[3]
        dA, dE, dM, dC = bY[1], bY[3], bY[4], bY[5]
        return {
            "direct": float(dA),
            "via_energy": float(dE * aE),
            "via_meals": float(dM * aM),
            "via_cells": float(dC * aC),
            "via_energy_then_meals": float(dM * eM * aE),
            "via_energy_then_cells": float(dC * eC * aE),
            "total": float(dA + dE * aE + dM * aM + dC * aC + dM * eM * aE
                           + dC * eC * aE),
        }

    # -- falsification ---------------------------------------------------
    def transport(self, data: dict[str, np.ndarray], arm_to: float) -> dict[str, float]:
        """Predict what the other arm would have produced for these lives.

        Returns the model's predicted mean outcome under ``arm_to``; the caller compares it
        with the observed mean of the arm that actually ran, which the model never saw.
        """
        cf = self.counterfactual(data, arm_to)
        return {"predicted_Y": float(cf["Y"].mean()),
                "predicted_Y_clipped": float(np.clip(cf["Y"], 0.0, 1.0).mean()),
                "predicted_E20": float(cf["E20"].mean())}
