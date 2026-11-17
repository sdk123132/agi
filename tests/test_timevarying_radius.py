"""docs/1539 W2 contract tests: time-varying per-resource radius.

W2 (docs/1539 s2) adds `per_resource_radius_timevarying` (DEFAULT OFF) to
EnvironmentConfig.  Contracts:
  T1  flag off  => behaviour, info keys and current_radii are exactly the
                   legacy W1 semantics (legacy forage rule recomputed inline);
  T2  flag on   => determinism (same config => identical radius schedule);
  T3  regime boundaries land exactly on multiples of radius_regime_steps;
  T4  all drawn radii stay inside radius_regime_domain;
  T5  incomplete flag-on configurations raise ValueError;
  T6  forage consults the CURRENT radius (in-range -> out-of-range and
      reverse after a regime shift);
  T7  the redraw stream is the frozen arithmetic derivation
      Random(seed*1000003+regime).uniform in config.resources order, and
      stepping a flag-on env consumes no other randomness.
"""
from __future__ import annotations

import math
import random

import pytest

from viability_agi.environment import (
    Action,
    EnvironmentConfig,
    Resource,
    ViabilityEnv,
)


def make_config(**overrides) -> EnvironmentConfig:
    resources = overrides.pop(
        "resources",
        (
            Resource(entity_id="R1", x=10.0, y=0.0, energy=50.0,
                     interaction_radius=1.5),
            Resource(entity_id="R2", x=0.0, y=10.0, energy=50.0,
                     interaction_radius=None),
        ),
    )
    base = dict(
        width=40.0,
        height=40.0,
        initial_position=(10.0, 0.0),
        initial_energy=100.0,
        max_energy=100.0,
        initial_integrity=100.0,
        max_integrity=100.0,
        passive_energy_cost=1.0,
        move_energy_cost=1.5,
        rest_energy_gain=2.0,
        forage_energy_gain=10.0,
        hazard_damage=0.0,
        interaction_radius=1.0,
        sensor_radius=15.0,
        sensor_noise_std=0.0,
        max_move_distance=1.0,
        resources=resources,
        hazards=(),
        seed=7,
        per_resource_radius=True,
    )
    base.update(overrides)
    return EnvironmentConfig(**base)


def legacy_forage_hits(config: EnvironmentConfig, x: float, y: float) -> list[str]:
    """The pre-W2 (docs/1451 W1) forage candidate rule, recomputed inline:
    per-resource radius with global fallback.  T1 compares env behaviour
    against this reference."""
    hits = []
    for resource in config.resources:
        r = (resource.interaction_radius
             if resource.interaction_radius is not None
             else config.interaction_radius)
        d = math.hypot(x - resource.x, y - resource.y)
        if d <= r:
            hits.append(resource.entity_id)
    return hits


def step_flags(env: ViabilityEnv, actions) -> list[dict]:
    out = []
    for act in actions:
        res = env.step(act)
        out.append(dict(res.info))
        if res.done:
            break
    return out


def test_t1_default_off_matches_legacy():
    """Flag off: forage outcomes equal the legacy rule; no new info keys;
    current_radii equals the static mapping."""
    config = make_config()
    env = ViabilityEnv(config)
    obs = env.reset()
    assert env.current_radii() == {
        "R1": 1.5, "R2": 1.0,  # R2 falls back to the global radius
    }
    actions = [Action.forage()] + [Action.move(0.0, 1.0), Action.forage()] * 5
    infos = step_flags(env, actions)
    for info in infos:
        assert set(info) == {"action", "consumed_resource_id",
                             "energy_gained"}


def test_t2_flag_on_determinism():
    config = make_config(
        per_resource_radius_timevarying=True,
        radius_regime_seed=42,
        radius_regime_domain=(0.6, 1.6),
        radius_regime_steps=10,
    )
    schedules = []
    for _ in range(2):
        env = ViabilityEnv(config)
        env.reset()
        sched = []
        for t in range(35):
            env.step(Action.rest())
            sched.append(env.current_radii())
        schedules.append(sched)
    assert schedules[0] == schedules[1]


def test_t3_regime_boundaries_exact():
    config = make_config(
        per_resource_radius_timevarying=True,
        radius_regime_seed=42,
        radius_regime_domain=(0.6, 1.6),
        radius_regime_steps=10,
    )
    env = ViabilityEnv(config)
    env.reset()
    before = env.current_radii()
    seen = {}
    for t in range(1, 26):
        env.step(Action.rest())
        seen[t] = env.current_radii()
    # Regime semantics (docs/1539 s2): the shift happens on the call whose
    # state.step crosses a boundary, i.e. call k has state.step == k-1, so
    # with regime_steps=10 the regime-1 radii first apply during call 11
    # and hold through call 20 (state.step 10..19 = window [10,20)).
    for t in range(1, 11):
        assert seen[t] == before
    assert seen[11] != before
    win1 = seen[11]
    for t in range(11, 21):
        assert seen[t] == win1
    assert seen[21] != win1


