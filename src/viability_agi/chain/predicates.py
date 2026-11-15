"""The predicate vocabulary. HAND-WRITTEN, and that is a disclosed limit, not a result.

The agent discovers *which* conditions matter and *which* edges hold; it does not
discover the vocabulary itself. Letting it invent predicates is program-level search
and is explicitly out of scope for this round.

Two rules keep the vocabulary from handing over the answer:

* every predicate reads only the agent's own observation (no world truth, no config);
* distance and energy are given as coarse nested bins, so *which* bin separates
  success from failure is something the chain has to find by refutation.

docs/928 added resource-remaining and headroom bins after reading the forage mechanism
in ``environment.py``. That is a disclosed shortcut: this round tests whether the chain
finds the true cause *given adequate vocabulary*, not whether it invents vocabulary.
docs/930 turned that expansion into a two-arm comparison (``VOCABULARIES``) instead of a
default, and wrote down the entailment order between the nested bins.
"""

from __future__ import annotations

import math
from typing import Callable, Iterable

from ..environment import Observation

Predicate = Callable[[Observation], bool]


def _nearest_resource_distance(obs: Observation) -> float | None:
    if not obs.visible_resources:
        return None
    return min(
        math.hypot(r.x - obs.position[0], r.y - obs.position[1])
        for r in obs.visible_resources
    )


def _nearest_hazard_distance(obs: Observation) -> float | None:
    if not obs.visible_hazards:
        return None
    return min(
        math.hypot(h.x - obs.position[0], h.y - obs.position[1])
        for h in obs.visible_hazards
    )


def _nearest_resource_remaining(obs: Observation) -> float | None:
    if not obs.visible_resources:
        return None
    near = min(
        obs.visible_resources,
        key=lambda r: math.hypot(r.x - obs.position[0], r.y - obs.position[1]),
    )
    return near.remaining_energy


def _remaining_below(cut: float) -> Predicate:
    def test(obs: Observation) -> bool:
        value = _nearest_resource_remaining(obs)
        return value is not None and value < cut

    return test


def _remaining_at_least(cut: float) -> Predicate:
    def test(obs: Observation) -> bool:
        value = _nearest_resource_remaining(obs)
        return value is not None and value >= cut

    return test


def _within(radius: float) -> Predicate:
    def test(obs: Observation) -> bool:
        distance = _nearest_resource_distance(obs)
        return distance is not None and distance <= radius

    return test


def _hazard_within(radius: float) -> Predicate:
    def test(obs: Observation) -> bool:
        distance = _nearest_hazard_distance(obs)
        return distance is not None and distance <= radius

    return test


REGISTRY: dict[str, Predicate] = {
    "有粮可见": lambda obs: bool(obs.visible_resources),
    "无粮可见": lambda obs: not obs.visible_resources,
    "粮在1内": _within(1.0),
    "粮在2内": _within(2.0),
    "粮在4内": _within(4.0),
    "粮远于1": lambda obs: (
        _nearest_resource_distance(obs) is not None
        and _nearest_resource_distance(obs) > 1.0
    ),
    "粮远于2": lambda obs: (
        _nearest_resource_distance(obs) is not None
        and _nearest_resource_distance(obs) > 2.0
    ),
    "油低于40": lambda obs: obs.energy < 40.0,
    "油低于70": lambda obs: obs.energy < 70.0,
    "油不低于40": lambda obs: obs.energy >= 40.0,
    "油不低于70": lambda obs: obs.energy >= 70.0,
    "有险可见": lambda obs: bool(obs.visible_hazards),
    "无险可见": lambda obs: not obs.visible_hazards,
    "险在1内": _hazard_within(1.0),
    "险在2内": _hazard_within(2.0),
    "完整性低于30": lambda obs: obs.integrity < 30.0,
    # docs/928: forage gain is min(gain, remaining, max_energy - energy); bins are coarse
    # and hand-picked, the true cuts are not given.
    "粮余低于10": _remaining_below(10.0),
    "粮余低于20": _remaining_below(20.0),
    "粮余不低于10": _remaining_at_least(10.0),
    "粮余不低于20": _remaining_at_least(20.0),
    "油低于80": lambda obs: obs.energy < 80.0,
    "油不低于80": lambda obs: obs.energy >= 80.0,
}

# Pairs that must never appear in one condition: they are contradictions, and a
# claim carrying both would be vacuously true and unfalsifiable.
EXCLUSIVE: tuple[tuple[str, str], ...] = (
    ("有粮可见", "无粮可见"),
    ("有险可见", "无险可见"),
    ("油低于40", "油不低于40"),
    ("油低于70", "油不低于70"),
    ("粮在1内", "粮远于1"),
    ("粮在2内", "粮远于2"),
    ("粮余低于10", "粮余不低于10"),
    ("粮余低于20", "粮余不低于20"),
    ("油低于80", "油不低于80"),
)

# docs/930 §2.1: the bins are nested, so the vocabulary has an entailment order. Without
# it, "粮余低于10" and "粮余低于20" look like unrelated atoms and a claim about the inner
# bin is not recognised as living inside the outer one.
ENTAILS: dict[str, tuple[str, ...]] = {
    "粮在1内": ("粮在2内",),
    "粮在2内": ("粮在4内",),
    "粮在4内": ("有粮可见",),
    "粮远于2": ("粮远于1",),
    "粮远于1": ("有粮可见",),
    "粮余低于10": ("粮余低于20",),
    "粮余低于20": ("有粮可见",),
    "粮余不低于10": ("有粮可见",),
    "粮余不低于20": ("粮余不低于10",),
    "油低于40": ("油低于70",),
    "油低于70": ("油低于80",),
    "油不低于80": ("油不低于70",),
    "油不低于70": ("油不低于40",),
    "险在1内": ("险在2内",),
    "险在2内": ("有险可见",),
}

# docs/930 §2.4: vocabulary expansion is an arm, not a default. The 粮余 bins were added
# in docs/928 on a diagnosis that docs/929 §3 showed to be inverted.
RESOURCE_REMAINING = ("粮余低于10", "粮余低于20", "粮余不低于10", "粮余不低于20")
VOCABULARIES: dict[str, tuple[str, ...]] = {
    "full": tuple(sorted(REGISTRY)),
    "no_粮余": tuple(sorted(set(REGISTRY) - set(RESOURCE_REMAINING))),
}


def closure(names: Iterable[str]) -> frozenset[str]:
    """Everything the condition says, including what its bins imply."""
    seen = set(names)
    stack = list(names)
    while stack:
        for nxt in ENTAILS.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return frozenset(seen)


def region_contains(inner: Iterable[str], outer: Iterable[str]) -> bool:
    """True when every observation satisfying ``inner`` also satisfies ``outer``."""
    return set(outer) <= closure(inner)


def canonical(names: Iterable[str]) -> tuple[str, ...]:
    """Drop predicates the rest already imply, so one region has one spelling.

    ``{粮在1内, 有粮可见}`` and ``{粮在1内}`` are the same region; left unnormalised they
    become two competing edges and the winner is decided by id (docs/930 §1.2).
    """
    kept = set(names)
    for name in sorted(kept):
        if name in closure(kept - {name}):
            kept.discard(name)
    return tuple(sorted(kept))


def holds(name: str, obs: Observation) -> bool:
    return REGISTRY[name](obs)


def true_predicates(obs: Observation) -> tuple[str, ...]:
    return tuple(sorted(name for name, test in REGISTRY.items() if test(obs)))


def consistent(names: Iterable[str]) -> bool:
    implied = closure(names)
    return not any(a in implied and b in implied for a, b in EXCLUSIVE)