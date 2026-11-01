"""docs/60 §4-1 ``t_mem`` proposal-source tests.

The TW arm's dispatch semantics: the memory fills ONLY the
no-visible-resource gap — visible food → the calibrated table reflex owns the
body (observation beats belief); no visible resource AND a confident believed
meal (``memory.wander_heading`` non-None) → the memory sector move; no
qualifying belief → the table reflex's own fallback. The WM veto treats a
t_mem proposal exactly like any other proposal. The default paths
(table_reflex / memory / neural_reflex) are untouched by the new branch, and
the t_mem source without the memory component refuses loudly (the docs/48
fool-proofing, extended).

The FEMA hook tests mirror tests/test_neval_xplant_eval.py's hook tests, with
the t_mem source: an abstaining vetoer must not change any decision and must
advance the stateful table reflex exactly once per step; a vetoed proposal
returns REST without consulting the WM (v1 fallback); a t_mem-guided vetoed
proposal never touches the table reflex at all (the memo covers the whole
proposal, not just its table fallback).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.neval_h1c_chain_eval import ChainAgent  # noqa: E402
from viability_agi.environment import ObservedEntity, Observation  # noqa: E402
from viability_agi.neural.encoding import encode_observation  # noqa: E402
from viability_agi.neural.individual import NeuralIndividual  # noqa: E402
from viability_agi.neural.reflex import FORAGE_INDEX, REST_INDEX, sector_for  # noqa: E402


def _observation(x=0.0, y=0.0, energy=150.0, integrity=100.0, step=10, resources=(), hazards=()):
    return Observation(
        position=(x, y),
        energy=energy,
        integrity=integrity,
        step=step,
        alive=True,
        visible_resources=tuple(resources),
        visible_hazards=tuple(hazards),
    )


def _resource(entity_id, x, y, remaining=80.0):
    return ObservedEntity(
        entity_id=entity_id, kind="resource", x=x, y=y, remaining_energy=remaining
    )


def _fresh_agent(source, use_memory=True):
    agent = NeuralIndividual(max_move=1.0, device="cpu", latent=8)
    agent.freeze()
    agent.use_memory = use_memory
    agent.proposal_source = source
    agent.set_table_reflex(1.0, 1.0)
    agent.veto_enabled = False  # probe the pure proposal source
    return agent


def _seed_believed_meal(agent, position=(5.0, 5.0), meal=(5.0, 9.0), seen_step=0):
    """Give the memory one believed meal seen at ``seen_step`` that is NOT
    visible in the probe observation."""
    agent.memory.observe(
        _observation(
            x=position[0], y=position[1], step=seen_step,
            resources=(_resource("r1", meal[0], meal[1]),),
        )
    )


# -- dispatch semantics (docs/60 §4-1) ----------------------------------------


def test_t_mem_visible_food_delegates_to_table_reflex():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    agent = _fresh_agent("t_mem")
    _seed_believed_meal(agent, position, meal)
    # Far visible food: the TABLE reflex must own the body even though the
    # memory holds a perfectly good belief in another direction.
    far_food = _resource("vis", position[0] + 3.0, position[1] - 3.0)
    obs = _observation(x=position[0], y=position[1], step=100, resources=(far_food,))
    assert agent.constrained_choice_index(obs) == sector_for(3.0, -3.0)
    # Contact food: forage, again regardless of the belief.
    near_food = _resource("vis", position[0] + 0.1, position[1])
    obs = _observation(x=position[0], y=position[1], step=100, resources=(near_food,))
    assert agent.constrained_choice_index(obs) == FORAGE_INDEX


def test_t_mem_no_visible_resource_confident_belief_moves_to_memory_sector():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    agent = _fresh_agent("t_mem")
    _seed_believed_meal(agent, position, meal)
    # Confidence exp(-100/150) ~ 0.51 >= trip_confidence: the guided wander
    # fills the no-visible-resource gap with the memory sector.
    obs = _observation(x=position[0], y=position[1], step=100)
    assert agent.constrained_choice_index(obs) == sector_for(0.0, 4.0)


def test_t_mem_stale_belief_falls_back_to_table_reflex():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    agent = _fresh_agent("t_mem")
    _seed_believed_meal(agent, position, meal)
    # Age the belief through the real observe path: an empty observation at
    # step 250 recomputes confidence to exp(-250/150) ~ 0.19 — above the
    # CONFIDENCE_FLOOR (the entry survives) but below trip_confidence, so
    # wander_heading returns None (the docs/58 registered bar) and the
    # proposal degrades to the table reflex's own fallback — verified against
    # a plain table_reflex agent whose controller is in the identical fresh
    # state.
    agent.memory.observe(_observation(x=position[0], y=position[1], step=250))
    obs = _observation(x=position[0], y=position[1], step=251)
    reference = _fresh_agent("table_reflex")
    assert agent.constrained_choice_index(obs) == reference.constrained_choice_index(obs)


def test_t_mem_empty_memory_falls_back_to_table_reflex():
    position = (5.0, 5.0)
    agent = _fresh_agent("t_mem")
    obs = _observation(x=position[0], y=position[1], step=100)
    reference = _fresh_agent("table_reflex")
    assert agent.constrained_choice_index(obs) == reference.constrained_choice_index(obs)


def test_t_mem_requires_memory_component():
    agent = _fresh_agent("t_mem", use_memory=False)
    with pytest.raises(SystemExit, match="t_mem"):
        agent.constrained_choice_index(_observation())


def test_default_paths_unchanged_by_the_t_mem_branch():
    """The docs/48 three-source disagreement still lands exactly where it did:
    memory-guided and default (neural_reflex else-branch) agree on the memory
    destination, table_reflex follows the visible food, and the t_mem answers
    above are the ONLY behaviour the new branch adds."""
    position, meal = (5.0, 5.0), (5.0, 9.0)
    obs = _observation(x=position[0], y=position[1], step=100)

    memory_agent = _fresh_agent("memory")
    _seed_believed_meal(memory_agent, position, meal)
    encoded = np.asarray(encode_observation(obs))
    memory_index = memory_agent.constrained_choice_index(obs)
    assert memory_index == memory_agent.memory.desired_index(encoded, obs.position)

    default_agent = _fresh_agent("neural_reflex")
    _seed_believed_meal(default_agent, position, meal)
    assert default_agent.constrained_choice_index(obs) == memory_index

    table_agent = _fresh_agent("table_reflex")
    far_food = _resource("vis", position[0] + 3.0, position[1] - 3.0)
    obs_food = _observation(x=position[0], y=position[1], step=100, resources=(far_food,))
    assert table_agent.constrained_choice_index(obs_food) == sector_for(3.0, -3.0)


# -- WM veto treats t_mem like any other proposal ----------------------------


class VetoOneActionModel:
    """Deterministic stand-in world model: action ``vetoed`` is predicted
    lethal, every other action survives — the veto fires exactly when the
    proposal source proposes the vetoed action."""

    def __init__(self, vetoed: int, n_actions: int, obs_dim: int):
        self.vetoed = vetoed
        self.n_actions = n_actions
        self.obs_dim = obs_dim
        self.calls = 0

    def __call__(self, obs, actions, hidden=None):
        self.calls += 1
        n = actions.shape[0]
        d_energy = torch.zeros(n)
        d_energy[self.vetoed] = -10.0
        return {
            "next_obs": torch.zeros(n, self.obs_dim),
            "d_energy": d_energy,
            "d_integrity": torch.zeros(n),
            "hazard_logit": torch.full((n,), -5.0),
        }


def _veto_model_for(agent, vetoed):
    return VetoOneActionModel(vetoed, len(agent.actions), len(agent._tensor(_observation())[0]))


def test_t_mem_vetoed_guided_proposal_falls_back():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    agent = _fresh_agent("t_mem")
    _seed_believed_meal(agent, position, meal)
    guided = sector_for(0.0, 4.0)
    model = _veto_model_for(agent, guided)
    agent.model = model
    agent.veto_enabled = True
    obs = _observation(x=position[0], y=position[1], step=100)
    index = agent.constrained_choice_index(obs)
    assert index != guided
    assert model.calls == 1, "the veto must have consulted the WM exactly once"


def test_t_mem_surviving_guided_proposal_passes_through():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    agent = _fresh_agent("t_mem")
    _seed_believed_meal(agent, position, meal)
    guided = sector_for(0.0, 4.0)
    model = _veto_model_for(agent, (guided + 1) % len(agent.actions))
    agent.model = model
    agent.veto_enabled = True
    obs = _observation(x=position[0], y=position[1], step=100)
    assert agent.constrained_choice_index(obs) == guided
    assert model.calls == 1


# -- ChainAgent FEMA hook (docs/57 §2 v1 fallback, t_mem proposals) ----------


def _chain_agent(source):
    agent = ChainAgent(max_move=1.0, device="cpu", latent=8)
    agent.freeze()
    agent.proposal_source = source
    agent.set_table_reflex(1.0, 1.0)
    agent.veto_enabled = False  # isolate the hook from the WM veto
    calls = []
    original = agent.table_reflex.act

    def spy(observation):
        calls.append(1)
        return original(observation)

    agent.table_reflex.act = spy
    agent._spy_calls = calls  # noqa: SLF001 - test handle
    return agent


class _Abstain:
    def decide(self, observation, action, hazard):
        return False, {"recall": "test", "damage_votes": 0, "safe_votes": 0}


class _Veto:
    def decide(self, observation, action, hazard):
        return True, {"recall": "test", "damage_votes": 1, "safe_votes": 0}


def test_chain_hook_inert_is_frozen_path_with_t_mem():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    chain = _chain_agent("t_mem")
    _seed_believed_meal(chain, position, meal)
    plain = _fresh_agent("t_mem")
    _seed_believed_meal(plain, position, meal)
    obs = _observation(x=position[0], y=position[1], step=100)
    assert chain.fema_vetoer is None
    assert chain.constrained_choice_index(obs) == plain.constrained_choice_index(obs)
    assert chain._spy_calls == [], "the guided t_mem proposal must not touch the table reflex"


def test_chain_hook_abstaining_vetoer_leaves_t_mem_decision_unchanged():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    chain = _chain_agent("t_mem")
    _seed_believed_meal(chain, position, meal)
    obs = _observation(x=position[0], y=position[1], step=100)
    index_off = chain.constrained_choice_index(obs)
    chain.fema_vetoer = _Abstain()
    index_abstain = chain.constrained_choice_index(obs)
    assert index_abstain == index_off
    assert chain.fema_query_count == 0, "no visible hazard -> the memory abstains entirely"


def test_chain_hook_vetoed_guided_proposal_returns_rest_without_table_reflex():
    position, meal = (5.0, 5.0), (5.0, 9.0)
    chain = _chain_agent("t_mem")
    _seed_believed_meal(chain, position, meal)
    chain.fema_vetoer = _Veto()
    obs = _observation(
        x=position[0], y=position[1], step=100,
        hazards=(ObservedEntity(entity_id="h0", kind="hazard", x=position[0] + 2.0, y=position[1]),),
    )
    index = chain.constrained_choice_index(obs)
    assert index == REST_INDEX
    assert chain.fema_query_count == 1
    assert len(chain.fema_veto_events) == 1
    assert chain.fema_veto_events[0]["step"] == 100
    assert chain._spy_calls == [], "a vetoed t_mem-guided proposal never reaches the table reflex"


def test_chain_hook_vetoed_table_fallback_advances_reflex_exactly_once():
    chain = _chain_agent("t_mem")  # empty memory -> the proposal IS the table fallback
    chain.fema_vetoer = _Veto()
    obs = _observation(
        x=2.0, y=2.0, step=0,
        hazards=(ObservedEntity(entity_id="h0", kind="hazard", x=2.0, y=3.0),),
    )
    index = chain.constrained_choice_index(obs)
    assert index == REST_INDEX
    assert chain.fema_query_count == 1
    assert chain._spy_calls == [1], "the stateful table reflex must advance exactly once per step"
