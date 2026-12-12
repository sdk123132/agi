"""Deterministic candidate models and target worlds for C0."""
from __future__ import annotations

from dataclasses import dataclass
import math

CANDIDATE_ORDER: tuple[str, ...] = ("offset", "affine", "quadratic_unit")
TOL = 1e-9
Point = tuple[float, float]


@dataclass(frozen=True)
class Fit:
    candidate: str
    params: tuple[float, ...]
    residual: float

    def predict(self, x: float) -> float:
        if self.candidate == "offset":
            (c,) = self.params
            return c
        if self.candidate == "affine":
            a, b = self.params
            return a * x + b
        if self.candidate == "quadratic_unit":
            b, c = self.params
            return x * x + b * x + c
        raise ValueError(f"unknown candidate {self.candidate!r}")

    @property
    def exact(self) -> bool:
        return self.residual <= TOL


def _two_distinct(points: tuple[Point, ...]) -> tuple[Point, Point]:
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if abs(points[i][0] - points[j][0]) > TOL:
                return points[i], points[j]
    raise ValueError("need two points with distinct x")


def fit_candidate(candidate: str, points: tuple[Point, ...]) -> Fit | None:
    if not points:
        return None
    if candidate == "offset":
        c = sum(y for _, y in points) / len(points)
        params: tuple[float, ...] = (c,)
    elif candidate in {"affine", "quadratic_unit"}:
        if len(points) < 2:
            return None
        (x1, y1), (x2, y2) = _two_distinct(points)
        if candidate == "affine":
            a = (y2 - y1) / (x2 - x1)
            b = y1 - a * x1
            params = (a, b)
        else:
            # y = x^2 + b*x + c
            b = ((y2 - x2 * x2) - (y1 - x1 * x1)) / (x2 - x1)
            c = y1 - x1 * x1 - b * x1
            params = (b, c)
    else:
        raise ValueError(f"unknown candidate {candidate!r}")
    fit = Fit(candidate, params, 0.0)
    residual = sum(abs(fit.predict(x) - y) for x, y in points)
    return Fit(candidate, params, residual)


def all_fits(points: tuple[Point, ...]) -> tuple[Fit, ...]:
    fits: list[Fit] = []
    for candidate in CANDIDATE_ORDER:
        fit = fit_candidate(candidate, points)
        if fit is not None:
            fits.append(fit)
    return tuple(fits)


def consistent_fits(points: tuple[Point, ...]) -> tuple[Fit, ...]:
    return tuple(fit for fit in all_fits(points) if fit.exact)


def max_disagreement_probe(
    fits: tuple[Fit, ...],
    grid: tuple[float, ...],
    observed_x: set[float],
) -> float:
    if len(fits) < 2:
        raise ValueError("probe requires at least two candidate fits")
    best_x = None
    best_spread = -1.0
    for x in grid:
        if any(abs(x - seen) <= TOL for seen in observed_x):
            continue
        values = [fit.predict(x) for fit in fits]
        spread = max(values) - min(values)
        if spread > best_spread + TOL:
            best_spread = spread
            best_x = x
    if best_x is None:
        raise ValueError("no legal probe position remains")
    return best_x


def _truth(name: str, x: float) -> float:
    if name == "affine_world":
        return 2.0 * x + 1.0
    if name == "quadratic_world":
        return x * x + 1.0
    if name == "affine_neg_world":
        return -x + 4.0
    if name == "quadratic_shift_world":
        return x * x + 4.0 * x + 2.0
    if name == "offset_world":
        return 7.0
    if name == "c3_affine_world":
        return 3.0 * x - 2.0
    if name == "c3_quadratic_world":
        return x * x + 3.0 * x + 1.0
    if name == "c3_const_world":
        return 5.0
    raise ValueError(f"unknown world {name!r}")


@dataclass(frozen=True)
class World:
    name: str
    public_points: tuple[Point, ...]
    heldout_points: tuple[Point, ...]
    probe_grid: tuple[float, ...]

    def query(self, x: float) -> float:
        if any(abs(x - g) <= TOL for g in self.probe_grid):
            return _truth(self.name, x)
        raise ValueError(f"illegal probe x={x!r}")


def make_world(name: str) -> World:
    if name == "affine_world":
        public_x = (0.0, 1.0)
        hidden_x = (2.0, 3.0, 4.0, 5.0)
    elif name == "quadratic_world":
        public_x = (0.0, 1.0)
        hidden_x = (2.0, 3.0, 4.0, 5.0)
    elif name in {
        "affine_neg_world",
        "quadratic_shift_world",
        "offset_world",
        "c3_affine_world",
        "c3_quadratic_world",
        "c3_const_world",
    }:
        public_x = (0.0, 1.0)
        hidden_x = (2.0, 3.0, 4.0, 5.0)
    else:
        raise ValueError(f"unknown world {name!r}")
    public = tuple((float(x), _truth(name, x)) for x in public_x)
    hidden = tuple((float(x), _truth(name, x)) for x in hidden_x)
    return World(
        name=name,
        public_points=public,
        heldout_points=hidden,
        probe_grid=(2.0, 3.0, 4.0, 5.0, 6.0),
    )


def mae(fit: Fit, points: tuple[Point, ...]) -> float:
    if not points:
        raise ValueError("valuation points must not be empty")
    return sum(abs(fit.predict(x) - y) for x, y in points) / len(points)