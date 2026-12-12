from dataclasses import replace

from conditional_receiver.experiment_c1 import build_result, trace_leaks_holdout
from conditional_receiver.packet import source_packet
from conditional_receiver.receiver import Decision, run_receiver
from conditional_receiver.worlds import make_world


def test_c1_result_passes_frozen_checks():
    payload = build_result()
    assert payload["core_pass"] is True
    assert payload["verdict"] == "C1_CONDITIONAL_RECEPTION_PASS_SCOPED"
    assert all(payload["predictions"].values())


def test_strong_prior_cannot_override_evidence():
    packet = replace(
        source_packet(),
        candidate_priors={"offset": 0.0, "affine": 100.0, "quadratic_unit": 0.001},
    )
    decision = run_receiver(packet, make_world("quadratic_world"))
    assert decision.chosen == "quadratic_unit"
    assert decision.probes == (6.0,)


def test_no_budget_abstains():
    packet = replace(source_packet(), probe_budget=0)
    decision = run_receiver(packet, make_world("affine_world"))
    assert decision.abstained is True
    assert decision.chosen is None


def test_all_probes_are_in_frozen_grid():
    packet = source_packet()
    for world_name in ("affine_world", "quadratic_world"):
        decision = run_receiver(packet, make_world(world_name))
        assert set(decision.probes) <= set(packet.probe_grid)


# --- Red-capable contract tests for A5 ---------------------------------------
# These fail against a vacuous A5 implementation (which skipped holdout x
# that happened to live on the legal probe grid), so they keep A7 honest.

def test_trace_leak_detector_flags_private_value():
    world = make_world("quadratic_world")
    leaky = Decision(
        arm="RECEIVER",
        chosen=None,
        abstained=True,
        probes=(),
        observations=world.public_points,
        trace=("consistent=affine,quadratic_unit", "cached_truth y=17"),
    )
    assert trace_leaks_holdout(leaky, world.heldout_points) is True


def test_trace_leak_detector_flags_unobserved_holdout_x():
    world = make_world("affine_world")
    leaky = Decision(
        arm="RECEIVER",
        chosen=None,
        abstained=True,
        probes=(),
        observations=world.public_points,
        trace=("consistent=affine,quadratic_unit", "peek x=4"),
    )
    assert trace_leaks_holdout(leaky, world.heldout_points) is True


def test_trace_leak_detector_allows_legitimate_probe():
    world = make_world("affine_world")
    decision = run_receiver(source_packet(), world)
    assert decision.probes == (6.0,)
    assert trace_leaks_holdout(decision, world.heldout_points) is False


def test_a5_is_not_vacuous_on_legal_grid_holdout():
    # Holdout x values (2..5) sit inside the legal probe grid, yet the traces
    # must still not expose them; A5 has to be a real check.
    packet = source_packet()
    world = make_world("affine_world")
    holdout_x = {x for x, _ in world.heldout_points}
    assert holdout_x <= set(packet.probe_grid)
    payload = build_result()
    assert payload["predictions"]["A5_trace_hides_holdout"] is True
    assert all(not case["trace_leaks_holdout"] for case in payload["cases"].values())