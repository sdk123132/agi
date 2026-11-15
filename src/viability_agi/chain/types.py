"""A causal claim is a readable sentence with receipts, not a fitted coefficient.

Every claim says: under these observable conditions, doing this action produces an
outcome inside this interval. It carries the specific events that support it and the
specific events that refute it, each anchored to a step in a hash-chained log so a
reader can replay that step and watch it happen.

Nothing here is probabilistic. A claim is refuted by one event outside its interval.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from ..environment import Action, ActionType, Observation
from . import predicates

FLOAT_TOL = 1e-9


@dataclass(frozen=True)
class Anchor:
    """A pointer into a hash-chained episode log: this step, this record."""

    log: str
    step: int
    record_hash: str

    def short(self) -> str:
        name = self.log.replace("\\", "/").rsplit("/", 1)[-1]
        return f"{name}@step{self.step} #{self.record_hash[:8]}"

    def to_dict(self) -> dict[str, Any]:
        return {"log": self.log, "step": self.step, "record_hash": self.record_hash}


@dataclass(frozen=True)
class Transition:
    """One observed step. ``pre`` is what the agent saw before acting."""

    pre: Observation
    action: Action
    post: Observation
    info: dict[str, Any]
    anchor: Anchor | None = None

    @property
    def d_energy(self) -> float:
        return self.post.energy - self.pre.energy

    @property
    def d_integrity(self) -> float:
        return self.post.integrity - self.pre.integrity


@dataclass(frozen=True)
class Effect:
    """A crisp interval claim about the body's own change. No distribution."""

    energy_lo: float
    energy_hi: float
    integrity_lo: float = 0.0
    integrity_hi: float = 0.0

    @staticmethod
    def exact(d_energy: float, d_integrity: float) -> "Effect":
        return Effect(d_energy, d_energy, d_integrity, d_integrity)

    def holds(self, d_energy: float, d_integrity: float) -> bool:
        return (
            self.energy_lo - FLOAT_TOL <= d_energy <= self.energy_hi + FLOAT_TOL
            and self.integrity_lo - FLOAT_TOL <= d_integrity <= self.integrity_hi + FLOAT_TOL
        )

    @property
    def width(self) -> float:
        return (self.energy_hi - self.energy_lo) + (self.integrity_hi - self.integrity_lo)

    def contains(self, other: "Effect") -> bool:
        return (
            self.energy_lo - FLOAT_TOL <= other.energy_lo
            and other.energy_hi <= self.energy_hi + FLOAT_TOL
            and self.integrity_lo - FLOAT_TOL <= other.integrity_lo
            and other.integrity_hi <= self.integrity_hi + FLOAT_TOL
        )

    def widen_to(self, d_energy: float, d_integrity: float) -> "Effect":
        return Effect(
            min(self.energy_lo, d_energy),
            max(self.energy_hi, d_energy),
            min(self.integrity_lo, d_integrity),
            max(self.integrity_hi, d_integrity),
        )

    def show(self) -> str:
        energy = (
            f"能量{self.energy_lo:+.2f}"
            if abs(self.energy_hi - self.energy_lo) <= FLOAT_TOL
            else f"能量[{self.energy_lo:+.2f}, {self.energy_hi:+.2f}]"
        )
        if abs(self.integrity_lo) <= FLOAT_TOL and abs(self.integrity_hi) <= FLOAT_TOL:
            return energy
        if abs(self.integrity_hi - self.integrity_lo) <= FLOAT_TOL:
            return f"{energy} 完整性{self.integrity_lo:+.2f}"
        return f"{energy} 完整性[{self.integrity_lo:+.2f}, {self.integrity_hi:+.2f}]"

    def to_dict(self) -> dict[str, float]:
        return {
            "energy_lo": self.energy_lo,
            "energy_hi": self.energy_hi,
            "integrity_lo": self.integrity_lo,
            "integrity_hi": self.integrity_hi,
        }


@dataclass
class Claim:
    """One edge of the chain."""

    id: str
    when: tuple[str, ...]
    do: ActionType
    then: Effect
    support: list[Anchor] = field(default_factory=list)
    refutations: list[Anchor] = field(default_factory=list)
    origin: str = "induced"
    retired_by: str | None = None
    exceptions: tuple[tuple[str, ...], ...] = ()

    def __post_init__(self) -> None:
        self.when = predicates.canonical(self.when)

    @property
    def key(self) -> tuple[tuple[str, ...], ActionType]:
        return (self.when, self.do)

    @property
    def active(self) -> bool:
        return self.retired_by is None

    def applies(self, obs: Observation) -> bool:
        """A refuted region is carved out of the claim, permanently.

        The carve-out is a fact about THIS claim learned from a counterexample, so it
        survives the deletion of the child that recorded it. Without it a parent keeps
        answering inside a region where it is known to be false.
        """
        if not all(predicates.holds(name, obs) for name in self.when):
            return False
        return not any(
            all(predicates.holds(name, obs) for name in region)
            for region in self.exceptions
        )

    def condition_text(self) -> str:
        base = " 且 ".join(self.when) if self.when else "缺省"
        if not self.exceptions:
            return base
        carved = " / ".join(" 且 ".join(region) for region in self.exceptions)
        return f"{base}，除[{carved}]"

    def sentence(self) -> str:
        return f"在[{self.condition_text()}] 时 {self.do.value.upper()} → {self.then.show()}"

    def subsumes(self, other: "Claim") -> bool:
        """True when this claim is strictly more general but about the same action.

        Containment is semantic: 粮余低于10 lives inside 粮余低于20 even though neither
        condition is a subset of the other as a set of names (docs/930 §2.1).
        """
        return (
            self.do is other.do
            and predicates.region_contains(other.when, self.when)
            and not predicates.region_contains(self.when, other.when)
        )

    def same_region(self, other: "Claim") -> bool:
        return self.do is other.do and predicates.region_contains(
            other.when, self.when
        ) and predicates.region_contains(self.when, other.when)

    def with_when(self, when: tuple[str, ...]) -> "Claim":
        return replace(self, when=tuple(when), support=[], refutations=[], exceptions=())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "when": list(self.when),
            "do": self.do.value,
            "then": self.then.to_dict(),
            "support": [a.to_dict() for a in self.support],
            "refutations": [a.to_dict() for a in self.refutations],
            "origin": self.origin,
            "retired_by": self.retired_by,
            "exceptions": [list(region) for region in self.exceptions],
        }