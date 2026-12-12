"""Versioned inheritance packet for the conditional receiver."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping

CANDIDATE_ORDER: tuple[str, ...] = ("offset", "affine", "quadratic_unit")
_VALID_CANDIDATES = frozenset(CANDIDATE_ORDER)


@dataclass(frozen=True)
class InheritancePacket:
    """A source-world experience packet.

    The packet is intentionally data-only: it cannot read target truth,
    target labels, private holdout points, or evaluator state.
    """

    version: str
    candidate_priors: Mapping[str, float]
    ambiguity_policy: str = "probe"
    probe_policy: str = "max_disagreement"
    probe_budget: int = 1
    probe_grid: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0)
    source_worlds: tuple[str, ...] = ()
    failure_notes: tuple[str, ...] = ()
    # Declared complexity tie-break used only when a spent probe still leaves
    # several candidates consistent (see ``receiver.run_receiver``).
    tiebreak_order: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError("version must be a non-empty string")
        priors = dict(self.candidate_priors)
        if set(priors) != _VALID_CANDIDATES:
            raise ValueError(f"candidate_priors must contain exactly {sorted(_VALID_CANDIDATES)}")
        for name, value in priors.items():
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"prior for {name!r} must be numeric")
            if not math.isfinite(float(value)) or value < 0:
                raise ValueError(f"prior for {name!r} must be finite and non-negative")
        if not any(float(value) > 0 for value in priors.values()):
            raise ValueError("at least one prior must be positive")
        if self.ambiguity_policy not in {"probe", "abstain"}:
            raise ValueError("ambiguity_policy must be 'probe' or 'abstain'")
        if self.probe_policy not in {"max_disagreement"}:
            raise ValueError("unsupported probe_policy")
        if isinstance(self.probe_budget, bool) or not isinstance(self.probe_budget, int):
            raise ValueError("probe_budget must be an integer")
        if self.probe_budget < 0:
            raise ValueError("probe_budget must be non-negative")
        grid = tuple(float(x) for x in self.probe_grid)
        if not grid:
            raise ValueError("probe_grid must not be empty")
        if any(not math.isfinite(x) for x in grid):
            raise ValueError("probe_grid must be finite")
        if list(grid) != sorted(set(grid)):
            raise ValueError("probe_grid must be strictly increasing")
        tiebreak = tuple(self.tiebreak_order)
        unknown = [name for name in tiebreak if name not in _VALID_CANDIDATES]
        if unknown:
            raise ValueError(f"tiebreak_order contains unknown candidates {unknown}")
        if len(set(tiebreak)) != len(tiebreak):
            raise ValueError("tiebreak_order must not repeat candidates")
        object.__setattr__(self, "candidate_priors", {k: float(v) for k, v in priors.items()})
        object.__setattr__(self, "probe_grid", grid)
        object.__setattr__(self, "source_worlds", tuple(self.source_worlds))
        object.__setattr__(self, "failure_notes", tuple(self.failure_notes))
        object.__setattr__(self, "tiebreak_order", tiebreak)

    def top_prior(self) -> str:
        """Return the highest-prior candidate, deterministic on ties."""
        return max(
            CANDIDATE_ORDER,
            key=lambda name: (self.candidate_priors[name], -CANDIDATE_ORDER.index(name)),
        )

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "candidate_priors": dict(self.candidate_priors),
            "ambiguity_policy": self.ambiguity_policy,
            "probe_policy": self.probe_policy,
            "probe_budget": self.probe_budget,
            "probe_grid": list(self.probe_grid),
            "source_worlds": list(self.source_worlds),
            "failure_notes": list(self.failure_notes),
            "tiebreak_order": list(self.tiebreak_order),
        }


def source_packet() -> InheritancePacket:
    """Frozen source packet for C0: affine-heavy priors plus a probe policy."""
    return InheritancePacket(
        version="C0-source-v1",
        candidate_priors={"offset": 0.0, "affine": 3.0, "quadratic_unit": 1.0},
        ambiguity_policy="probe",
        probe_policy="max_disagreement",
        probe_budget=1,
        probe_grid=(2.0, 3.0, 4.0, 5.0, 6.0),
        source_worlds=("source-affine-01", "source-affine-02", "source-affine-03", "source-quadratic-01"),
        failure_notes=("global affine preference can harm quadratic targets",),
    )


def descendant_packet() -> InheritancePacket:
    """C4 descendant packet: same priors and budget, one declared rule change.

    The only structural change relative to :func:`source_packet` is the
    ``tiebreak_order`` (simplest-consistent-first).  It is derived from the
    source failure notes about constant targets, not from any target truth:
    when a legal probe cannot separate ``offset`` from ``affine`` (they then
    coincide on every observed point), the conservative quadratic fallback was
    the worst possible choice.  Priors, probe policy, budget and grid are
    untouched, so parent and descendant stay budget- and information-matched.
    """
    return InheritancePacket(
        version="C4-descendant-v2",
        candidate_priors={"offset": 0.0, "affine": 3.0, "quadratic_unit": 1.0},
        ambiguity_policy="probe",
        probe_policy="max_disagreement",
        probe_budget=1,
        probe_grid=(2.0, 3.0, 4.0, 5.0, 6.0),
        source_worlds=("source-affine-01", "source-affine-02", "source-affine-03", "source-quadratic-01"),
        failure_notes=(
            "global affine preference can harm quadratic targets",
            "quadratic fallback on constant targets was the worst readout in C0-C3",
            "prefer the simplest candidate that stays consistent once a probe is spent",
        ),
        tiebreak_order=("offset", "affine", "quadratic_unit"),
    )