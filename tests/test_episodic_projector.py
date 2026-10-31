import pytest

from episodic_fixtures import body, config, observation, source
from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_projector import project_transition
from viability_agi.episodic_types import LifecycleState, OutcomeType, RelationType, Scope


def test_absolute_translation_does_not_change_the_episode_key():
    before = observation(
        position=(2.0, 2.0),
        resources=(ObservedEntity("food", "resource", 3.0, 2.0, 25.0),),
    )
    after = observation(position=(3.0, 2.0), step=1)
    shifted_before = observation(
        position=(12.0, 22.0),
        resources=(ObservedEntity("food", "resource", 13.0, 22.0, 25.0),),
    )
    shifted_after = observation(position=(13.0, 22.0), step=1)
    first = project_transition(before, Action.move(1.0, 0.0), after, {}, source(), Scope.WORLD, body(), config())
    second = project_transition(
        shifted_before, Action.move(1.0, 0.0), shifted_after, {}, source(), Scope.WORLD, body(), config()
    )
    assert first.key == second.key
    assert first.valid_to == source().step_in_life + config().ttl_steps[RelationType.MOVE]
    assert first.lifecycle is LifecycleState.ACTIVE


def test_consumed_entity_must_have_been_visible_before_the_action():
    before = observation(position=(2.0, 2.0), resources=())
    after = observation(position=(2.0, 2.0), step=1, energy=75.0)
    with pytest.raises(ValueError, match="not visible"):
        project_transition(
            before,
            Action.forage(),
            after,
            {"consumed_resource_id": "hidden", "energy_gained": 25.0},
            source(),
            Scope.WORLD,
            body(),
            config(),
        )


def test_visible_consumption_produces_a_provenanced_atom():
    before = observation(resources=(ObservedEntity("food", "resource", 2.0, 2.0, 25.0),))
    after = observation(step=1, energy=95.0)
    atom = project_transition(
        before,
        Action.forage(),
        after,
        {"consumed_resource_id": "food", "energy_gained": 25.0},
        source(),
        Scope.WORLD,
        body(),
        config(),
    )
    assert atom.key.relation is RelationType.FORAGE
    assert atom.key.outcome is OutcomeType.ATE
    assert atom.source == source()
    assert atom.base_importance == 1.0


def test_safe_action_near_a_visible_hazard_produces_damage_counterevidence():
    hazard = ObservedEntity("danger", "hazard", 3.0, 2.0, 10.0)
    before = observation(position=(2.0, 2.0), hazards=(hazard,), integrity=100.0)
    after = observation(position=(3.0, 2.0), step=1, integrity=100.0)
    atom = project_transition(before, Action.move(1.0, 0.0), after, {}, source(), Scope.LIFE, body(), config())
    assert atom.key.relation is RelationType.DAMAGE
    assert atom.key.outcome is OutcomeType.NO_EFFECT
    assert atom.scope is Scope.LIFE


def test_no_visible_hazard_does_not_fabricate_damage_counterevidence():
    before = observation(position=(2.0, 2.0), hazards=(), integrity=100.0)
    after = observation(position=(2.0, 2.0), step=1, integrity=100.0)
    assert project_transition(before, Action.rest(), after, {}, source(), Scope.LIFE, body(), config()) is None


def test_no_visible_registered_relation_produces_no_atom():
    before = observation()
    after = observation(position=(3.0, 2.0), step=1)
    assert project_transition(before, Action.move(1.0, 0.0), after, {}, source(), Scope.WORLD, body(), config()) is None
