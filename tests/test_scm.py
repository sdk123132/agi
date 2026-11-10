"""Contract tests for the structural causal model (docs/738)."""

from __future__ import annotations

import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.causal.scm import LinearGaussianSCM  # noqa: E402


def synth(n=4000, seed=0, ate=0.10):
    rng = np.random.default_rng(seed)
    S = rng.normal(5.0, 1.0, n)
    A = rng.integers(0, 2, n).astype(float)
    uE = rng.normal(0, 1.0, n)
    uM = rng.normal(0, 0.5, n)
    uC = rng.normal(0, 1.0, n)
    uY = rng.normal(0, 0.2, n)
    E = 3.0 + 0.8 * A - 0.1 * S + uE
    M = 1.0 + 0.3 * E + 0.05 * A + uM
    C = 10.0 + 2.0 * E - 0.2 * S + uC
    Y = 0.5 + ate * A + 0.02 * E + 0.05 * M - 0.005 * C + uY
    return {"A": A, "S": S, "E20": E, "M20": M, "C20": C, "Y": Y}


def test_fit_recovers_total_effect_and_paths():
    d = synth()
    scm = LinearGaussianSCM().fit(d)
    ate_model = scm.average_treatment_effect(d)
    ate_true = d["Y"][d["A"] == 1].mean() - d["Y"][d["A"] == 0].mean()
    assert abs(ate_model - ate_true) < 0.02
    decomp = scm.path_decomposition()
    assert abs(decomp["total"] - ate_model) < 0.02


def test_counterfactual_at_observed_arm_reproduces_outcome():
    d = synth(n=500, seed=7)
    scm = LinearGaussianSCM().fit(d)
    for arm in (0.0, 1.0):
        mask = d["A"] == arm
        sub = {k: v[mask] for k, v in d.items()}
        cf = scm.counterfactual(sub, arm)
        assert np.allclose(cf["Y"], sub["Y"], atol=1e-8)


def test_transport_predicts_the_arm_that_was_not_run():
    train = synth(n=4000, seed=1)
    test = synth(n=2000, seed=2)
    scm = LinearGaussianSCM().fit(train)
    base_only = {k: v[test["A"] == 0] for k, v in test.items()}
    pred = scm.transport(base_only, 1.0)["predicted_Y"]
    observed = test["Y"][test["A"] == 1].mean()
    assert abs(pred - observed) < 0.03


def test_transport_has_low_power_against_threshold_nonlinearity():
    """Known blind spot, recorded rather than wished away.

    With a threshold outcome the additive-noise linear SCM still transports well, because
    abduction puts the whole non-linearity into each life's residual and the counterfactual
    only shifts it linearly.  A passing transport test therefore does NOT certify that the
    structural equations are correct - it only says the model reproduces the other arm's
    average on these lives.
    """
    rng = np.random.default_rng(3)
    n = 4000
    A = rng.integers(0, 2, n).astype(float)
    S = rng.normal(5, 1, n)
    E = 3.0 + 1.0 * A + rng.normal(0, 1, n)
    M = 1.0 + 0.2 * E + rng.normal(0, 0.5, n)
    C = 5.0 + E + rng.normal(0, 1, n)
    # strongly non-linear, non-additive outcome
    Y = np.where(E > 3.5, 1.0 - A, 0.1 * A) + rng.normal(0, 0.2, n)
    d = {"A": A, "S": S, "E20": E, "M20": M, "C20": C, "Y": Y}
    scm = LinearGaussianSCM().fit(d)
    base = {k: v[A == 0] for k, v in d.items()}
    pred = scm.transport(base, 1.0)["predicted_Y"]
    observed = Y[A == 1].mean()
    # transport still lands: this is the blind spot, not a success of the model
    assert abs(pred - observed) < 0.05
