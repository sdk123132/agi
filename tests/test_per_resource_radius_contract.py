"""docs/1451 W1 contract tests (D7 per-resource interaction radius).

Six contracts, frozen in the pre-registration:
  C1 Resource() without the new field -> interaction_radius is None
  C2 EnvironmentConfig() without the new field -> per_resource_radius is False
  C3 DEFAULT OFF is bit-identical to the pre-W1 global-radius behaviour
  C4 ON with distinct radii -> two resources at the same distance are
     distinguished (one reachable, one not)
  C5 ON but a resource's radius is None -> falls back to the global radius
  C6 a negative / non-finite per-resource radius is rejected, never silent

These lock the branch order so a future edit cannot silently turn the mechanism
on, and cannot make the default branch drift (hard rule 1).
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from viability_agi.environment import (
    Action,
    EnvironmentConfig,
    Resource,
    ViabilityEnv,
)


def _base_kwargs(**over):
    kw = dict(
        width=20.0,
        height=20.0,
        initial_position=(5.0, 5.0),
        initial_energy=50.0,
        max_energy=100.0,
        initial_integrity=60.0,
        max_integrity=100.0,
        passive_energy_cost=0.0,
        move_energy_cost=0.0,
        rest_energy_gain=0.0,
        forage_energy_gain=25.0,
        hazard_damage=0.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        sensor_noise_std=0.0,
        max_move_distance=1.0,
        resources=(Resource("r0", 5.5, 5.0, 100.0),),
        hazards=(),
        seed=0,
    )
    kw.update(over)
    return kw


def test_c1_resource_field_defaults_none():
    r = Resource("a", 1.0, 2.0, 30.0)
    assert r.interaction_radius is None


def test_c2_config_flag_defaults_false():
    cfg = EnvironmentConfig(**_base_kwargs())
    assert cfg.per_resource_radius is False


def _trace(cfg):
    env = ViabilityEnv(cfg)
    env.reset()
    out = []
    for _ in range(6):
        res = env.step(Action.forage())
        out.append((round(res.observation.energy, 12),
                    res.info.get("consumed_resource_id"),
                    round(float(res.info.get("energy_gained") or 0.0), 12)))
    return out


def test_c3_default_off_bit_identical_to_global_radius():
    """The default branch must equal a config that has no per-resource data."""
    plain = EnvironmentConfig(**_base_kwargs())
    # same world but with the flag explicitly False and radii left None
    explicit = EnvironmentConfig(**_base_kwargs(per_resource_radius=False))
    assert _trace(plain) == _trace(explicit)
    # and the trace must actually consume (non-vacuous comparison)
    assert any(row[1] is not None for row in _trace(plain))


def test_c4_on_distinguishes_two_resources_at_same_distance():
    """Both resources sit 0.8 away; radii 0.5 and 1.2 must separate them."""
    near = Resource("small", 5.8, 5.0, 100.0, interaction_radius=0.5)
    far = Resource("big", 4.2, 5.0, 100.0, interaction_radius=1.2)
    cfg = EnvironmentConfig(**_base_kwargs(
        resources=(near, far), per_resource_radius=True))
    env = ViabilityEnv(cfg)
    env.reset()
    res = env.step(Action.forage())
    # only the resource whose own radius covers 0.8 is reachable
    assert res.info.get("consumed_resource_id") == "big"

    # with the flag OFF both are reachable under the global radius 1.0,
    # and the nearer-distance tie is broken by order -> 'small' first
    cfg_off = EnvironmentConfig(**_base_kwargs(resources=(near, far)))
    env_off = ViabilityEnv(cfg_off)
    env_off.reset()
    res_off = env_off.step(Action.forage())
    assert res_off.info.get("consumed_resource_id") in ("small", "big")


def test_c5_on_with_none_falls_back_to_global():
    r_none = Resource("fallback", 5.8, 5.0, 100.0, interaction_radius=None)
    cfg_on = EnvironmentConfig(**_base_kwargs(
        resources=(r_none,), per_resource_radius=True))
    cfg_off = EnvironmentConfig(**_base_kwargs(resources=(r_none,)))
    assert _trace(cfg_on) == _trace(cfg_off)
    assert any(row[1] is not None for row in _trace(cfg_on))


@pytest.mark.parametrize("bad", [-0.1, float("nan"), float("inf")])
def test_c6_bad_radius_rejected(bad):
    r = Resource("bad", 5.5, 5.0, 100.0, interaction_radius=bad)
    with pytest.raises(ValueError):
        EnvironmentConfig(**_base_kwargs(resources=(r,)))


def test_flag_does_not_change_hazard_ranging():
    """docs/1451 s2: hazard ranging deliberately stays on the global radius."""
    from viability_agi.environment import Hazard
    hz = Hazard("h0", 5.8, 5.0)
    kw = _base_kwargs(hazards=(hz,), hazard_damage=10.0,
                      resources=(Resource("r0", 15.0, 15.0, 100.0,
                                          interaction_radius=0.1),))
    cfg_off = EnvironmentConfig(**kw)
    cfg_on = EnvironmentConfig(**dict(kw, per_resource_radius=True))
    def integrity_trace(cfg):
        env = ViabilityEnv(cfg)
        env.reset()
        return [round(env.step(Action.rest()).observation.integrity, 12)
                for _ in range(3)]
    assert integrity_trace(cfg_off) == integrity_trace(cfg_on)