"""Contract tests for the L1 ``--train-perturbation`` injection (docs/42 §3).

Four properties are load-bearing and each has a dedicated test:

1. **Perturbed path** — a ``PerturbationWorldFactory`` builds worlds that are
   bit-identical to the direct ``ViabilityEnv(perturb(name, make_world(seed)))``
   construction (config, reset observation, stepped observation), and a
   factory-driven collector reproduces them across the spawn boundary while
   the seed sequence keeps the registered ``+1_000`` advance wrapped inside
   the L1 training band 735 000-757 999 (docs/42 §3).
2. **Default-path regression** — with no factory the collector is still the
   registered clean-world behaviour bit for bit (``ViabilityEnv(make_world(seed))``,
   ``seed += 1_000``, unbounded) and arbitrary callables stay refused.
3. **Pure data** — the factory pickles across the spawn boundary and the
   unpickled clone rebuilds identical worlds.

Vacuity note (docs/25 §1 encoding): the reset vector encodes only the body
state plus visible entities, and the registered start-clear radius keeps every
resource and hazard out of sensor range at step 0 — so reset vectors coincide
ACROSS seeds. World identity is therefore asserted on the full config and on
STEPPED observations (which expose the layout through newly visible entities),
never on the reset vector alone.
"""

from __future__ import annotations

import dataclasses
import pickle

import numpy as np
import pytest

from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world
from viability_agi.neural.encoding import action_set, encode_observation
from viability_agi.neural.parallel_runner import (
    DEFAULT_SEED_ADVANCE,
    L1_TRAIN_SEED_BAND,
    ParallelCollector,
    PerturbationWorldFactory,
    _advance_seed,
    _sensed,
)
from viability_agi.perturbations import perturb

ACTIONS = action_set(1.0)  # the collector's action set, max_move=1.0
FIXED_ACTION_INDEX = 3  # a fixed move direction: the stepped rows stay predictable


def _world_config(name: str | None, seed: int):
    config = make_world(seed)
    return config if name is None else perturb(name, config)


def _vec(observation) -> np.ndarray:
    return np.asarray(encode_observation(observation), dtype=np.float64)


def _reset_rows(name: str | None, seed: int) -> tuple:
    """The worker's ready-state rows, rebuilt locally: (vec, energy,
    integrity, alive, sensed) for the world a factory would build."""
    observation = ViabilityEnv(_world_config(name, seed)).reset()
    return (
        _vec(observation),
        observation.energy,
        observation.integrity,
        observation.alive,
        _sensed(observation),
    )


def _assert_ready_state(collector: ParallelCollector, name: str | None, seeds):
    for slot, seed in enumerate(seeds):
        vec, energy, integrity, alive, sensed = _reset_rows(name, seed)
        assert collector.last_seed[slot] == seed
        got_vec, got_energy, got_integrity, got_alive = collector.current[slot]
        assert np.array_equal(got_vec, vec)  # bit for bit
        assert got_energy == energy and got_integrity == integrity and got_alive == alive
        assert collector.sensed[slot] == sensed


def _run_collector_against_local_replay(
    name: str | None,
    base: int,
    rounds: int,
    n_worlds: int = 2,
    seed_advance: int = DEFAULT_SEED_ADVANCE,
    seed_band: tuple[int, int] | None = None,
    world_factory=None,
):
    """Drive a horizon-1 collector with a fixed action and check every row
    against a locally replayed worker: per round, the transition is
    (reset obs of seed, action, stepped obs of seed) and the episode then
    ends, advancing the seed exactly as the worker does (docs/34 §2.2-5).
    Returns the collector (closed) after asserting ``last_seed``."""
    if world_factory is None:
        world_factory = (
            PerturbationWorldFactory(name) if name is not None else None
        )
    collector = ParallelCollector(
        n_worlds,
        max_move=1.0,
        world_seed_base=base,
        horizon=1,
        world_factory=world_factory,
        seed_advance=seed_advance,
        seed_band=seed_band,
    )
    try:
        collector.policy_indices = (
            lambda observations, world_seeds, sensed: (
                [FIXED_ACTION_INDEX] * len(observations),
                None,
            )
        )
        seeds = [base + slot for slot in range(n_worlds)]
        for round_index in range(rounds):
            transitions = collector.step_round()
            assert len(transitions) == n_worlds
            for slot, seed in enumerate(seeds):
                env = ViabilityEnv(_world_config(name, seed))
                obs = env.reset()
                result = env.step(ACTIONS[FIXED_ACTION_INDEX])
                got_obs, got_action, got_next, _hidden = transitions[slot]
                assert got_action == FIXED_ACTION_INDEX
                assert np.array_equal(got_obs, _vec(obs))  # bit for bit
                # The stepped observation exposes the world layout: a wrong
                # or unperturbed world cannot produce these floats.
                assert np.array_equal(got_next, _vec(result.observation))
            # Episode end (horizon=1): the worker advances every seed exactly
            # as _advance_seed does — the reset rows drain next round.
            seeds = [_advance_seed(seed, seed_advance, seed_band) for seed in seeds]
        # Protocol timing (v2 wire protocol): round N's reset row is adopted
        # during round N+1's drain, so after N rounds the parent has advanced
        # exactly N-1 times — the Nth reset row is still queued.
        expected_last = [base + slot for slot in range(n_worlds)]
        for _ in range(rounds - 1):
            expected_last = [_advance_seed(seed, seed_advance, seed_band) for seed in expected_last]
        assert collector.last_seed == expected_last
    finally:
        collector.close()
    return expected_last  # the seeds the final round ran on (and last_seed)


