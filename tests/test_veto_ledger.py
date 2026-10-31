"""Veto damage-ledger + bucket-gate unit tests (docs/47 §1-§2, §5): all ledger
state is per-life and reset() wipes every field the mechanism added (the
docs/44 P0 lesson applied before writing state), bucket activation follows the
registered rule (>=3 veto samples and bucket damage rate > r × the
life-cumulative baseline rate), the same observation stream run twice leaves
an identical ledger trajectory (order independence across lives), the default
path (bucket_gate_ratio=None) records nothing and keeps the veto stream bit
for bit, and the gate-on-no-activation state is behaviourally identical to the
gate-off state."""

import pytest

torch = pytest.importorskip("torch")

import numpy as np

from viability_agi.environment import Observation
from viability_agi.neural.encoding import encode_observation
from viability_agi.neural.individual import (
    LEDGER_WINDOW,
    NeuralIndividual,
)
from viability_agi.neural.reflex import reflex_action

EMPTY_LEDGER = {"vetoes": [], "damage_rate_base": (0.0, 0)}
ALL_BUCKETS = {
    f"{band}-{tier}"
    for band in ("H", "M", "L")
    for tier in ("highhaz", "lowhaz")
}


@pytest.fixture()
def agent():
    a = NeuralIndividual(max_move=1.0, device="cpu", latent=8)
    a.freeze()
    # Deterministic reflex desired action: no memory state in the loop.
    a.use_memory = False
    a.proposal_source = "neural_reflex"
    return a


class SingleSafeActionModel:
    """Stub world model that leaves exactly one action alive (hazard-flagged,
    hazard_logit 0 -> sigmoid 0.5 >= damage_threshold): any other desired
    action is vetoed onto the safe fallback, deterministically, so the veto
    record / carryover / abstention branches can be exercised without having
    to steer the real model's predictions."""

    def __init__(self, safe: int):
        self._safe = safe

    def __call__(self, obs, actions, hidden=None):
        n = actions.size(0)
        d_energy = torch.full((n,), -1000.0)
        d_integrity = torch.full((n,), -1000.0)
        d_energy[self._safe] = 0.0
        d_integrity[self._safe] = 0.0
        return {
            "d_energy": d_energy,
            "d_integrity": d_integrity,
            "hazard_logit": torch.zeros(n),
            "next_obs": obs.clone(),
        }


def _observation(x=0.0, y=0.0, energy=150.0, integrity=100.0, step=10, alive=True):
    return Observation(
        position=(x, y),
        energy=energy,
        integrity=integrity,
        step=step,
        alive=alive,
        visible_resources=(),
        visible_hazards=(),
    )


def _desired_index(agent, observation):
    return reflex_action(np.asarray(encode_observation(observation)))


def _stub_agent(agent):
    safe = (_desired_index(agent, _observation()) + 1) % len(agent.actions)
    agent.model = SingleSafeActionModel(safe)
    return agent


def _stream(integrity_drops=(3, 6), length=8):
    """A fixed observation stream with two integrity drops (damage events)."""
    return [
        _observation(
            x=float(step),
            energy=150.0 - step,
            step=step,
            integrity=100.0 if step not in integrity_drops else 92.0,
        )
        for step in range(length)
    ]


# -- (a) reset wipes every ledger field (docs/47 §1-4, P0 lesson) --------


def test_reset_clears_all_ledger_state(agent):
    agent.bucket_gate_ratio = 1.0
    agent.ledger["vetoes"].append({"bucket": "H-highhaz", "step": 3, "damage_w30": 1})
    agent.ledger["damage_rate_base"] = (4.0, 12)
    agent.abstained_buckets.add("H-highhaz")
    agent._ema_history.append(0.5)
    agent._prev_integrity = 88.0
    agent.gate_stats["abstained"] += 5  # cumulative telemetry must survive
    agent.reset()
    assert agent.ledger == EMPTY_LEDGER
    assert agent.abstained_buckets == set()
    assert agent._ema_history == []
    assert agent._prev_integrity is None
    assert agent.gate_stats["abstained"] == 5


# -- (b) bucket activation logic (docs/47 §2) -----------------------------


