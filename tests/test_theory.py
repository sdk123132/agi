"""Contract tests for the theory layer (docs/741)."""

from __future__ import annotations

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.theory import (  # noqa: E402
    bands_needed,
    decision_information_bits,
    mde,
    policy_class_size,
    se_of_estimate,
    signature_entropy_bits,
)


def test_se_shrinks_with_bands_and_blocks():
    a = se_of_estimate(k=1, m=24, sigma=0.2, tau=0.0)
    b = se_of_estimate(k=4, m=24, sigma=0.2, tau=0.0)
    c = se_of_estimate(k=4, m=96, sigma=0.2, tau=0.0)
    assert b < a and c < b
    assert abs(a - 0.2 / 24 ** 0.5) < 1e-12


def test_band_count_reproduces_the_empirical_seven():
    """docs/732 back-solved seven bands for a 0.03 half-width at se 0.0402 and tau 0."""
    assert bands_needed(0.03, m=24, sigma=0.0402 * 24 ** 0.5, tau=0.0) == 7


def test_heterogeneity_puts_a_floor_on_precision():
    with pytest.raises(ValueError):
        bands_needed(0.02, m=24, sigma=0.2, tau=0.05)
    # above the floor it is reachable again
    assert bands_needed(0.15, m=24, sigma=0.2, tau=0.05) >= 1


def test_mde_is_proportional_to_se():
    assert abs(mde(4, 24, 0.2, 0.0) - 1.96 * se_of_estimate(4, 24, 0.2, 0.0)) < 1e-12


def test_policy_class_is_small_and_its_information_is_a_few_bits():
    n = policy_class_size()
    assert n == 30
    bits = decision_information_bits()
    assert 4.0 < bits < 5.0


def test_signature_entropy_detects_duplicates():
    assert signature_entropy_bits(["a", "a", "a"])["distinct"] == 1
    spread = signature_entropy_bits([chr(97 + i) for i in range(8)])
    assert spread["distinct"] == 8
    assert abs(spread["entropy_bits"] - 3.0) < 1e-9
