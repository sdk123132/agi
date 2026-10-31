"""Contract tests for the H2 world-family generator (docs/31).

Three properties are load-bearing and each has a dedicated test:

1. **Degeneracy** — the all-defaults family reproduces ``episode.make_world``
   bit for bit (exact ``EnvironmentConfig`` equality), so the table world is
   the zero point of the family space, not merely a close neighbour.
2. **Determinism** — the same ``(family, seed)`` rebuilds the same world
   byte for byte; different seeds and different families diverge.
3. **Consumability** — generated worlds are plain ``EnvironmentConfig``s that
   the frozen ``ViabilityEnv`` runs without any adapter, and every family in
   the declared parameter space produces worlds that honour the placement
   invariants (margin, separation, start-clear radius).
"""

from __future__ import annotations

import math
import random

import pytest

from viability_agi.environment import Action, ViabilityEnv
from viability_agi.episode import (
    HAZARD_COUNT,
    RESOURCE_COUNT,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    make_world,
    run_episode,
)
from viability_agi.world_families import (
    PLACEMENT_ATTEMPTS,
    TABLE_WORLD_FAMILY,
    WorldFamilyConfig,
    build_env,
    family_digest,
    family_from_json,
    family_to_json,
    generate_world,
    world_summary,
)

# Registered bands sampled for the degeneracy check (docs/09 §4, docs/23 §6,
# docs/24 §2, docs/30 §3). The full clean band 0-79 is the registered
# evaluation set, so it is checked in full, not sampled.
DEGENERACY_SEEDS = (
    list(range(0, 80))
    + [119, 500, 679, 50_000, 410_000, 420_000, 430_000, 500_000, 670_000, 1_000_000]
)


class _DrunkController:
    """Fixed-RNG random walker: exercises the env without any world knowledge."""

    name = "drunk-family-probe"

    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)

    def act(self, observation) -> Action:
        angle = self._rng.uniform(0.0, 2.0 * math.pi)
        return Action.move(math.cos(angle), math.sin(angle))


def test_table_world_family_reproduces_make_world_bit_for_bit():
    for seed in DEGENERACY_SEEDS:
        assert generate_world(TABLE_WORLD_FAMILY, seed) == make_world(seed), (
            f"degeneracy broken at seed {seed}"
        )


def test_default_family_matches_table_world_structure():
    """Structural statement of degeneracy, independent of the equality check:
    same entity counts, same density scale, same body constants as docs/04 §2."""
    config = generate_world(TABLE_WORLD_FAMILY, 0)
    assert len(config.resources) == RESOURCE_COUNT == 24
    assert len(config.hazards) == HAZARD_COUNT == 8
    assert (config.width, config.height) == (WORLD_WIDTH, WORLD_HEIGHT) == (20.0, 20.0)
    assert config.initial_energy == 50.0
    assert config.max_energy == 100.0
    assert config.initial_integrity == 60.0
    assert config.max_integrity == 100.0
    assert config.passive_energy_cost == 1.0
    assert config.move_energy_cost == 1.5
    assert config.rest_energy_gain == 0.0
    assert config.forage_energy_gain == 25.0 == config.resources[0].energy
    assert config.hazard_damage == 12.0
    assert config.interaction_radius == 1.0
    assert config.sensor_radius == 4.0
    assert config.sensor_noise_std == 0.2
    assert config.max_move_distance == 1.0
    assert config.initial_position == (2.0, 2.0)


def test_generation_is_deterministic_byte_for_byte():
    family = WorldFamilyConfig(
        family_id="det-probe",
        layout_mode="clustered",
        resource_count=30,
        hazard_count=6,
        resource_cluster_spread=1.5,
        max_move_distance=0.8,
    )
    first = generate_world(family, 410_000)
    second = generate_world(family, 410_000)
    assert first == second
    assert repr(first) == repr(second)  # same floats, same order, byte for byte
    assert family_digest(family) == family_digest(
        WorldFamilyConfig(
            family_id="det-probe",
            layout_mode="clustered",
            resource_count=30,
            hazard_count=6,
            resource_cluster_spread=1.5,
            max_move_distance=0.8,
        )
    )


def test_different_seeds_give_different_worlds():
    worlds = [generate_world(TABLE_WORLD_FAMILY, seed) for seed in range(1, 9)]
    for i in range(len(worlds)):
        for j in range(i + 1, len(worlds)):
            assert worlds[i] != worlds[j]
    # And the divergence is in the layout, not just the recorded seed label.
    xs = {config.resources[0].x for config in worlds}
    assert len(xs) == len(worlds)


