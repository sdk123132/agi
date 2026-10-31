"""Proposal-source dispatch tests (docs/48 §1): the explicit "memory" branch
in ``constrained_choice_index`` must land exactly where the use_memory=True
else path always landed (the registered default stays bit for bit), the three
sources must be able to disagree on the same observation, and the memory
source without the memory component must refuse loudly instead of silently
degrading to the innate reflex."""

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from viability_agi.environment import ObservedEntity, Observation
from viability_agi.neural.encoding import encode_observation
from viability_agi.neural.individual import NeuralIndividual
from viability_agi.neural.reflex import reflex_action, sector_for


def _observation(x=0.0, y=0.0, energy=150.0, integrity=100.0, step=10, resources=()):
    return Observation(
        position=(x, y),
        energy=energy,
        integrity=integrity,
        step=step,
        alive=True,
        visible_resources=tuple(resources),
        visible_hazards=(),
    )


def _resource(entity_id, x, y, remaining=80.0):
    return ObservedEntity(
        entity_id=entity_id, kind="resource", x=x, y=y, remaining_energy=remaining
    )


def _fresh_agent():
    agent = NeuralIndividual(max_move=1.0, device="cpu", latent=8)
    agent.freeze()
    return agent


def _seed_believed_meal(agent, position=(5.0, 5.0), meal=(5.0, 9.0)):
    """Give the memory one believed meal (seen at step 0) that is NOT visible
    in the probe observation — the case where memory guidance and the
    memoryless reflex can disagree."""
    agent.memory.observe(
        _observation(x=position[0], y=position[1], step=0, resources=(_resource("r1", meal[0], meal[1]),))
    )


class VetoOneActionModel:
    """Deterministic stand-in world model: action ``vetoed`` is predicted
    lethal (margin <= 0), every other action survives with low hazard — so a
    veto fires exactly when the proposal source proposes the vetoed action,
    and the fallback is deterministic."""

    def __init__(self, vetoed: int, n_actions: int, obs_dim: int):
        self.vetoed = vetoed
        self.n_actions = n_actions
        self.obs_dim = obs_dim

    def __call__(self, obs, actions, hidden=None):
        n = actions.shape[0]
        d_energy = torch.zeros(n)
        d_energy[self.vetoed] = -10.0
        return {
            "next_obs": torch.zeros(n, self.obs_dim),
            "d_energy": d_energy,
            "d_integrity": torch.zeros(n),
            "hazard_logit": torch.full((n,), -5.0),
        }


def test_three_sources_dispatch_on_same_observation():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    # Nothing visible now; the meal was seen 100 steps ago (confidence
    # exp(-100/150) > trip_confidence, remaining 80 covers the trip) — memory
    # should head straight for it, the memoryless table reflex can only wander.
    obs = _observation(x=position[0], y=position[1], step=100)

    memory_agent = _fresh_agent()
    memory_agent.veto_enabled = False  # isolate the proposal source
    memory_agent.proposal_source = "memory"
    _seed_believed_meal(memory_agent, position, meal)
    memory_index = memory_agent.constrained_choice_index(obs)
    expected = memory_agent.memory.desired_index(
        np.asarray(encode_observation(obs)), obs.position
    )

    default_agent = _fresh_agent()
    default_agent.veto_enabled = False
    _seed_believed_meal(default_agent, position, meal)
    default_index = default_agent.constrained_choice_index(obs)

    table_agent = _fresh_agent()
    table_agent.veto_enabled = False
    table_agent.proposal_source = "table_reflex"
    table_agent.set_table_reflex(1.0, 0.5)
    table_index = table_agent.constrained_choice_index(obs)

    # The explicit memory branch is the same destination as the use_memory=True
    # else path, and it is genuinely memory-guided (straight at the belief).
    assert memory_index == expected == sector_for(0.0, 4.0)
    assert default_index == memory_index
    # The table reflex has nothing visible to flee or forage: it wanders on its
    # default heading (sector 0), which is not the belief heading (sector 2).
    assert table_index != memory_index


def test_default_paths_match_pre_dispatch_semantics():
    agent = _fresh_agent()
    agent.veto_enabled = False
    assert agent.proposal_source == "neural_reflex"  # the registered default
    obs = _observation(x=3.0, y=4.0, step=40, resources=(_resource("r1", 4.5, 5.5),))
    encoded = np.asarray(encode_observation(obs))
    # Memory on (the default): the dispatch must reach the unchanged else path
    # — memory.desired_index, computed independently here.
    assert agent.constrained_choice_index(obs) == agent.memory.desired_index(
        encoded, obs.position
    )
    # Memory off: the innate reflex, computed independently here.
    agent.use_memory = False
    assert agent.constrained_choice_index(obs) == reflex_action(encoded)
    empty = _observation(x=3.0, y=4.0, step=41)
    assert agent.constrained_choice_index(empty) == reflex_action(
        np.asarray(encode_observation(empty))
    )


def test_default_and_memory_source_share_veto_and_decision_sequence():
    # The registered default (proposal_source never assigned) and the explicit
    # docs/48 arm C source must be indistinguishable through the FULL veto
    # path: same decisions, same veto/ledger records, same quality telemetry.
    # The stub model vetoes exactly the memory-proposed action (sector 2, the
    # believed meal heading), so vetoes fire every step of the stream.
    stream = [
        _observation(x=5.0, y=5.0, step=step)
        for step in range(1, 9)
    ]

    def run(proposal_source):
        agent = _fresh_agent()
        agent.model = VetoOneActionModel(
            vetoed=2,
            n_actions=len(agent.actions),
            obs_dim=len(encode_observation(stream[0])),
        )
        agent.bucket_gate_ratio = 2.0  # arm the ledger so vetoes are recorded
        if proposal_source is not None:
            agent.proposal_source = proposal_source
        _seed_believed_meal(agent)
        decisions = []
        vetoes = []
        for obs in stream:
            decisions.append(agent.act(obs))
            vetoes.append([
                (entry["step"], entry["bucket"], entry["damage_w30"])
                for entry in agent.ledger["vetoes"]
            ])
        return (
            decisions,
            list(agent._ema_history),
            vetoes,
            dict(agent.gate_stats),
        )

    default_run = run(None)
    memory_run = run("memory")
    assert default_run[0] == memory_run[0]
    assert default_run[1] == memory_run[1]
    assert default_run[2] == memory_run[2]
    assert default_run[3] == memory_run[3]
    # Not vacuous: the veto actually fired every step, and the quality EMA
    # flowed with it (the ledger telemetry keeps working for the new arm).
    assert len(default_run[2][-1]) == len(stream)
    assert all(value is not None for value in default_run[1][1:])


def test_memory_source_requires_memory_component():
    agent = _fresh_agent()
    agent.veto_enabled = False  # the refusal sits at the source, not the veto
    agent.use_memory = False
    agent.proposal_source = "memory"
    with pytest.raises(SystemExit):
        agent.constrained_choice_index(_observation())
