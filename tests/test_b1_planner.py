"""B1 arm unit tests (docs/25 §3, docs/28 §3.4): the same-capacity pure
predictor.

Pins the registered semantics: the ensemble's uncertainty scores are
per-action, bitwise deterministic, and tie-break deterministically; the arm
carries no spatial memory (forced off at attach, and the act() dispatch never
feeds it even if re-armed); no viability structure is consulted; and B1's
behavior can differ from the constraint arm on the same state.
"""

import json

import pytest

# The B1 arm is torch-native; the local Windows venv has no torch (the
# registered environment runs these on the AC922, where they all pass).
torch = pytest.importorskip("torch")

from viability_agi.environment import ObservedEntity, Observation, ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.neural.b1 import B1Planner
from viability_agi.neural.encoding import encode_observation
from viability_agi.neural.individual import NeuralIndividual
from viability_agi.neural.world_model import make_world_model

LATENT = 8
MEMBERS = 5


def observation(step=0, energy=100.0, integrity=100.0, position=(5.0, 5.0), resources=(), hazards=()):
    return Observation(
        position=position,
        energy=energy,
        integrity=integrity,
        step=step,
        alive=True,
        visible_resources=tuple(resources),
        visible_hazards=tuple(hazards),
    )


def resource(entity_id, x, y, remaining=40.0):
    return ObservedEntity(entity_id=entity_id, kind="resource", x=x, y=y, remaining_energy=remaining)


def encoded(observation):
    return torch.tensor([encode_observation(observation)], dtype=torch.float32)


