"""Veto-reliability gate unit tests (docs/44 §6 revision): the P0 the external
audit caught was EMA state surviving reset(), making C_t arms order-dependent
across lives. These pin the corrected semantics: per-life EMA, gate trigger,
gate release, arm B isolation, and seed-order independence."""

import math

import pytest

torch = pytest.importorskip("torch")

from viability_agi.environment import Observation
from viability_agi.neural.individual import NeuralIndividual


@pytest.fixture()
def agent():
    a = NeuralIndividual(max_move=1.0, device="cpu", latent=8)
    a.freeze()
    a.veto_gate_threshold = 0.05
    return a


class ExplodingModel:
    """Stand-in that fails the run the moment the code consults it."""

    def __call__(self, *args, **kwargs):
        raise AssertionError("world model consulted")

    def __getitem__(self, key):
        raise AssertionError("world model consulted")


def _observation(x=0.0, y=0.0, energy=150.0, integrity=100.0, alive=True):
    return Observation(
        position=(x, y),
        energy=energy,
        integrity=integrity,
        step=10,
        alive=alive,
        visible_resources=(),
        visible_hazards=(),
    )


def test_reset_clears_ema(agent):
    agent.veto_quality_ema = 0.5
    agent._last_predicted_obs = torch.zeros(8)
    agent.reset()
    assert agent.veto_quality_ema is None
    assert agent._last_predicted_obs is None


def test_gate_abstains_when_ema_above_threshold(agent):
    # The abstain branch sits after the forward (the executed action's forward
    # doubles as the quality probe), so the real small model runs here; the
    # assertion is the gate branch itself.
    agent.veto_quality_ema = 0.5
    before = agent.gate_stats["abstained"]
    index = agent.constrained_choice_index(_observation())
    assert agent.gate_stats["abstained"] == before + 1
    assert isinstance(index, int)


def test_no_veto_never_consults_model(agent):
    agent.model = ExplodingModel()
    agent.veto_enabled = False
    agent.proposal_source = "neural_reflex"
    agent.use_memory = False
    index = agent.constrained_choice_index(_observation())
    assert isinstance(index, int)


def test_gate_inactive_with_fresh_ema(agent):
    # A fresh life (EMA None) must NOT take the abstain branch even with a
    # threshold set: the gate starts naive every life (docs/44 §6).
    agent.veto_quality_ema = None
    agent.veto_gate_threshold = 0.0  # any threshold; still must not abstain
    before = agent.gate_stats["abstained"]
    agent.constrained_choice_index(_observation())
    assert agent.gate_stats["abstained"] == before


def test_ema_trajectories_are_order_independent(agent):
    # Two lives with the same observation stream must produce the same EMA
    # trajectory regardless of what ran before them (the P0 regression).
    def run_stream():
        agent.reset()
        trajectory = []
        for step in range(6):
            obs = _observation(x=float(step), y=0.0, energy=150.0 - step)
            agent.act(obs)
            trajectory.append(agent.veto_quality_ema)
        return trajectory

    agent.veto_gate_threshold = 0.05
    agent.proposal_source = "neural_reflex"
    first = run_stream()
    second = run_stream()  # fresh reset; preceding stream must not leak
    assert first == second
    # Naive start is by design: the first act of a life has no stored
    # prediction to compare against, so the EMA exists only from step 2 on.
    assert first[0] is None
    assert all(v is not None for v in first[1:])
