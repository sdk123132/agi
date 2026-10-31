import pytest

from episodic_fixtures import config, key, key_payload, source
from viability_agi.episodic_types import (
    EpisodeKey,
    canonical_digest,
    config_from_dict,
    config_to_dict,
    deterministic_atom_id,
)


def test_episode_key_rejects_absolute_coordinates_and_extra_fields():
    payload = key_payload()
    payload["x"] = 12.5
    with pytest.raises(ValueError, match="unknown fields"):
        EpisodeKey.from_dict(payload)


def test_episode_key_rejects_free_form_feature_smuggling():
    payload = key_payload()
    payload["features"] = {"relative_position": [1.0, 2.0]}
    with pytest.raises(ValueError, match="unknown fields"):
        EpisodeKey.from_dict(payload)


def test_episode_key_round_trip_is_field_identical():
    assert EpisodeKey.from_dict(key_payload()) == key()


def test_config_round_trip_and_unknown_field_rejection():
    original = config()
    assert config_from_dict(config_to_dict(original)) == original
    payload = config_to_dict(original)
    payload["absolute_world_coordinates"] = [0.0, 0.0]
    with pytest.raises(ValueError, match="unknown fields"):
        config_from_dict(payload)


def test_atom_id_is_deterministic_and_bound_to_source_and_key():
    original = source()
    first = deterministic_atom_id(original, key())
    assert first == deterministic_atom_id(original, key())
    assert len(first) == 64
    changed = source()
    object.__setattr__(changed, "source_event_id", changed.source_event_id + 1)
    assert deterministic_atom_id(changed, key()) != first


def test_canonical_digest_does_not_depend_on_mapping_insertion_order():
    assert canonical_digest({"b": 2, "a": 1}) == canonical_digest({"a": 1, "b": 2})
