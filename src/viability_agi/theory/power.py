"""How precise can a claim be, given a band budget?

The repository has been quoting band counts without a formula for them.  The decomposition is
the standard one for a two-level design: blocks nest inside bands, bands are the outer unit.

    Var(estimate) = tau^2 / k  +  sigma^2 / (k * m)

with ``tau`` the between-band SD, ``sigma`` the within-band block SD, ``k`` bands of ``m``
blocks.  Everything else here is that formula solved for a different unknown.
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


def bands_needed(target_half_width: float, m: int, sigma: float, tau: float = 0.0,
                 z: float = Z95, kmax: int = 10_000) -> int:
    """Smallest k whose 95% half-width is at or below the target.

    With tau > 0 there is a floor: no number of bands buys precision below ``z * tau``.
    """
    if target_half_width <= 0:
        raise ValueError("target must be positive")
    if tau > 0 and z * tau >= target_half_width:
        raise ValueError("target below the heterogeneity floor (z * tau); more bands cannot "
                         "reach it")
    for k in range(1, kmax + 1):
        if mde(k, m, sigma, tau, z) <= target_half_width:
            return k
    raise ValueError("kmax too small for this target")


def blocks_needed(target_half_width: float, k: int, sigma: float, tau: float = 0.0,
                  z: float = Z95, mmax: int = 10_000_000) -> int:
    """Smallest m inside each band; with tau > 0 there is again a floor."""
    if k < 1:
        raise ValueError("k must be positive")
    if tau > 0 and z * tau / k ** 0.5 >= target_half_width:
        raise ValueError("target below the heterogeneity floor; more blocks cannot reach it")
    for m in range(1, mmax + 1):
        if mde(k, m, sigma, tau, z) <= target_half_width:
            return m
    raise ValueError("mmax too small for this target")