def test_different_families_give_different_worlds_at_same_seed():
    seed = 1234
    baseline = generate_world(TABLE_WORLD_FAMILY, seed)
    variants = [
        WorldFamilyConfig(layout_mode="clustered"),
        WorldFamilyConfig(resource_count=30),
        WorldFamilyConfig(hazard_count=12),
        WorldFamilyConfig(max_move_distance=0.6),
        WorldFamilyConfig(sensor_radius=6.0),
        WorldFamilyConfig(resource_energy=15.0),
        WorldFamilyConfig(width=30.0, height=15.0),
    ]
    for family in variants:
        assert generate_world(family, seed) != baseline, family


def test_env_runs_generated_worlds_without_any_adapter():
    """The frozen ViabilityEnv consumes family worlds through its normal
    constructor — this is the whole integration story of docs/31 §5."""
    family = WorldFamilyConfig(
        family_id="h2-smoke",
        layout_mode="clustered",
        resource_count=26,
        hazard_count=10,
        hazard_damage=15.0,
        max_move_distance=0.7,
        sensor_radius=3.0,
    )
    for seed in (0, 7, 450_000):
        env = build_env(family, seed)
        result = None
        controller = _DrunkController(seed)
        observation = env.reset()
        for _ in range(120):
            if not observation.alive:
                break
            result = env.step(controller.act(observation))
            observation = result.observation
            assert 0.0 <= observation.energy <= family.max_energy
            assert 0.0 <= observation.integrity <= family.max_integrity
            assert 0.0 <= observation.position[0] <= family.width
            assert 0.0 <= observation.position[1] <= family.height
        assert result is not None  # the rollout actually ran

    episode = run_episode(
        build_env(family, 450_001), _DrunkController(450_001), horizon=250
    )
    assert episode.seed == 450_001
    assert episode.steps <= 250


def test_clustered_layout_is_actually_clustered():
    """Relative, self-computing check: clustered families must pack resources
    tighter than the uniform family on the same seeds (docs/31 §3 layout axis)."""

    def mean_nearest(mode: str, seeds) -> float:
        family = WorldFamilyConfig(layout_mode=mode, resource_count=24, hazard_count=0)
        values = [
            world_summary(generate_world(family, seed))["resource_nearest_neighbor_mean"]
            for seed in seeds
        ]
        return sum(values) / len(values)

    seeds = list(range(60))
    clustered = mean_nearest("clustered", seeds)
    uniform = mean_nearest("uniform", seeds)
    assert clustered < uniform


def test_family_space_invariants_hold_across_the_declared_space():
    """Every family in the legal ranges must produce worlds honouring the
    placement contract: margin box, min separation, start-clear radius, unique
    ids, per-family resource charge."""
    families = [
        TABLE_WORLD_FAMILY,
        WorldFamilyConfig(family_id="tiny", width=10.0, height=10.0, start_position=(5.0, 5.0),
                          resource_count=40, hazard_count=20, min_separation=0.5),
        WorldFamilyConfig(family_id="dense", resource_count=200, hazard_count=100,
                          min_separation=0.0, start_clear_radius=0.0),
        WorldFamilyConfig(family_id="tight-clusters", layout_mode="clustered",
                          resource_count=60, resource_cluster_count=16,
                          resource_cluster_spread=0.0, hazard_count=16,
                          hazard_cluster_count=16, hazard_cluster_spread=0.5,
                          min_separation=0.3),
        WorldFamilyConfig(family_id="wide", width=60.0, height=60.0,
                          resource_count=150, hazard_count=50),
        WorldFamilyConfig(family_id="no-margin", placement_margin=0.0, min_separation=0.2),
        WorldFamilyConfig(family_id="no-clear", start_clear_radius=0.0,
                          resource_count=10, hazard_count=50),
    ]
    for family in families:
        for seed in (0, 1, 2, 3, 4):
            config = generate_world(family, seed)
            margin = family.placement_margin
            points = [(r.x, r.y) for r in config.resources] + [
                (h.x, h.y) for h in config.hazards
            ]
            for x, y in points:
                assert margin <= x <= family.width - margin
                assert margin <= y <= family.height - margin
            for i, a in enumerate(points):
                assert all(math.dist(a, b) >= family.min_separation - 1e-9 for b in points[:i])
                assert math.dist(a, family.start_position) >= family.start_clear_radius - 1e-9
            resource_ids = [r.entity_id for r in config.resources]
            hazard_ids = [h.entity_id for h in config.hazards]
            assert len(set(resource_ids)) == len(resource_ids)
            assert len(set(hazard_ids)) == len(hazard_ids)
            assert all(r.energy == family.resource_energy for r in config.resources)
            assert config.forage_energy_gain == family.resource_energy
            # actual counts never exceed the target
            assert len(config.resources) <= family.resource_count
            assert len(config.hazards) <= family.hazard_count