def test_bucket_activates_when_rate_exceeds_ratio(agent):
    agent.bucket_gate_ratio = 1.0
    agent.ledger["vetoes"] = [
        {"bucket": "H-highhaz", "step": 10 * (i + 1), "damage_w30": 1} for i in range(3)
    ]
    agent.ledger["damage_rate_base"] = (0.0, 20)  # baseline ~0; bucket rate 1.0
    agent._prev_integrity = 100.0
    agent._ledger_step(_observation(integrity=95.0, step=100))  # one damage event
    assert "H-highhaz" in agent.abstained_buckets
    assert agent.ledger["damage_rate_base"] == (1.0, 21)


def test_bucket_does_not_activate_below_ratio(agent):
    agent.bucket_gate_ratio = 2.0
    agent.ledger["vetoes"] = [
        {"bucket": "H-highhaz", "step": 10 * (i + 1), "damage_w30": 1 if i == 0 else 0}
        for i in range(3)
    ]  # bucket rate 1/3
    agent.ledger["damage_rate_base"] = (9.0, 10)  # post-damage baseline 10/11
    agent._prev_integrity = 100.0
    agent._ledger_step(_observation(integrity=95.0, step=100))
    assert agent.abstained_buckets == set()


def test_bucket_needs_three_samples(agent):
    agent.bucket_gate_ratio = 1.0
    agent.ledger["vetoes"] = [
        {"bucket": "H-highhaz", "step": 10 * (i + 1), "damage_w30": 1} for i in range(2)
    ]
    agent.ledger["damage_rate_base"] = (0.0, 20)
    agent._prev_integrity = 100.0
    agent._ledger_step(_observation(integrity=95.0, step=100))
    assert agent.abstained_buckets == set()


def test_window_and_settlement_rules(agent):
    agent.bucket_gate_ratio = 1.0
    agent.ledger["vetoes"] = [
        {"bucket": "H-highhaz", "step": 5, "damage_w30": 0},  # |36-5| = 31 > W
        {"bucket": "H-highhaz", "step": 40, "damage_w30": 0},  # |36-40| = 4 <= W
        {"bucket": "M-lowhaz", "step": 20, "damage_w30": 1},  # already settled
    ]
    agent._prev_integrity = 100.0
    agent._ledger_step(_observation(integrity=95.0, step=36))
    assert [v["damage_w30"] for v in agent.ledger["vetoes"]] == [0, 1, 1]
    assert agent.ledger["damage_rate_base"] == (1.0, 1)
    # A step without an integrity drop credits nothing but still advances the
    # baseline's step count (the baseline is the life-to-date per-step rate).
    agent._ledger_step(_observation(integrity=95.0, step=37))
    assert [v["damage_w30"] for v in agent.ledger["vetoes"]] == [0, 1, 1]
    assert agent.ledger["damage_rate_base"] == (1.0, 2)
    assert agent._prev_integrity == 95.0
    # Fewer than 3 samples per bucket: the damage credits but nothing activates.
    assert agent.abstained_buckets == set()


def test_veto_is_recorded_in_ledger(agent):
    agent.bucket_gate_ratio = 1.0
    _stub_agent(agent)
    observation = _observation()
    desired = _desired_index(agent, observation)
    index = agent.constrained_choice_index(observation)
    assert index != desired  # the stub forces the veto onto its safe action
    assert len(agent.ledger["vetoes"]) == 1
    entry = agent.ledger["vetoes"][0]
    assert set(entry) == {"bucket", "step", "damage_w30"}
    assert entry["step"] == observation.step
    assert entry["damage_w30"] == 0
    assert entry["bucket"].endswith("highhaz")  # the stub's hazard_logit is 0


def test_veto_not_recorded_when_gate_off(agent):
    _stub_agent(agent)
    agent.constrained_choice_index(_observation())
    assert agent.ledger == EMPTY_LEDGER


# -- (b') bucket key: band × tier -----------------------------------------


def test_bucket_key_quality_bands_use_exact_power_of_two_ratios(agent):
    predictions_high = {"hazard_logit": torch.full((10,), 8.0)}
    predictions_low = {"hazard_logit": torch.full((10,), -8.0)}
    obs = _observation()
    agent.veto_quality_ema = 1.0
    agent._ema_history = [0.5, 0.5]  # ratio 2.0 >= high cut
    assert agent._bucket_key(obs, predictions_high, 0, 0) == "H-highhaz"
    assert agent._bucket_key(obs, predictions_low, 0, 0) == "H-lowhaz"
    agent.veto_quality_ema = 1.0
    agent._ema_history = [1.0, 1.0]  # ratio 1.0, between the cuts
    assert agent._bucket_key(obs, predictions_high, 0, 0) == "M-highhaz"
    agent.veto_quality_ema = 0.5
    agent._ema_history = [1.0, 1.0]  # ratio 0.5 <= low cut
    assert agent._bucket_key(obs, predictions_high, 0, 0) == "L-highhaz"
    agent.veto_quality_ema = None  # naive life start maps to the neutral band
    agent._ema_history = []
    assert agent._bucket_key(obs, predictions_high, 0, 0) == "M-highhaz"


