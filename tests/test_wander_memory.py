"""docs/58 (charter queue 2) wander-memory tests.

The reform arm changes exactly one thing: when the wander fallback fires and
``wander_memory`` is on, the heading comes from the most confident believed
resource (remaining > 0, confidence >= trip_confidence; nearest breaks ties)
instead of the deterministic blind walk. Everything else — the visible-food
branch, the trip economics, the rest fallback, the docs/52 counter semantics
— must stay bit for bit. The switch-off path is the registered default: the
two new counters do not move at all, so a BASE arm's census stays directly
comparable with the published docs/52 table.

Beliefs used to reach the wander branch are seeded with remaining=12 at
distance 4 (trip threshold 2*2.5*4 + 5 = 25 > 12): affordable_meal rejects
them on cost, exactly the 62:1 wall of docs/52 — the wander fallback is the
only door a cost-rejected belief can act through, which is the mechanism this
reform opens.

The pure-memory tests need no torch; the full-dispatch and CLI-wiring tests
skip automatically where torch or the checkpoint is absent (server规程).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from viability_agi.environment import ObservedEntity, Observation
from viability_agi.neural.encoding import encode_observation
from viability_agi.neural.memory import SpatialMemory
from viability_agi.neural.reflex import REST_INDEX, sector_for


def _observation(x=0.0, y=0.0, energy=100.0, integrity=100.0, step=10, resources=()):
    return Observation(
        position=(x, y),
        energy=energy,
        integrity=integrity,
        step=step,
        alive=True,
        visible_resources=tuple(resources),
        visible_hazards=(),
    )


def _resource(entity_id, x, y, remaining=12.0):
    return ObservedEntity(
        entity_id=entity_id, kind="resource", x=x, y=y, remaining_energy=remaining
    )


def _seed_belief(memory: SpatialMemory, meal=(5.0, 9.0), position=(5.0, 5.0), remaining=12.0, step=0):
    """One believed meal seen at ``step`` (confidence 1.0 at that step), not
    visible later. Default remaining=12 sits below the distance-4 trip
    threshold (25) so the meal is cost-rejected and control reaches the
    wander fallback."""
    memory.observe(
        _observation(
            x=position[0], y=position[1], step=step,
            resources=(_resource("r1", meal[0], meal[1], remaining),),
        )
    )


def _blind_index(observation: Observation) -> int:
    """The registered blind-walk formula, computed from the encoding."""
    return int(np.asarray(encode_observation(observation))[36] * 300) % 8


def _wander_case(step=10, **observation_kwargs):
    """An observation with nothing visible and energy below the rest bar, plus
    its encoded vector — the exact preconditions of the wander fallback."""
    observation = _observation(step=step, **observation_kwargs)
    return observation, np.asarray(encode_observation(observation))


# -- the registered default path ---------------------------------------------


def test_default_flag_off_wander_is_bit_for_bit():
    memory = SpatialMemory()  # the registered default: guidance off
    assert memory.wander_memory is False
    _seed_belief(memory)
    observation, vec = _wander_case()
    # With a believed meal present the OLD code reached the same blind walk
    # (affordable_meal rejects it on cost): the flag-off path must return
    # exactly the registered formula.
    assert memory.desired_index(vec, observation.position) == _blind_index(observation)


def test_flag_off_new_counters_never_move():
    """BASE-census comparability: with the switch off, neither new counter
    increments — the seven docs/52 counters keep their exact semantics."""
    memory = SpatialMemory()
    _seed_belief(memory)
    for step in (0, 10, 123, 299):
        observation, vec = _wander_case(step=step)
        memory.desired_index(vec, observation.position)
    assert memory.branch_wander_fallback == 4
    assert memory.branch_affordable_called == 4
    assert memory.branch_memory_target_executed == 0  # cost-rejected, the docs/52 wall
    assert memory.branch_wander_memory_guided == 0
    assert memory.branch_wander_blind == 0


def test_flag_off_visible_food_and_rest_branches_unchanged():
    memory = SpatialMemory()
    # 1.5 world units out: beyond the forage threshold (0.12 normalized =
    # 0.48 world units) but well inside the sensor radius.
    observation = _observation(
        step=10, energy=100.0, resources=(_resource("r1", 1.5, 0.0),)
    )
    vec = np.asarray(encode_observation(observation))
    assert memory.desired_index(vec, observation.position) == sector_for(1.5, 0.0)
    assert memory.branch_visible_food_direct == 1
    assert memory.branch_wander_fallback == 0
    replete = _observation(step=11, energy=180.0)
    assert memory.desired_index(
        np.asarray(encode_observation(replete)), replete.position
    ) == REST_INDEX
    assert memory.branch_rest_fallback == 1
    assert memory.branch_wander_memory_guided == 0
    assert memory.branch_wander_blind == 0


def test_per_life_reset_wipes_the_new_counters():
    """docs/44 P0: the new counters are per-life state and must die with the
    life (reset() -> SpatialMemory.clear() -> reset_branch_counters)."""
    memory = SpatialMemory(wander_memory=True)
    _seed_belief(memory)
    observation, vec = _wander_case()
    memory.desired_index(vec, observation.position)
    assert memory.branch_wander_memory_guided == 1
    memory.clear()
    assert memory.branch_wander_memory_guided == 0
    assert memory.branch_wander_blind == 0
    assert memory.branch_wander_fallback == 0


# -- the reform path (flag on) -----------------------------------------------


def test_flag_on_heads_for_believed_meal():
    memory = SpatialMemory(wander_memory=True)
    meal = (5.0, 9.0)
    _seed_belief(memory, meal=meal)
    observation, vec = _wander_case()
    expected = sector_for(meal[0] - observation.position[0], meal[1] - observation.position[1])
    assert expected != _blind_index(observation)  # the reform genuinely differs here
    assert memory.desired_index(vec, observation.position) == expected
    assert memory.branch_wander_memory_guided == 1
    assert memory.branch_wander_blind == 0
    assert memory.branch_wander_fallback == 1


def test_flag_on_without_belief_keeps_the_blind_walk():
    memory = SpatialMemory(wander_memory=True)
    observation, vec = _wander_case()
    assert memory.desired_index(vec, observation.position) == _blind_index(observation)
    assert memory.branch_wander_memory_guided == 0
    assert memory.branch_wander_blind == 1


def test_wander_heading_filters_empty_and_stale_beliefs():
    memory = SpatialMemory(wander_memory=True)
    # A depleted belief (remaining 0) must never be a goal; a stale one
    # (confidence exp(-200/150) ~ 0.26 < trip_confidence) neither.
    _seed_belief(memory, meal=(3.0, 0.0), remaining=0.0)
    memory.observe(_observation(step=200))  # r1 absent now: confidence decays
    # The depleted belief stays in the map with remaining 0.0...
    assert any(remaining <= 0.0 for *_, remaining in memory._resources.values())
    observation, vec = _wander_case()
    assert memory.wander_heading(observation.position) is None
    assert memory.desired_index(vec, observation.position) == _blind_index(observation)
    assert memory.branch_wander_blind == 1


def test_wander_heading_takes_the_highest_confidence_belief():
    """The preregistered selection rule: the MOST CONFIDENT qualifying belief
    is the goal, even when a nearer belief also qualifies — the most recently
    seen belief is the least likely to have been eaten meanwhile. The two
    beliefs sit in different directions so the returned sector identifies the
    winner."""
    memory = SpatialMemory(wander_memory=True)
    _seed_belief(memory, meal=(2.0, 0.0), step=0)      # near-east, seen early -> decays
    memory.observe(
        _observation(step=45, resources=(_resource("r2", 0.0, 10.0),))  # far-north, fresh
    )
    observation, vec = _wander_case(step=50)
    # At step 50: near conf exp(-50/150) ~ 0.72, far conf exp(-5/150) ~ 0.97.
    # Both qualify (remaining 12 is cost-rejected at both distances), so the
    # heading must be the FAR but FRESH belief — nearest would pick the other.
    assert memory.wander_heading(observation.position) == sector_for(0.0, 10.0)
    assert sector_for(0.0, 10.0) != sector_for(2.0, 0.0)  # the two genuinely differ
    assert memory.desired_index(vec, observation.position) == sector_for(0.0, 10.0)
    assert memory.branch_wander_memory_guided == 1


def test_wander_heading_tie_breaks_to_the_nearest():
    """Equal confidence -> nearest qualifying belief (deterministic; the
    further entity_id tie-break is below that and needs equal positions)."""
    memory = SpatialMemory(wander_memory=True)
    memory.observe(
        _observation(
            step=0,
            resources=(
                _resource("r1", 10.0, 0.0),
                _resource("r2", 2.0, 0.0),
            ),
        )
    )
    observation, vec = _wander_case(step=0)  # both beliefs at confidence 1.0
    assert memory.wander_heading(observation.position) == sector_for(2.0, 0.0)
    assert memory.desired_index(vec, observation.position) == sector_for(2.0, 0.0)


def test_guided_and_blind_partition_the_wander_fallback():
    """The preregistered identity: guided + blind == wander_fallback, every
    call accounted for exactly once."""
    seeded = SpatialMemory(wander_memory=True)
    _seed_belief(seeded)
    empty = SpatialMemory(wander_memory=True)
    # Step 299 would age the belief below the confidence bar
    # (exp(-299/150) ~ 0.14 < 0.5), so the seeded memory only guides at
    # steps 0 and 64 — the identity must hold through that transition too.
    for step, memory in ((0, seeded), (5, empty), (64, seeded), (200, empty), (299, empty)):
        observation, vec = _wander_case(step=step)
        memory.desired_index(vec, observation.position)
    for memory in (seeded, empty):
        assert memory.branch_wander_memory_guided + memory.branch_wander_blind == (
            memory.branch_wander_fallback
        )
    assert seeded.branch_wander_memory_guided == 2
    assert empty.branch_wander_blind == 3


def test_trip_economics_branch_untouched_by_the_flag():
    """The 1.63% committed-expedition channel must be identical with and
    without the wander switch: same input, same output, same counters."""
    meal = (5.0, 9.0)
    outs = []
    for flag in (False, True):
        memory = SpatialMemory(wander_memory=flag)
        _seed_belief(memory, meal=meal, remaining=500.0)  # covers the trip
        observation, vec = _wander_case(step=0, x=5.0, y=5.0)  # the belief's anchor
        outs.append((memory.desired_index(vec, observation.position), dict(
            visible=memory.branch_visible_food_direct,
            called=memory.branch_affordable_called,
            executed=memory.branch_memory_target_executed,
            wander=memory.branch_wander_fallback,
            guided=memory.branch_wander_memory_guided,
        )))
    assert outs[0] == outs[1]
    assert outs[0][0] == sector_for(0.0, 4.0)  # the committed memory target
    assert outs[0][1]["executed"] == 1
    assert outs[0][1]["guided"] == 0  # the wander branch never fired


# -- full dispatch through the veto path (torch) ------------------------------


def test_full_dispatch_reform_differs_from_base_on_the_same_observation():
    pytest.importorskip("torch")
    from viability_agi.neural.individual import NeuralIndividual

    def run(flag):
        agent = NeuralIndividual(max_move=1.0, device="cpu", latent=8)
        agent.freeze()
        agent.veto_enabled = False  # isolate the proposal source
        agent.memory.wander_memory = flag
        _seed_belief(agent.memory, meal=(5.0, 9.0))
        # Step 11: the blind walk heads to sector 3 while the believed meal
        # sits at sector 2 — the two arms must genuinely disagree here.
        observation, _ = _wander_case(step=11, x=5.0, y=5.0)  # the belief's anchor
        return agent.constrained_choice_index(observation)

    base = run(False)
    reform = run(True)
    assert base == _blind_index(_observation(step=11, x=5.0, y=5.0))
    assert reform == sector_for(0.0, 4.0)  # straight at the believed meal
    assert base != reform


# -- CLI wiring (checkpoint-gated, server规程) --------------------------------


def test_cli_flag_reaches_protocol(tmp_path, monkeypatch):
    """--wander-memory arms the switch and is recorded in the summary
    protocol; the default run's protocol has no such key (byte-identical)."""
    pytest.importorskip("torch")
    from scripts import neural_eval

    checkpoint = (
        Path(__file__).resolve().parents[1] / "results" / "neural_train_mlp_v5" / "life.json"
    )
    if not checkpoint.exists():
        pytest.skip("neural checkpoint not present on this machine")

    def run_eval(out_name, extra_args):
        out = tmp_path / out_name
        monkeypatch.setattr(sys, "argv", [
            "neural_eval.py",
            "--checkpoint", str(checkpoint),
            "--conditions", "p_dynamics",
            "--n", "1",
            "--device", "cpu",
            "--out", str(out),
            *extra_args,
        ])
        neural_eval.main()
        return json.loads((out / "summary.json").read_text(encoding="utf-8"))

    armed = run_eval("armed", ["--proposal-source", "memory", "--wander-memory"])
    assert armed["protocol"]["wander_memory"] is True
    default = run_eval("default", ["--proposal-source", "memory"])
    assert "wander_memory" not in default["protocol"]
