"""How precise can a claim be, given a band budget?

The repository has been quoting band counts without a formula for them.  The decomposition is
the standard one for a two-level design: blocks nest inside bands, bands are the outer unit.

    Var(estimate) = tau^2 / k  +  sigma^2 / (k * m)

with ``tau`` the between-band SD, ``sigma`` the within-band block SD, ``k`` bands of ``m``
blocks.  Everything else here is that formula solved for a different unknown.

Two questions are easy to confuse, and docs/830 separates them on the owner's ruling (A):

  1. **the mean over k bands** -- governed by the variance above; it goes to zero as k grows;
  2. **one new band, not yet sampled** -- its effect is drawn ~ N(0, tau^2), so its 95%
     half-width is ``z * tau`` no matter how many bands were already measured.

The formula answers (1).  ``bands_needed`` / ``blocks_needed`` refuse targets below the
answer to (2), because a budget large enough to pin the mean still does not pin a single new
band.  The wording in this module follows docs/830; the arithmetic is unchanged from
docs/799-801.
"""

from __future__ import annotations

Z95 = 1.96


def se_of_estimate(k: int, m: int, sigma: float, tau: float = 0.0) -> float:
    if k < 1 or m < 1:
        raise ValueError("k and m must be positive")
    return (tau ** 2 / k + sigma ** 2 / (k * m)) ** 0.5


def mde(k: int, m: int, sigma: float, tau: float = 0.0, z: float = Z95) -> float:
    """Smallest effect the design can resolve, as a 95% half-width."""
    return z * se_of_estimate(k, m, sigma, tau)


def prediction_floor(tau: float, z: float = Z95) -> float:
    """95% half-width of one NEW band's own effect: ``z * tau``.

    This is not a floor on the precision of a mean over k bands - that one keeps falling as
    k grows.  It is the precision with which a single unsampled band can be predicted, and it
    is what makes a target below ``z * tau`` unattainable for a prediction claim (docs/830,
    owner ruling A on the docs/801 contradiction).
    """
    return z * tau


def bands_needed(target_half_width: float, m: int, sigma: float, tau: float = 0.0,
                 z: float = Z95, kmax: int = 10_000) -> int:
    """Smallest k whose 95% half-width **of the mean** is at or below the target.

    This answers the mean question, subject to the new-band question being answerable at all:
    with tau > 0 the target must exceed ``z * tau``, otherwise no number of bands buys it,
    because more bands sharpen the mean and not the next band's own draw.
    """
    if target_half_width <= 0:
        raise ValueError("target must be positive")
    if tau > 0 and prediction_floor(tau, z) >= target_half_width:
        raise ValueError("target below the heterogeneity floor (z * tau); more bands cannot "
                         "reach it")
    for k in range(1, kmax + 1):
        if mde(k, m, sigma, tau, z) <= target_half_width:
            return k
    raise ValueError("kmax too small for this target")


def blocks_needed(target_half_width: float, k: int, sigma: float, tau: float = 0.0,
                  z: float = Z95, mmax: int = 10_000_000) -> int:
    """Smallest m inside each band, again for the mean, and again bounded by the new-band floor.

    The floor here is ``z * tau / sqrt(k)``: adding blocks sharpens both the mean and the
    estimate of this run's band-level mean, but it still cannot make one unsampled band's own
    effect predictable beyond its spread.
    """
    if k < 1:
        raise ValueError("k must be positive")
    if tau > 0 and prediction_floor(tau, z) / k ** 0.5 >= target_half_width:
        raise ValueError("target below the heterogeneity floor; more blocks cannot reach it")
    for m in range(1, mmax + 1):
        if mde(k, m, sigma, tau, z) <= target_half_width:
            return m
    raise ValueError("mmax too small for this target")
