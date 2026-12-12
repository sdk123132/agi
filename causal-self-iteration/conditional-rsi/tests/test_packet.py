import pytest

from conditional_receiver.packet import CANDIDATE_ORDER, InheritancePacket, source_packet


def test_source_packet_prior_and_serialization():
    packet = source_packet()
    assert packet.top_prior() == "affine"
    data = packet.to_dict()
    assert set(data) == {
        "version", "candidate_priors", "ambiguity_policy", "probe_policy",
        "probe_budget", "probe_grid", "source_worlds", "failure_notes",
        "tiebreak_order",
    }
    assert "target" not in data
    assert "heldout" not in data
    assert data["tiebreak_order"] == []


def test_packet_rejects_unknown_candidate():
    with pytest.raises(ValueError):
        InheritancePacket("v", {"offset": 1, "affine": 1, "bogus": 1})


def test_packet_rejects_negative_or_nan_prior():
    with pytest.raises(ValueError):
        InheritancePacket("v", {"offset": 0, "affine": -1, "quadratic_unit": 1})
    with pytest.raises(ValueError):
        InheritancePacket("v", {"offset": 0, "affine": float("nan"), "quadratic_unit": 1})


def test_packet_rejects_empty_grid_and_bad_budget():
    with pytest.raises(ValueError):
        InheritancePacket("v", {"offset": 0, "affine": 1, "quadratic_unit": 1}, probe_grid=())
    with pytest.raises(ValueError):
        InheritancePacket("v", {"offset": 0, "affine": 1, "quadratic_unit": 1}, probe_budget=-1)


def test_top_prior_is_deterministic_on_tie():
    packet = InheritancePacket("v", {"offset": 1, "affine": 1, "quadratic_unit": 1})
    assert packet.top_prior() == "offset" == CANDIDATE_ORDER[0]