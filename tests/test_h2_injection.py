"""Contract tests for the H2 ``--world-family`` injection point (docs/34 §2.2).

Four properties are load-bearing and each has a dedicated test:

1. **Default-path regression** — with no factory the collector is the
   registered behaviour bit for bit: ``ViabilityEnv(make_world(seed))``,
   ``seed += 1_000`` per episode end, unbounded (docs/34 §2.2-1/-5). Verified
   against locally built worlds, float for float, including the reset rows.
2. **Family path** — a loaded family file drives the worker through
   ``build_env(families[seed % k], seed)``; the worker's worlds are bit-identical
   to parent-side generation, and the seed sequence advances by 1 inside the
   registered band with wrap-around at the top (docs/34 §2.2-2/-5, §8.1 D2).
3. **Anti-tamper** — the materialized docs/34 §2.1 family files digest to the
   registered values character for character, MANIFEST.json agrees, and the
   loader refuses tampered, unregistered, or non-rule families outright
   (docs/34 §2.2-3, §6-2/-3).
4. **Determinism** — the same ``(family, seed)`` rebuilds a world whose first
   observation is bit-identical, in-process and across the spawn boundary.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from viability_agi.episode import make_world
from viability_agi.neural.encoding import encode_observation
from viability_agi.neural.parallel_runner import (
    DEFAULT_TRAIN_SEED_BAND,
    REGISTERED_H2_FAMILY_DIGESTS,
    FamilyWorldFactory,
    ParallelCollector,
    _advance_seed,
    _sensed,
    load_world_family_file,
)
from viability_agi.environment import ViabilityEnv
from viability_agi.world_families import build_env, family_digest, family_from_json, family_to_json, generate_world

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FAMILY_DIR = PROJECT_ROOT / "configs" / "h2_families"

# docs/34 §2.1: the unique frozen family set, materialized byte-exact under
# configs/h2_families/ (file content == the canonical family JSON, so the file
# SHA-256 equals the family digest).
FAMILY_FILES = {
    "s1.json": "h2-seen-s1-sparse-uniform",
    "s2.json": "h2-seen-s2-rich-clustered",
    "s3.json": "h2-seen-s3-small-sharp",
    "s4.json": "h2-seen-s4-hostile-body",
    "b.json": "h2-unseen-b-clustered-oasis",
    "c.json": "h2-unseen-c-wide-hostile",
}


def _encoded_reset(seed: int, family=None) -> tuple:
    """The worker's ready-state rows, rebuilt locally: (vec, energy,
    integrity, alive, seed, sensed) for the world a factory would build."""
    config = generate_world(family, seed) if family is not None else make_world(seed)
    observation = ViabilityEnv(config).reset()
    vec = np.asarray(encode_observation(observation), dtype=np.float64)
    return vec, observation.energy, observation.integrity, observation.alive, seed, _sensed(observation)


def _assert_ready_state(collector: ParallelCollector, seeds, family=None):
    for slot, seed in enumerate(seeds):
        vec, energy, integrity, alive, _seed, sensed = _encoded_reset(seed, family)
        assert collector.last_seed[slot] == seed
        got_vec, got_energy, got_integrity, got_alive = collector.current[slot]
        assert np.array_equal(got_vec, vec)  # bit for bit
        assert got_energy == energy and got_integrity == integrity and got_alive == alive
        assert collector.sensed[slot] == sensed


# -- 3. anti-tamper: the frozen family set ------------------------------------


@pytest.mark.parametrize("filename", sorted(FAMILY_FILES))
def test_family_files_are_byte_exact_and_digest_to_the_registered_value(filename):
    raw = (FAMILY_DIR / filename).read_bytes()
    family = family_from_json(raw.decode("utf-8"))
    assert family.family_id == FAMILY_FILES[filename]
    digest = family_digest(family)
    # The file IS the canonical family_to_json string, byte for byte — so the
    # file SHA-256 and the family digest are the same number (docs/34 §2.1).
    assert raw.decode("utf-8") == family_to_json(family)
    assert digest == REGISTERED_H2_FAMILY_DIGESTS[family.family_id]
    assert hashlib.sha256(raw).hexdigest() == digest


def test_manifest_agrees_with_files_and_registered_digests():
    manifest = json.loads((FAMILY_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    assert "唯一冻结家族集" in manifest["role"] and "docs/34" in manifest["role"]
    entries = {entry["file"]: entry for entry in manifest["families"]}
    assert set(entries) == set(FAMILY_FILES)  # exactly the six frozen files
    for filename, family_id in FAMILY_FILES.items():
        entry = entries[filename]
        assert entry["family_id"] == family_id
        raw = (FAMILY_DIR / filename).read_bytes()
        assert entry["digest"] == family_digest(family_from_json(raw.decode("utf-8")))
        assert entry["digest"] == REGISTERED_H2_FAMILY_DIGESTS[family_id]
        assert hashlib.sha256(raw).hexdigest() == entry["digest"]


def test_loader_accepts_the_materialized_family_file():
    loaded = load_world_family_file(FAMILY_DIR / "s1.json")
    assert [family.family_id for family in loaded.families] == [FAMILY_FILES["s1.json"]]
    assert loaded.seed_band == DEFAULT_TRAIN_SEED_BAND
    assert loaded.seed_advance == 1  # docs/34 §8.1 D2
    assert hashlib.sha256((FAMILY_DIR / "s1.json").read_bytes()).hexdigest() == loaded.sha256
    env = loaded.factory(451_000)
    assert isinstance(env, ViabilityEnv)
    assert env.config == generate_world(loaded.families[0], 451_000)


def test_loader_accepts_the_schema_v0_wrapper(tmp_path):
    s1_text = (FAMILY_DIR / "s1.json").read_text(encoding="utf-8")
    s2_text = (FAMILY_DIR / "s2.json").read_text(encoding="utf-8")
    wrapper = {
        "config_version": 1,
        "seed_band": [451_000, 453_999],
        "seed_advance": 1,
        "families": [s1_text, s2_text],
        "assignment": "seed_mod_k",
    }
    path = tmp_path / "h2_seen_wrapper.json"
    path.write_text(json.dumps(wrapper), encoding="utf-8")
    loaded = load_world_family_file(path)
    assert [family.family_id for family in loaded.families] == [
        FAMILY_FILES["s1.json"],
        FAMILY_FILES["s2.json"],
    ]
    assert loaded.seed_band == (451_000, 453_999) and loaded.seed_advance == 1
    # seed_mod_k assignment: seed -> families[seed % k]
    assert loaded.factory(451_000).config == generate_world(loaded.families[0], 451_000)
    assert loaded.factory(451_001).config == generate_world(loaded.families[1], 451_001)


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda text: text.replace('"resource_count":8', '"resource_count":9'), "digest"),
        (lambda text: text.replace("h2-seen-s1-sparse-uniform", "h2-not-registered"), "registered H2 family set"),
        (lambda text: text.replace('"provenance":"rule"', '"provenance":"llm"'), "digest"),
    ],
)
def test_loader_refuses_tampered_or_unregistered_families(tmp_path, mutate, match):
    path = tmp_path / "tampered.json"
    path.write_text(mutate((FAMILY_DIR / "s1.json").read_text(encoding="utf-8")), encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        load_world_family_file(path)


@pytest.mark.parametrize(
    "wrapper",
    [
        {"config_version": 2, "seed_band": [1, 2], "seed_advance": 1,
         "families": ["{}"], "assignment": "seed_mod_k"},
        {"config_version": 1, "seed_band": [1, 2], "seed_advance": 1,
         "families": ["{}"], "assignment": "round_robin"},
        {"config_version": 1, "seed_band": [1, 2], "seed_advance": 0,
         "families": ["{}"], "assignment": "seed_mod_k"},
        {"config_version": 1, "seed_band": [2, 1], "seed_advance": 1,
         "families": ["{}"], "assignment": "seed_mod_k"},
        {"config_version": 1, "seed_band": [1, 2], "seed_advance": 1,
         "families": [], "assignment": "seed_mod_k"},
        {"config_version": 1, "seed_band": [1], "seed_advance": 1,
         "families": ["{}"], "assignment": "seed_mod_k"},
    ],
)
def test_loader_refuses_malformed_wrappers(tmp_path, wrapper):
    path = tmp_path / "bad_wrapper.json"
    path.write_text(json.dumps(wrapper), encoding="utf-8")
    with pytest.raises(ValueError):
        load_world_family_file(path)


def test_loader_refuses_non_family_json(tmp_path):
    path = tmp_path / "not_a_family.json"
    path.write_text('{"something": "else"}', encoding="utf-8")
    with pytest.raises(ValueError, match="not a family config file"):
        load_world_family_file(path)


def test_factory_is_pure_data_and_picklable():
    import pickle

    factory = load_world_family_file(FAMILY_DIR / "s1.json").factory
    clone = pickle.loads(pickle.dumps(factory))  # spawn ships exactly this
    assert clone.family_jsons == factory.family_jsons
    assert clone.family_digests == factory.family_digests
    # The unpickled factory still rebuilds digest-verified families its side.
    assert clone(451_000).config == factory(451_000).config


# -- seed advancement (docs/34 §2.2-5) ----------------------------------------


def test_advance_seed_default_is_the_registered_behaviour():
    # No band: the registered pre-H2 advance, unbounded (+1 000 per episode).
    assert _advance_seed(500_000, 1_000, None) == 501_000
    assert _advance_seed(500_001, 1_000, None) == 501_001
    assert _advance_seed(503_999, 1_000, None) == 504_999  # no wrap without a band


def test_advance_seed_wraps_inside_the_registered_band():
    band = (451_000, 453_999)
    assert _advance_seed(451_000, 1, band) == 451_001
    assert _advance_seed(453_998, 1, band) == 453_999
    assert _advance_seed(453_999, 1, band) == 451_000  # the wrap
    # A full cycle visits every seed of the band exactly once and returns.
    seed, visited = 451_000, set()
    for _ in range(3_000):
        seed = _advance_seed(seed, 1, band)
        visited.add(seed)
    assert seed == 451_000 and len(visited) == 3_000
    # A larger advance wraps consistently too: 453 999 + 4 000 lands 1 000
    # past two full wraps.
    assert _advance_seed(453_999, 4_000, band) == 451_999


# -- 1. default-path regression: bit-for-bit make_world -----------------------
#
# Protocol timing note (v2 wire protocol): a worker that ends its episode in
# round k sends the reset row tagged with round k's sequence, and the parent
# adopts it at the START of round k+1's drain. So with horizon=1 (every round
# ends the episode) round k's transitions start from the reset observation of
# the world that round k-1's reset row installed — every deterministic row is
# checked below against locally built worlds, bit for bit.


def test_default_collector_is_bit_for_bit_the_registered_behaviour():
    worlds, base = 2, 500_000
    collector = ParallelCollector(worlds, max_move=1.0, world_seed_base=base, horizon=1)
    try:
        # Ready rows: exactly ViabilityEnv(make_world(base + worker_id)).reset().
        _assert_ready_state(collector, [base + slot for slot in range(worlds)])
        # Round 1: transitions leave from the same locally built reset rows.
        transitions = collector.step_round()
        assert len(transitions) == worlds
        for slot, (obs, _action, _next_obs, _hidden) in enumerate(transitions):
            local_vec = _encoded_reset(base + slot)[0]
            assert np.array_equal(obs, local_vec)
        assert collector.last_seed == [base + slot for slot in range(worlds)]
        # Round 2: the reset rows drain — seeds advanced by the registered
        # 1 000, and the new episode's first transition starts from the reset
        # observation of the advanced world, again bit-identical.
        transitions = collector.step_round()
        assert len(transitions) == worlds
        for slot, (obs, _action, _next_obs, _hidden) in enumerate(transitions):
            local_vec = _encoded_reset(base + slot + 1_000)[0]
            assert np.array_equal(obs, local_vec)
        assert collector.last_seed == [base + slot + 1_000 for slot in range(worlds)]
    finally:
        collector.close()


def test_explicit_make_world_factory_equals_the_default_path():
    base = 450_000
    collector = ParallelCollector(1, max_move=1.0, world_seed_base=base, horizon=1, world_factory=make_world)
    try:
        _assert_ready_state(collector, [base])
        transitions = collector.step_round()
        assert np.array_equal(transitions[0][0], _encoded_reset(base)[0])
        transitions = collector.step_round()
        assert np.array_equal(transitions[0][0], _encoded_reset(base + 1_000)[0])
        assert collector.last_seed == [base + 1_000]  # registered +1 000 advance
    finally:
        collector.close()


def test_collector_refuses_arbitrary_callables():
    with pytest.raises(TypeError, match="pure data"):
        ParallelCollector(1, max_move=1.0, world_factory=lambda seed: ViabilityEnv(make_world(seed)))


# -- 2. family path: worker steps generated worlds, advance=1, wrap -----------


def test_family_collector_matches_parent_side_generation_and_advances_by_one():
    loaded = load_world_family_file(FAMILY_DIR / "s1.json")
    family = loaded.families[0]
    base = 451_000
    collector = ParallelCollector(
        2,
        max_move=1.0,
        world_seed_base=base,
        horizon=1,
        world_factory=loaded.factory,
        seed_advance=loaded.seed_advance,
        seed_band=loaded.seed_band,
    )
    try:
        _assert_ready_state(collector, [base + slot for slot in range(2)], family=family)
        # Round 1: the family worlds are alive, steppable, and bit-identical
        # to parent-side generation.
        transitions = collector.step_round()
        assert len(transitions) == 2
        for slot, (obs, _action, _next_obs, _hidden) in enumerate(transitions):
            local_vec = _encoded_reset(base + slot, family=family)[0]
            assert np.array_equal(obs, local_vec)
        assert collector.last_seed == [base, base + 1]
        # Round 2: the reset rows drain — seed_advance=1 inside the band
        # (docs/34 §2.2-5), and the fresh worlds again match parent-side
        # generation bit for bit.
        transitions = collector.step_round()
        assert len(transitions) == 2
        for slot, (obs, _action, _next_obs, _hidden) in enumerate(transitions):
            local_vec = _encoded_reset(base + slot + 1, family=family)[0]
            assert np.array_equal(obs, local_vec)
        assert collector.last_seed == [base + 1, base + 2]
    finally:
        collector.close()


def test_family_collector_wraps_back_to_the_band_start():
    loaded = load_world_family_file(FAMILY_DIR / "b.json")
    family = loaded.families[0]
    band = loaded.seed_band
    collector = ParallelCollector(
        2,
        max_move=1.0,
        world_seed_base=band[1] - 1,  # the two workers start on the band's last seeds
        horizon=1,
        world_factory=loaded.factory,
        seed_advance=loaded.seed_advance,
        seed_band=band,
    )
    try:
        _assert_ready_state(collector, [band[1] - 1, band[1]], family=family)
        # Round 1 transitions still run on the starting worlds.
        transitions = collector.step_round()
        for slot, (obs, _action, _next_obs, _hidden) in enumerate(transitions):
            assert np.array_equal(obs, _encoded_reset(band[1] - 1 + slot, family=family)[0])
        # Round 2: the reset rows drain. Worker 0 steps to band[1]; worker 1
        # steps past band[1] and wraps to band[0] (docs/34 §2.2-5).
        transitions = collector.step_round()
        for slot, seed in enumerate([band[1], band[0]]):
            assert np.array_equal(transitions[slot][0], _encoded_reset(seed, family=family)[0])
        assert collector.last_seed == [band[1], band[0]]
        # Round 3: both workers continue from the band start.
        transitions = collector.step_round()
        for slot, seed in enumerate([band[0], band[0] + 1]):
            assert np.array_equal(transitions[slot][0], _encoded_reset(seed, family=family)[0])
        assert collector.last_seed == [band[0], band[0] + 1]
    finally:
        collector.close()


def test_family_assignment_is_seed_mod_k():
    """seed_mod_k assignment is a pure function of the seed (docs/34 §2.2-2):
    the K=4 seen-set wrapper maps 451 000..451 003 onto S1..S4 in order."""
    texts = [(FAMILY_DIR / name).read_text(encoding="utf-8") for name in ("s1.json", "s2.json", "s3.json", "s4.json")]
    families = [family_from_json(text) for text in texts]
    for offset in range(4):
        seed = 451_000 + offset
        assert families[seed % 4] is families[offset]
        assert generate_world(families[seed % 4], seed) == generate_world(families[offset], seed)


# -- 4. determinism: same (family, seed) -> bit-identical first observation ---


@pytest.mark.parametrize("filename", sorted(FAMILY_FILES))
def test_same_family_and_seed_rebuild_a_bit_identical_first_observation(filename):
    family = family_from_json((FAMILY_DIR / filename).read_text(encoding="utf-8"))
    for seed in (451_000, 455_000):
        first = build_env(family, seed)
        second = build_env(family, seed)
        assert first.config == second.config
        obs1, obs2 = first.reset(), second.reset()
        assert dataclasses.asdict(obs1) == dataclasses.asdict(obs2)
        assert repr(obs1) == repr(obs2)  # same floats, same order, byte for byte
        assert np.array_equal(
            np.asarray(encode_observation(obs1), dtype=np.float64),
            np.asarray(encode_observation(obs2), dtype=np.float64),
        )