def test_target_counts_reachable_in_normal_conditions():
    """Saturation is allowed by the contract but must not silently bite at
    ordinary densities: at table-world-like settings the target is met exactly."""
    family = WorldFamilyConfig(resource_count=60, hazard_count=20)
    config = generate_world(family, 0)
    assert len(config.resources) == 60
    assert len(config.hazards) == 20
    # Degenerate path keeps make_world's break-on-failure semantics: this is the
    # constant that makes it call-for-call identical.
    assert PLACEMENT_ATTEMPTS == 200


def test_empty_world_family_is_valid_and_runnable():
    family = WorldFamilyConfig(family_id="void", resource_count=0, hazard_count=0)
    config = generate_world(family, 0)
    assert config.resources == () and config.hazards == ()
    env = ViabilityEnv(config)
    observation = env.reset()
    assert observation.alive
    episode = run_episode(env, _DrunkController(0), horizon=60)
    # The walker dies of pure passive+move drain (nothing to eat, nothing that
    # hurts), never eats, never takes damage — the world runs, it is just bare.
    assert not episode.survived
    assert episode.energy == 0.0
    assert episode.resources_consumed == 0
    assert episode.damage_taken == 0.0
    assert episode.steps < 60


@pytest.mark.parametrize(
    "kwargs",
    [
        {"width": 5.0},
        {"height": 100.0},
        {"resource_count": -1},
        {"resource_count": 201},
        {"hazard_count": 101},
        {"hazard_count": 1.5},
        {"min_separation": -0.1},
        {"min_separation": 6.0},
        {"placement_margin": -0.5},
        {"placement_margin": 5.0, "width": 10.0, "height": 10.0},  # no interior
        {"start_clear_radius": 15.0, "width": 10.0, "height": 10.0,
         "start_position": (5.0, 5.0)},  # infeasible: nothing placeable
        {"layout_mode": "spiral"},
        {"resource_cluster_count": 0},
        {"resource_cluster_count": 17},
        {"resource_cluster_spread": -1.0},
        {"resource_energy": 0.5},
        {"hazard_damage": -1.0},
        {"max_move_distance": 0.05},
        {"sensor_radius": 0.2},
        {"sensor_noise_std": 3.0},
        {"interaction_radius": 0.05},
        {"initial_energy": 101.0},
        {"max_energy": 40.0},
        {"initial_energy": 80.0, "max_energy": 60.0},
        {"initial_integrity": 5.0},
        {"initial_integrity": 90.0, "max_integrity": 50.0},
        {"passive_energy_cost": -0.1},
        {"move_energy_cost": 9.0},
        {"rest_energy_gain": -2.0},
        {"provenance": "oracle"},
        {"family_id": ""},
    ],
)
def test_family_validation_rejects_out_of_range(kwargs):
    with pytest.raises(ValueError):
        WorldFamilyConfig(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"resource_regen_rate": 0.5},
        {"depletion_mode": "graded"},
        {"hazard_temporal_mode": "flickering"},
    ],
)
def test_v0_scope_guards_reject_unimplemented_physics(kwargs):
    """docs/31 §6: within-episode dynamics are declared in the family space but
    need settlement physics v0 does not have; they must fail loudly, not fall
    back to table physics with the parameters silently ignored."""
    with pytest.raises(ValueError, match="v0"):
        WorldFamilyConfig(**kwargs)


def test_v0_scope_guards_accept_degenerate_dynamics():
    # The table-world dynamics values are exactly the legal v0 values.
    WorldFamilyConfig(resource_regen_rate=0.0, depletion_mode="one_shot",
                      hazard_temporal_mode="static")


def test_family_json_roundtrip_and_digest_guard():
    family = WorldFamilyConfig(
        family_id="round-trip", layout_mode="clustered", resource_count=18,
        hazard_count=5, sensor_radius=5.0, provenance="llm",
    )
    text = family_to_json(family)
    rebuilt = family_from_json(text, verify_digest=family_digest(family))
    assert rebuilt == family
    assert family_digest(family) != family_digest(TABLE_WORLD_FAMILY)

    tampered = text.replace('"resource_count":18', '"resource_count":19')
    with pytest.raises(ValueError, match="digest mismatch"):
        family_from_json(tampered, verify_digest=family_digest(family))
    with pytest.raises(ValueError, match="unknown world-family fields"):
        family_from_json('{"not_a_field": 1}')


