import pytest

from conditional_receiver.worlds import (
    all_fits,
    consistent_fits,
    fit_candidate,
    make_world,
    max_disagreement_probe,
    mae,
)


def test_two_public_points_are_ambiguous_for_affine_and_quadratic():
    for name in ("affine_world", "quadratic_world"):
        world = make_world(name)
        fits = all_fits(world.public_points)
        consistent = consistent_fits(world.public_points)
        assert [fit.candidate for fit in consistent] == ["affine", "quadratic_unit"]


def test_candidates_reproduce_their_true_world():
    affine_fit = fit_candidate("affine", make_world("affine_world").public_points)
    quadratic_fit = fit_candidate("quadratic_unit", make_world("quadratic_world").public_points)
    assert affine_fit is not None and quadratic_fit is not None
    assert mae(affine_fit, make_world("affine_world").heldout_points) == 0.0
    assert mae(quadratic_fit, make_world("quadratic_world").heldout_points) == 0.0


def test_max_disagreement_probe_is_legal_and_maximal():
    world = make_world("affine_world")
    consistent = consistent_fits(world.public_points)
    x = max_disagreement_probe(consistent, world.probe_grid, {p[0] for p in world.public_points})
    assert x == 6.0


def test_illegal_probe_is_rejected():
    world = make_world("affine_world")
    with pytest.raises(ValueError):
        world.query(99.0)