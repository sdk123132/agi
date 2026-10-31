"""Standard-library statistics shared by the registered comparison scripts.

Extracted verbatim from ``scripts/run_candidate_ablation.py`` so that the phase-0
comparison and the phase-1 perturbation suite test with one implementation
instead of two copies. Nothing here reads the environment or an agent: every
function takes plain lists/ints and returns plain numbers.
"""

from __future__ import annotations

import math
import random
import statistics


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the regularized incomplete beta (Lentz's method)."""
    tiny, epsilon, steps = 1e-300, 3e-12, 300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = tiny if abs(d) < tiny else 1.0 / d
    h = d
    for m in range(1, steps + 1):
        m2 = 2 * m
        for numerator in (
            m * (b - m) * x / ((qam + m2) * (a + m2)),
            -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2)),
        ):
            d = 1.0 + numerator * d
            d = tiny if abs(d) < tiny else d
            c = 1.0 + numerator / c
            c = tiny if abs(c) < tiny else c
            d = 1.0 / d
            h *= d * c
        if abs(d * c - 1.0) < epsilon:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def welch_t(left: list[float], right: list[float]) -> dict[str, float]:
    na, nb = len(left), len(right)
    ma, mb = statistics.fmean(left), statistics.fmean(right)
    va, vb = statistics.variance(left), statistics.variance(right)
    standard_error = math.sqrt(va / na + vb / nb)
    if standard_error == 0.0:
        return {"t": 0.0, "df": 0.0, "p": 1.0, "difference": 0.0}
    t = (ma - mb) / standard_error
    df = (va / na + vb / nb) ** 2 / (
        (va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)
    )
    return {
        "t": round(t, 4),
        "df": round(df, 2),
        "p": _betainc(df / 2.0, 0.5, df / (df + t * t)),
        "difference": round(ma - mb, 3),
    }


def permutation_p(left: list[float], right: list[float], resamples: int = 10_000) -> float:
    observed = abs(statistics.fmean(left) - statistics.fmean(right))
    pooled = list(left) + list(right)
    size = len(left)
    rng = random.Random(20_241_031)
    at_least = 0
    for _ in range(resamples):
        rng.shuffle(pooled)
        if abs(statistics.fmean(pooled[:size]) - statistics.fmean(pooled[size:])) >= observed:
            at_least += 1
    return (at_least + 1) / (resamples + 1)


def fisher_greater(a1: int, n1: int, a2: int, n2: int) -> float:
    total, successes, draws = n1 + n2, a1 + a2, n1
    denominator = math.comb(total, draws)
    tail = sum(
        math.comb(successes, x) * math.comb(total - successes, draws - x)
        for x in range(a1, min(successes, draws) + 1)
    )
    return min(1.0, tail / denominator)


def mann_whitney(left: list[float], right: list[float]) -> dict[str, float]:
    combined = sorted([(value, 0) for value in left] + [(value, 1) for value in right])
    ranks = [0.0] * len(combined)
    index = 0
    tie_term = 0
    while index < len(combined):
        stop = index
        while stop + 1 < len(combined) and combined[stop + 1][0] == combined[index][0]:
            stop += 1
        average = (index + stop) / 2.0 + 1.0
        for position in range(index, stop + 1):
            ranks[position] = average
        size = stop - index + 1
        tie_term += size ** 3 - size
        index = stop + 1
    n1, n2 = len(left), len(right)
    rank_sum = sum(rank for rank, (_, label) in zip(ranks, combined) if label == 0)
    u = rank_sum - n1 * (n1 + 1) / 2.0
    total = n1 + n2
    variance = n1 * n2 / 12.0 * ((total + 1) - tie_term / (total * (total - 1)))
    if variance <= 0.0:
        return {"u": round(u, 3), "p": 1.0}
    z = (u - n1 * n2 / 2.0) / math.sqrt(variance)
    return {"u": round(u, 3), "p": math.erfc(abs(z) / math.sqrt(2.0))}


def holm(entries: dict[str, float]) -> dict[str, float]:
    ordered = sorted(entries.items(), key=lambda item: item[1])
    count = len(ordered)
    adjusted: dict[str, float] = {}
    previous = 0.0
    for position, (label, p) in enumerate(ordered):
        value = min(1.0, p * (count - position))
        previous = max(previous, value)
        adjusted[label] = previous
    return adjusted
