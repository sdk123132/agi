"""Data model for a biological causal chain.

A chain is an ordered list of edges from an intervention node to an outcome node.  Every
edge carries the anchor (time) at which its child is measured; the ordering constraint is
that a child must be measured strictly before the outcome window closes, otherwise the
"link" is just the outcome wearing a different name.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Edge:
    parent: str
    child: str
    anchor: int
    rationale: str = ""
    expected_sign: int = 0        # +1 / -1 / 0 (agnostic)

    def as_dict(self) -> dict[str, Any]:
        return {"parent": self.parent, "child": self.child, "anchor": self.anchor,
                "rationale": self.rationale, "expected_sign": self.expected_sign}


@dataclass
class Chain:
    name: str
    edges: list[Edge]
    outcome: str = "alive"
    horizon: int = 300
    expected_total_sign: int = 1

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "outcome": self.outcome, "horizon": self.horizon,
                "expected_total_sign": self.expected_total_sign,
                "edges": [e.as_dict() for e in self.edges]}


def validate_chain(chain: Chain) -> list[str]:
    """Return a list of problems; empty means the chain is well formed."""
    problems: list[str] = []
    if not chain.edges:
        problems.append("chain has no edges")
        return problems
    seen = {chain.edges[0].parent}
    last_anchor = -1
    for i, e in enumerate(chain.edges):
        if e.parent not in seen:
            problems.append(f"edge {i}: parent {e.parent!r} is not reached by the chain")
        if e.anchor >= chain.horizon:
            problems.append(f"edge {i}: anchor {e.anchor} is not before the horizon "
                            f"{chain.horizon}")
        if e.anchor < last_anchor:
            problems.append(f"edge {i}: anchor {e.anchor} moves backwards")
        last_anchor = e.anchor
        if e.expected_sign not in (-1, 0, 1):
            problems.append(f"edge {i}: expected_sign must be -1, 0 or 1")
        seen.add(e.child)
    if chain.edges[-1].child != chain.outcome:
        problems.append("last edge does not end at the outcome")
    return problems


@dataclass
class LifeRecord:
    """One life, summarised at fixed anchors."""

    world: str
    family: str
    arm: str
    block: int
    seed: int
    alive: int
    spawn_d: float
    energy0: float
    states: dict[int, dict[str, float]] = field(default_factory=dict)
    band: int | None = None

    def value(self, var: str, anchor: int) -> float | None:
        st = self.states.get(anchor)
        if st is None:
            return None
        v = st.get(var)
        return None if v is None else float(v)

    def as_dict(self) -> dict[str, Any]:
        return {"world": self.world, "family": self.family, "arm": self.arm,
                "band": self.band, "block": self.block, "seed": self.seed,
                "alive": self.alive, "spawn_d": self.spawn_d, "energy0": self.energy0,
                "states": {str(k): v for k, v in self.states.items()}}
