from conditional_receiver.packet import source_packet
from conditional_receiver.receiver import decision_fit, run_naive, run_old, run_receiver
from conditional_receiver.worlds import make_world


def test_old_abstains_on_ambiguity_and_uses_conservative_fallback():
    decision = run_old(make_world("affine_world"))
    assert decision.abstained is True
    assert decision.chosen is None
    assert decision.probes == ()
    assert decision_fit(decision, make_world("affine_world")).candidate == "quadratic_unit"


def test_naive_uses_source_prior_without_probe():
    packet = source_packet()
    decision = run_naive(packet, make_world("quadratic_world"))
    assert decision.chosen == "affine"
    assert decision.abstained is False
    assert decision.probes == ()


def test_receiver_probes_and_selects_true_family():
    packet = source_packet()
    for world_name, expected in (("affine_world", "affine"), ("quadratic_world", "quadratic_unit")):
        world = make_world(world_name)
        decision = run_receiver(packet, world)
        assert decision.chosen == expected
        assert decision.abstained is False
        assert decision.probes == (6.0,)
        assert any("probe x=6" in line for line in decision.trace)


def test_receiver_abstains_without_probe_budget():
    packet = source_packet()
    from dataclasses import replace
    no_budget = replace(packet, probe_budget=0)
    decision = run_receiver(no_budget, make_world("affine_world"))
    assert decision.abstained is True
    assert decision.chosen is None
    assert decision.probes == ()