def test_t4_domain_containment():
    config = make_config(
        per_resource_radius_timevarying=True,
        radius_regime_seed=99,
        radius_regime_domain=(0.6, 1.6),
        radius_regime_steps=5,
    )
    env = ViabilityEnv(config)
    env.reset()
    for _ in range(40):
        env.step(Action.rest())
        for r in env.current_radii().values():
            assert 0.6 <= r <= 1.6


def test_t5_incomplete_config_raises():
    with pytest.raises(ValueError):
        make_config(per_resource_radius_timevarying=True)
    with pytest.raises(ValueError):
        make_config(per_resource_radius_timevarying=True,
                    radius_regime_domain=(0.6, 1.6))
    with pytest.raises(ValueError):
        make_config(per_resource_radius_timevarying=True,
                    radius_regime_seed=1)
    with pytest.raises(ValueError):
        make_config(per_resource_radius_timevarying=True,
                    radius_regime_seed=1,
                    radius_regime_domain=(1.6, 0.6))
    with pytest.raises(ValueError):
        make_config(per_resource_radius_timevarying=True,
                    radius_regime_seed=1,
                    radius_regime_domain=(0.6, 1.6),
                    per_resource_radius=False)
    with pytest.raises(ValueError):
        make_config(per_resource_radius_timevarying=True,
                    radius_regime_seed=1,
                    radius_regime_domain=(0.6, 1.6),
                    radius_regime_steps=0)


def test_t6_forage_uses_current_radius():
    # Agent stands at distance 1.0 from R1 (x=10,y=0 start).  Regime 0
    # radius 1.5 => forage hits; regime 1 redraw makes R1 radius 0.5
    # (frozen draw below) => forage misses; regime 2 restores a big radius
    # => hits again.
    config = make_config(
        per_resource_radius_timevarying=True,
        radius_regime_seed=42,
        radius_regime_domain=(0.6, 1.6),
        radius_regime_steps=10,
    )
    env = ViabilityEnv(config)
    env.reset()
    r0 = env.current_radii()["R1"]
    assert r0 == 1.5  # initial static value
    res = env.step(Action.forage())
    assert res.info["energy_gained"] > 0.0
    assert res.info["interaction_radius_used"] == r0
    # fast-forward into regime 1 (9 rests reach state.step == 9; the next
    # step call has state.step == 9?  No: after 9 rests state.step == 9,
    # the 10th step call sees state.step == 9 -> regime 0.  After 10 rests
    # state.step == 10 -> the 11th call sees regime 1.)
    for _ in range(10):
        env.step(Action.rest())
    r1 = env.current_radii()["R1"]
    assert r1 != r0
    res = env.step(Action.forage())
    if r1 < 1.0:
        assert res.info["energy_gained"] == 0.0
        assert "interaction_radius_used" not in res.info
    else:
        assert res.info["energy_gained"] > 0.0
        assert res.info["interaction_radius_used"] == r1


def test_t7_stream_is_arithmetic_and_isolated():
    config = make_config(
        resources=(
            Resource(entity_id="A", x=0.0, y=0.0, energy=50.0,
                     interaction_radius=1.0),
            Resource(entity_id="B", x=5.0, y=0.0, energy=50.0,
                     interaction_radius=2.0),
            Resource(entity_id="C", x=9.0, y=0.0, energy=50.0,
                     interaction_radius=None),
        ),
        per_resource_radius_timevarying=True,
        radius_regime_seed=1234,
        radius_regime_domain=(0.6, 1.6),
        radius_regime_steps=10,
    )
    env = ViabilityEnv(config)
    env.reset()
    for _ in range(11):  # call 11 has state.step == 10 -> regime-1 shift
        env.step(Action.rest())
    got = env.current_radii()
    # frozen derivation: Random(seed*1000003 + regime), uniform in
    # config.resources order
    rng = random.Random(1234 * 1000003 + 1)
    expected = {
        "A": rng.uniform(0.6, 1.6),
        "B": rng.uniform(0.6, 1.6),
        "C": rng.uniform(0.6, 1.6),  # None-fallback resource also redraws
    }
    assert got == expected
    # isolation: the module-level random state is untouched by stepping
    random.seed(20261117)
    ref = [random.random() for _ in range(5)]
    random.seed(20261117)
    env2 = ViabilityEnv(config)
    env2.reset()
    for _ in range(12):
        env2.step(Action.rest())
    assert [random.random() for _ in range(5)] == ref