def test_activated_bucket_abstains_to_desired(agent):
    agent.bucket_gate_ratio = 1.0
    _stub_agent(agent)
    # Force the quality band to H (exact ratio 2.0); the stub pins the tier to
    # highhaz, so the abstention check's bucket is exactly "H-highhaz".
    agent.veto_quality_ema = 1.0
    agent._ema_history = [0.5, 0.5]
    agent.abstained_buckets.add("H-highhaz")
    observation = _observation()
    desired = _desired_index(agent, observation)
    before = agent.gate_stats["abstained"]
    assert agent.constrained_choice_index(observation) == desired
    assert agent.gate_stats["abstained"] == before + 1


def test_unactivated_bucket_keeps_the_veto(agent):
    agent.bucket_gate_ratio = 1.0
    _stub_agent(agent)
    agent.veto_quality_ema = 1.0
    agent._ema_history = [0.5, 0.5]
    agent.abstained_buckets.add("H-lowhaz")  # wrong tier: must NOT abstain
    before = agent.gate_stats["abstained"]
    agent.constrained_choice_index(_observation())
    assert agent.gate_stats["abstained"] == before


# -- (c) per-life independence: identical ledger trajectories -------------


def test_ledger_trajectories_are_order_independent(agent):
    agent.bucket_gate_ratio = 1.0
    _stub_agent(agent)

    def run_stream():
        agent.reset()
        trajectory = []
        for observation in _stream():
            agent.act(observation)
            trajectory.append(
                (
                    tuple(
                        (v["bucket"], v["step"], v["damage_w30"])
                        for v in agent.ledger["vetoes"]
                    ),
                    agent.ledger["damage_rate_base"],
                    frozenset(agent.abstained_buckets),
                )
            )
        return trajectory

    first = run_stream()
    second = run_stream()  # fresh reset; the preceding life must not leak
    assert first == second
    # The stub vetoes and the stream damages, so the trajectory is not vacuous:
    # vetoes are recorded and exactly the two integrity drops advance the
    # baseline.
    assert len(first[-1][0]) >= 1
    assert first[-1][1] == (2.0, 8)  # 2 damages over 8 steps


# -- (d) default path bit-for-bit ------------------------------------------


def test_default_path_veto_stream_unchanged(agent):
    """bucket_gate_ratio=None: the ledger stays empty and the action stream is
    identical to a gate-on run where no bucket can activate (r = inf) — i.e.
    the recording/carryover machinery is behaviourally inert."""
    _stub_agent(agent)

    def run_stream(ratio):
        agent.reset()
        agent.bucket_gate_ratio = ratio
        actions = []
        for observation in _stream():
            actions.append(agent.act(observation))
        return actions, agent.ledger

    none_actions, none_ledger = run_stream(None)
    inf_actions, inf_ledger = run_stream(float("inf"))
    assert none_actions == inf_actions  # the veto stream is unaffected
    assert none_ledger == EMPTY_LEDGER  # the default path records nothing
    assert len(inf_ledger["vetoes"]) >= 1  # ... while the armed gate records
    assert inf_ledger["vetoes"][0]["bucket"] in ALL_BUCKETS
    assert agent.abstained_buckets == set()  # r = inf never activates


def test_real_model_run_with_gate_armed_is_wellformed(agent):
    """Wiring check on the real (tiny) model: the carryover advances
    _prev_integrity every step, damages advance exactly the baseline, and any
    recorded veto entries carry valid bucket keys."""
    agent.bucket_gate_ratio = 1.0
    for step, observation in enumerate(_stream(integrity_drops=(3,), length=6)):
        agent.act(observation)
        assert agent._prev_integrity == observation.integrity
    assert agent.ledger["damage_rate_base"] == (1.0, 6)  # one damage over 6 steps
    for entry in agent.ledger["vetoes"]:
        assert set(entry) == {"bucket", "step", "damage_w30"}
        assert entry["bucket"] in ALL_BUCKETS