def write_member(directory, index, seed, latent=LATENT):
    torch.manual_seed(seed)
    model = make_world_model(core="mlp", latent=latent)
    path = directory / f"member_{index}.json"
    torch.save(model.state_dict(), path)
    meta = {
        "kind": "neural-individual",
        "config": {
            "max_move": 1.0,
            "latent": latent,
            "plan_depth": 2,
            "damage_threshold": 0.02,
            "core": "mlp",
            "liquid_mode": "default",
            "act_mode": "constraint",
        },
    }
    path.with_name(path.name + ".meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )
    return path


@pytest.fixture
def ensemble_dir(tmp_path):
    for index in range(MEMBERS):
        write_member(tmp_path, index, seed=1000 + index)
    return tmp_path


def make_individual():
    torch.manual_seed(0)
    return NeuralIndividual(max_move=1.0, latent=LATENT, seed=0)


def test_scores_have_one_entry_per_action_and_are_bitwise_deterministic(ensemble_dir):
    planner = B1Planner.from_directory(ensemble_dir)
    vec = encoded(observation(step=3, resources=(resource("r1", 6.0, 5.0),)))

    scores = planner.action_scores(vec)

    assert scores.shape == (1, 10)
    assert torch.equal(scores, planner.action_scores(vec))
    # An independently built ensemble over the same member files reproduces
    # the scores bit for bit — member order and weights are both fixed.
    assert torch.equal(scores, B1Planner.from_directory(ensemble_dir).action_scores(vec))


def test_ties_break_deterministically_to_the_first_action(tmp_path):
    """All-zero members predict identically for every action, so every
    uncertainty score is exactly 0.0 — a perfect tie. The argmin must resolve
    to the first canonical action, identically on every call and for a
    rebuilt planner."""
    for index in range(MEMBERS):
        torch.manual_seed(7)
        model = make_world_model(core="mlp", latent=LATENT)
        with torch.no_grad():
            for parameter in model.parameters():
                parameter.zero_()
        write_path = tmp_path / f"member_{index}.json"
        torch.save(model.state_dict(), write_path)
        meta = {
            "kind": "neural-individual",
            "config": {
                "max_move": 1.0,
                "latent": LATENT,
                "plan_depth": 2,
                "damage_threshold": 0.02,
                "core": "mlp",
                "liquid_mode": "default",
                "act_mode": "constraint",
            },
        }
        write_path.with_name(write_path.name + ".meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )
    planner = B1Planner.from_directory(tmp_path)
    vec = encoded(observation(step=1))

    scores = planner.action_scores(vec)

    assert torch.count_nonzero(scores) == 0
    first, _ = planner.action_index(vec)
    second, _ = planner.action_index(vec)
    rebuilt, _ = B1Planner.from_directory(tmp_path).action_index(vec)
    assert first == second == rebuilt == 0


def test_b1_arm_forces_the_spatial_memory_off(ensemble_dir):
    agent = make_individual()
    agent.attach_b1(B1Planner.from_directory(ensemble_dir))

    assert agent.act_mode == "b1"
    assert agent.use_memory is False
    assert agent.use_consumption_feedback is False

    # Even re-armed by hand, the b1 dispatch routes around the memory: an
    # observation full of visible resources writes nothing into it.
    agent.use_memory = True
    agent.act(observation(step=5, resources=(resource("r1", 6.0, 5.0), resource("r2", 4.0, 7.0))))
    assert len(agent.memory) == 0


def test_b1_planner_refuses_a_single_member(tmp_path):
    write_member(tmp_path, 0, seed=1)
    with pytest.raises(ValueError, match="at least 2"):
        B1Planner.from_directory(tmp_path)


def test_b1_planner_counts_members_by_nested_directory(tmp_path):
    """The registered artifact layout (docs/32 §1.2): member checkpoint
    directories m1..m5 under one parent; the loader counts members by the
    directories it finds and orders them m1..m5."""
    for index in range(1, MEMBERS + 1):
        member_dir = tmp_path / f"m{index}"
        member_dir.mkdir()
        write_member(member_dir, index, seed=2000 + index)
        # the train driver's side artifacts must not be mistaken for members
        (member_dir / "summary.json").write_text("{}", encoding="utf-8")

    planner = B1Planner.from_directory(tmp_path)

    assert len(planner.members) == MEMBERS
    assert [path.parent.name for path in planner.member_paths] == [f"m{index}" for index in range(1, MEMBERS + 1)]


def test_b1_planner_falls_back_to_lexicographic_member_directories(tmp_path):
    """Without m1..m5 names, every member-bearing subdirectory counts, in
    lexicographic order (deterministic member order is part of the contract)."""
    for name, seed in (("alpha", 3001), ("beta", 3002), ("gamma", 3003)):
        member_dir = tmp_path / name
        member_dir.mkdir()
        write_member(member_dir, seed, seed=seed)

    planner = B1Planner.from_directory(tmp_path)

    assert [path.parent.name for path in planner.member_paths] == ["alpha", "beta", "gamma"]


def test_b1_planner_refuses_mismatched_capacity(tmp_path):
    write_member(tmp_path, 0, seed=1)
    write_member(tmp_path, 1, seed=2, latent=LATENT + 8)
    with pytest.raises(ValueError, match="architecture"):
        B1Planner.from_directory(tmp_path)


def test_b1_and_constraint_can_choose_differently_on_the_same_state(ensemble_dir):
    """Behavior-difference existence: on the same frozen state sequence the
    uncertainty argmin is not just the constraint arm relabeled."""
    agent = make_individual()
    agent.use_memory = False  # compare the structures, not the memory
    states = [
        observation(
            step=index,
            energy=60.0 + 3.0 * index,
            integrity=90.0,
            position=(2.0 + index, 3.0 + 0.5 * index),
            resources=(resource(f"r{index}", 3.5 + index, 3.5),),
        )
        for index in range(12)
    ]

    constraint_choices = [agent.constrained_choice_index(state) for state in states]
    agent.attach_b1(B1Planner.from_directory(ensemble_dir))
    b1_choices = [agent.b1_action_index(state) for state in states]

    assert any(a != b for a, b in zip(constraint_choices, b1_choices))


def test_b1_arm_lives_through_a_registered_episode(ensemble_dir):
    agent = make_individual()
    agent.attach_b1(B1Planner.from_directory(ensemble_dir))
    agent.freeze()

    result = run_episode(ViabilityEnv(make_world(500)), agent, horizon=60)

    assert 0 < result.steps <= 60