def test_generate_world_rejects_non_integer_seed():
    with pytest.raises(TypeError):
        generate_world(TABLE_WORLD_FAMILY, "7")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        generate_world(TABLE_WORLD_FAMILY, True)  # type: ignore[arg-type]


def test_world_summary_matches_config_and_family():
    family = WorldFamilyConfig(family_id="summary-probe", resource_energy=30.0)
    config = generate_world(family, 42)
    summary = world_summary(config, family)
    assert summary["family_id"] == "summary-probe"
    assert summary["family_digest"] == family_digest(family)
    assert summary["resource_count"] == len(config.resources)
    assert summary["hazard_count"] == len(config.hazards)
    assert summary["total_food_energy"] == 30.0 * len(config.resources)
    assert summary["resource_density"] == pytest.approx(
        len(config.resources) / (config.width * config.height)
    )


# -- seed-segment ledger guard (docs/31 §8; docs/23 §3: no overlap, register
#    before use). Sources for each allocated band are in the tuples; if a new
#    allocation ever collides with the H2 proposal, this test fails before any
#    experiment can silently share a band.

ALLOCATED_SEED_SEGMENTS = (
    # (name, first, last, source)
    ("clean formal", 0, 79, "docs/09 §4 / perturbations.SEED_BANDS"),
    ("held-out", 80, 119, "docs/09 §4"),
    ("p_resource_layout", 500, 579, "perturbations.SEED_BANDS"),
    ("p_dynamics", 600, 679, "perturbations.SEED_BANDS"),
    ("p_vision", 700, 779, "perturbations.SEED_BANDS"),
    ("p_hazard", 800, 879, "perturbations.SEED_BANDS"),
    ("p_body", 900, 979, "perturbations.SEED_BANDS"),
    ("baseline B training", 1_000, 8_999, "perturbations.py module comment"),
    ("Q validation", 20_000, 20_009, "scripts/pilot_calibration.py"),
    ("p_scarcity", 50_000, 50_079, "perturbations.SEED_BANDS"),
    ("baseline C training", 100_000, 107_999, "perturbations.py module comment"),
    ("plan validation", 200_000, 200_009, "scripts/pilot_calibration.py"),
    ("step B probe", 410_000, 410_079, "scripts/phase2_step_b_online_benefit.py"),
    ("step B probe smoke", 410_900, 410_902, "scripts/phase2_step_b_online_benefit.py"),
    ("step B continuation clean", 420_000, 429_999, "scripts/phase2_step_b_online_benefit.py"),
    ("step B switch p_dynamics", 430_000, 439_999, "scripts/phase2_step_b_online_benefit.py"),
    ("step B fidelity probe", 440_000, 440_079, "scripts/phase2_step_b_online_benefit.py"),
    ("step B fidelity smoke", 440_900, 440_902, "scripts/phase2_step_b_online_benefit.py"),
    ("neural training domain", 500_000, 599_999, "scripts/neural_train.py seed_base=500_000"),
    ("v4 pilot", 660_000, 660_019, "scripts/merge_episodic_v4_pilot.py"),
    ("v4 pilot target", 661_000, 661_019, "scripts/merge_episodic_v4_pilot.py"),
    ("v4 formal", 670_000, 670_239, "scripts/episodic_v4_formal_merge.py"),
    ("v4 formal target", 671_000, 671_239, "scripts/episodic_v4_formal_merge.py"),
    ("v5 training", 680_000, 699_999, "docs/30 §3"),
    ("v5 target", 701_000, 720_999, "docs/30 §3"),
    ("retest", 900_000, 901_009, "docs/23 §6"),
    ("candidate training", 1_000_000, 1_999_999, "perturbations.py comment / docs/23 §6"),
    ("candidate calibration", 2_000_000, 2_000_029, "scripts/pilot_calibration.py"),
)

# H2 proposal (docs/31 §8). NOT yet registered: per docs/23 §3 these bands may
# only be used after the pre-registration file is written and registered.
H2_PROPOSED_SEGMENTS = (
    ("h2 development/pilot", 450_000, 450_999),
    ("h2 seen families formal", 451_000, 453_999),
    ("h2 unseen family B formal", 455_000, 455_999),
    ("h2 unseen family C formal", 456_000, 456_999),
)


def test_h2_seed_proposal_never_overlaps_allocated_bands():
    for h2_name, lo, hi in H2_PROPOSED_SEGMENTS:
        for name, first, last, _source in ALLOCATED_SEED_SEGMENTS:
            assert hi < first or last < lo, (
                f"H2 band {h2_name} [{lo}, {hi}] overlaps {name} [{first}, {last}]"
            )
