"""H1b veto-gate lifecycle regression tests."""

import pytest

torch = pytest.importorskip("torch")

from viability_agi.neural.individual import NeuralIndividual


def test_reset_clears_veto_quality_so_lives_are_order_independent():
    agent = NeuralIndividual(max_move=1.0, latent=8, seed=0)
    agent.veto_quality_ema = 0.123

    agent.reset()

    assert agent.veto_quality_ema is None