# -- 1a. factory-built env == direct perturb construction, bit for bit ----------


@pytest.mark.parametrize("seed", [735_000, 735_095, 640_000])
@pytest.mark.parametrize("name", ["p_dynamics", "p_vision", "p_hazard", "clean"])
def test_factory_env_matches_direct_perturb_build_bit_for_bit(name, seed):
    factory = PerturbationWorldFactory(name)
    built = factory(seed)
    direct = ViabilityEnv(perturb(name, make_world(seed)))
    assert built.config == direct.config  # full layout, entity for entity
    obs_b, obs_d = built.reset(), direct.reset()
    assert dataclasses.asdict(obs_b) == dataclasses.asdict(obs_d)
    assert repr(obs_b) == repr(obs_d)  # same floats, same order, byte for byte
    assert np.array_equal(_vec(obs_b), _vec(obs_d))
    # The stepped observation is layout-sensitive (new entities come into
    # sensor range), so this pair of assertions is not vacuous.
    result_b = built.step(ACTIONS[FIXED_ACTION_INDEX])
    result_d = direct.step(ACTIONS[FIXED_ACTION_INDEX])
    assert dataclasses.asdict(result_b.observation) == dataclasses.asdict(result_d.observation)
    assert np.array_equal(_vec(result_b.observation), _vec(result_d.observation))


def test_perturbed_world_configs_differ_across_seeds():
    """Guards the whole file against the reset-vector coincidence: the world
    LAYOUT itself must move with the seed even where the reset vector does not."""
    for name in ("p_dynamics", "p_vision", "p_hazard"):
        assert PerturbationWorldFactory(name)(735_000).config != PerturbationWorldFactory(name)(735_001).config


def test_factory_refuses_unregistered_names():
    with pytest.raises(ValueError, match="unknown perturbation family"):
        PerturbationWorldFactory("p_nonexistent")


# -- 1b. the collector runs the factory across spawn, +1 000 advance -----------


def test_perturbed_collector_matches_parent_side_and_advances_by_one_thousand():
    # Two rounds on the band's first seeds: every row bit-identical to the
    # local replay, and the registered +1 000 advance (docs/42 §3).
    seeds = _run_collector_against_local_replay(
        "p_dynamics", 735_000, rounds=2, seed_advance=DEFAULT_SEED_ADVANCE,
        seed_band=L1_TRAIN_SEED_BAND,
    )
    assert seeds == [736_000, 736_001]


def test_perturbed_seed_sequence_wraps_at_the_band_hard_upper_bound():
    # The two workers start on the band's last seeds; the +1 000 advance wraps
    # to lo + 998 / lo + 999 (docs/42 §3: 757 999 is a hard upper bound).
    seeds = _run_collector_against_local_replay(
        "p_dynamics", L1_TRAIN_SEED_BAND[1] - 1, rounds=2,
        seed_advance=DEFAULT_SEED_ADVANCE, seed_band=L1_TRAIN_SEED_BAND,
    )
    lo = L1_TRAIN_SEED_BAND[0]
    assert seeds == [lo + 998, lo + 999]


def test_advance_seed_l1_band_keeps_the_registered_advance():
    lo, hi = L1_TRAIN_SEED_BAND
    assert lo == 735_000 and hi == 757_999  # the registered docs/42 §3 band
    assert _advance_seed(735_000, 1_000, L1_TRAIN_SEED_BAND) == 736_000
    assert _advance_seed(757_000, 1_000, L1_TRAIN_SEED_BAND) == 735_000  # the wrap
    assert _advance_seed(hi, 1_000, L1_TRAIN_SEED_BAND) == lo + 999


# -- 2. default-path regression: bit-for-bit make_world ------------------------


def test_default_collector_is_bit_for_bit_the_registered_clean_world():
    # No factory: the registered clean-world behaviour, same fixed-action
    # replay discipline as the perturbed path — stepped rows included.
    seeds = _run_collector_against_local_replay(
        None, 640_000, rounds=2, seed_advance=DEFAULT_SEED_ADVANCE, seed_band=None,
    )
    assert seeds == [641_000, 641_001]  # registered +1 000 advance, unbounded


def test_collector_still_refuses_arbitrary_callables():
    with pytest.raises(TypeError, match="pure data"):
        ParallelCollector(1, max_move=1.0, world_factory=lambda seed: ViabilityEnv(make_world(seed)))


# -- 3. pure data: the factory pickles across the spawn boundary ----------------


def test_factory_is_pure_data_and_picklable():
    factory = PerturbationWorldFactory("p_dynamics")
    clone = pickle.loads(pickle.dumps(factory))  # spawn ships exactly this
    assert clone.name == factory.name
    # The unpickled factory rebuilds the identical perturbed world its side.
    assert clone(735_000).config == factory(735_000).config
    obs_c, obs_f = clone(735_000).reset(), factory(735_000).reset()
    assert dataclasses.asdict(obs_c) == dataclasses.asdict(obs_f)
    assert np.array_equal(_vec(obs_c), _vec(obs_f))
