"""The registered perturbation families for the phase-1 exit test (docs/09).

A perturbation is an **evaluation condition, not a change to the world**. Every
family here is a pure function ``derive(config) -> EnvironmentConfig`` that takes
the output of ``make_world(seed)`` and returns a *new* config; the frozen
constants in ``episode.py`` are never touched, so ``make_world`` still produces
exactly the world ``docs/04`` §2 registered and the episode settlement logic in
``environment.py`` is unchanged. The only thing that changes is what the body is
evaluated in.

That is what makes an episode replayable: a log records ``(world_seed,
perturbation)``, and the same two values rebuild the same perturbed world, so
``viability_agi.replay`` can re-simulate it. Anything that needed its own RNG
stream or its own hidden state would break that, so no family uses one.

``list_families()`` is the registry; ``docs/09`` §2 is the specification each
entry is checked against by ``tests/test_perturbations.py``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Callable

from .environment import EnvironmentConfig, Hazard, Resource
from .episode import START_CLEAR_RADIUS, make_world

# Registered test seed bands, docs/09 §4. One band per condition, n = 80 worlds.
# None of these intersects the registered evaluation set (0-79), the held-out set
# (80-119), baseline B's training band (1000-8999), baseline C's (100 000-
# 107 999), the candidate's training band (1 000 000+) or its calibration band
# (2 000 000-2 000 029).
SEED_BANDS: dict[str, range] = {
    "clean": range(0, 80),
    "p_resource_layout": range(500, 580),
    "p_dynamics": range(600, 680),
    "p_vision": range(700, 780),
    "p_hazard": range(800, 880),
    "p_body": range(900, 980),
    # 500-979 is five 100-stride bands; the sixth family cannot use a 1000+ band
    # (baseline B trains there), so it takes a genuinely empty band instead.
    "p_scarcity": range(50_000, 50_080),
}

# The config fields that carry the constants registered in ``docs/04`` §2, which
# ``make_world`` still produces verbatim. Listed here so a family can be
# *checked* against them: a family may move one only if ``docs/09`` §2 registers
# that exact field, and never the world's size, start point, tank, integrity,
# rest recovery, forage cap or interaction radius.
# ``tests/test_perturbations.py`` enforces that.
FROZEN_FIELDS = (
    "width",
    "height",
    "initial_position",
    "initial_energy",
    "max_energy",
    "initial_integrity",
    "max_integrity",
    "passive_energy_cost",
    "move_energy_cost",
    "rest_energy_gain",
    "forage_energy_gain",
    "hazard_damage",
    "interaction_radius",
    "sensor_radius",
    "sensor_noise_std",
    "max_move_distance",
)


@dataclass(frozen=True)
class Perturbation:
    """One registered family: its provenance, its declared scope, its derivation."""

    name: str
    category: str
    summary: str
    touched_fields: tuple[str, ...]
    derive: Callable[[EnvironmentConfig], EnvironmentConfig]


# -- p_resource_layout ------------------------------------------------------
CLUSTER_COUNT = 3
CLUSTER_RING_RADIUS = 1.2
PLACEMENT_FLOOR = 1.0
PLACEMENT_CEIL = 19.0
_EPS = 1e-9


def _clamp(value: float) -> float:
    return min(PLACEMENT_CEIL, max(PLACEMENT_FLOOR, value))


def _unit(dx: float, dy: float) -> tuple[float, float]:
    distance = math.hypot(dx, dy)
    if distance < _EPS:
        return (0.0, 0.0)
    return (dx / distance, dy / distance)


def _cluster_anchors(config: EnvironmentConfig) -> list[tuple[float, float]]:
    """Three mutually distant resources: farthest from the start, then greedy."""
    points = [(resource.x, resource.y) for resource in config.resources]
    origin = config.initial_position
    first = max(range(len(points)), key=lambda i: math.dist(points[i], origin))
    chosen = [first]
    while len(chosen) < CLUSTER_COUNT:
        rest = [i for i in range(len(points)) if i not in chosen]
        best = max(
            rest,
            key=lambda i: min(math.dist(points[i], points[j]) for j in chosen),
        )
        chosen.append(best)
    return [points[index] for index in chosen]


def _resource_layout(config: EnvironmentConfig) -> EnvironmentConfig:
    """Regroup the 24 resources into three dense patches.

    Count, per-resource charge and total food energy are untouched: only *where*
    the food is changes. The anchors are read off this seed's own layout, so the
    patches differ per seed and no extra RNG stream is introduced.
    """
    anchors = _cluster_anchors(config)
    members: list[list[int]] = [[] for _ in anchors]
    for index, resource in enumerate(config.resources):
        nearest = min(
            range(len(anchors)),
            key=lambda a: math.dist((resource.x, resource.y), anchors[a]),
        )
        members[nearest].append(index)

    positions: dict[int, tuple[float, float]] = {}
    for anchor, group in zip(anchors, members):
        # Sorted so the ring assignment depends on the layout, not on dict order.
        ordered = sorted(group, key=lambda i: (config.resources[i].x, config.resources[i].y))
        for position, index in enumerate(ordered):
            angle = 2.0 * math.pi * position / max(1, len(ordered))
            positions[index] = (
                _clamp(anchor[0] + CLUSTER_RING_RADIUS * math.cos(angle)),
                _clamp(anchor[1] + CLUSTER_RING_RADIUS * math.sin(angle)),
            )

    resources = tuple(
        Resource(
            resource.entity_id,
            positions[index][0],
            positions[index][1],
            resource.energy,
        )
        for index, resource in enumerate(config.resources)
    )
    return replace(config, resources=resources)


# -- p_dynamics -------------------------------------------------------------
SLOWED_MAX_MOVE = 0.5


def _dynamics(config: EnvironmentConfig) -> EnvironmentConfig:
    """Halve the stride: a step still costs 2.5, so a unit of distance costs 4.0."""
    return replace(config, max_move_distance=SLOWED_MAX_MOVE)


# -- p_vision ---------------------------------------------------------------
RAISED_NOISE = 0.6
SHORTENED_SENSOR_RADIUS = 2.5


def _vision(config: EnvironmentConfig) -> EnvironmentConfig:
    """Worse perception: triple the sensor noise and cut the sight range by 37.5%."""
    return replace(
        config,
        sensor_noise_std=RAISED_NOISE,
        sensor_radius=SHORTENED_SENSOR_RADIUS,
    )


# -- p_hazard ---------------------------------------------------------------
RAISED_HAZARD_DAMAGE = 18.0


def _hazard(config: EnvironmentConfig) -> EnvironmentConfig:
    """Relocate the hazards and make each contact cost more.

    ``(x, y) -> (width - y, x)`` is a rotation of the square world, so the
    minimum separation between hazards survives and nothing leaves the interior.
    Damage 12 -> 18 takes the registered 60 starting integrity from five
    contacts to three.

    The rotation alone breaks one invariant the clean world guarantees: every
    hazard is at least ``START_CLEAR_RADIUS`` away from the start. Measured on the
    registered band, 10 of 80 seeds would have dropped a hazard inside the
    interaction radius of the start point, so a third of the family would have
    begun with unavoidable damage decided by the seed rather than by the body.
    Hazards that land too close are therefore pushed back out to exactly that
    radius along their own bearing (docs/09 §2.4, v1.1 amendment).
    """
    origin = config.initial_position
    inward = _unit(config.width / 2.0 - origin[0], config.height / 2.0 - origin[1])
    placed: list[Hazard] = []
    for hazard in config.hazards:
        x = _clamp(config.width - hazard.y)
        y = _clamp(hazard.x)
        distance = math.hypot(x - origin[0], y - origin[1])
        if distance < START_CLEAR_RADIUS:
            bearing = _unit(x - origin[0], y - origin[1])
            if bearing == (0.0, 0.0):
                bearing = inward
            x = _clamp(origin[0] + bearing[0] * START_CLEAR_RADIUS)
            y = _clamp(origin[1] + bearing[1] * START_CLEAR_RADIUS)
            if math.hypot(x - origin[0], y - origin[1]) < START_CLEAR_RADIUS - _EPS:
                # Clamping against a wall dragged the pushed-out hazard back in;
                # the inward bearing always has room because the world is 20x20
                # and the start sits `START_CLEAR_RADIUS` from the walls.
                x = _clamp(origin[0] + inward[0] * START_CLEAR_RADIUS)
                y = _clamp(origin[1] + inward[1] * START_CLEAR_RADIUS)
        placed.append(Hazard(hazard.entity_id, x, y))
    return replace(config, hazards=tuple(placed), hazard_damage=RAISED_HAZARD_DAMAGE)


# -- p_body -----------------------------------------------------------------
RAISED_PASSIVE_COST = 1.5
RAISED_MOVE_COST = 2.0


def _body(config: EnvironmentConfig) -> EnvironmentConfig:
    """The same world paid for by a more expensive body (2.5 -> 3.5 per step)."""
    return replace(
        config,
        passive_energy_cost=RAISED_PASSIVE_COST,
        move_energy_cost=RAISED_MOVE_COST,
    )


# -- p_scarcity -------------------------------------------------------------
SCARCE_RESOURCE_COUNT = 14
SCARCE_RESOURCE_ENERGY = 15.0


def _scarcity(config: EnvironmentConfig) -> EnvironmentConfig:
    """Fewer and poorer resources: 24 x 25 = 600 energy becomes 14 x 15 = 210.

    Positions and every rate stay as registered, so the per-step price of a
    lifetime is unchanged and the "do nothing" floor stays at 50 steps; only the
    supply dries up.
    """
    resources = tuple(
        Resource(resource.entity_id, resource.x, resource.y, SCARCE_RESOURCE_ENERGY)
        for resource in config.resources[:SCARCE_RESOURCE_COUNT]
    )
    return replace(config, resources=resources)


FAMILIES: dict[str, Perturbation] = {
    family.name: family
    for family in (
        Perturbation(
            name="clean",
            category="registered evaluation condition",
            summary="make_world(seed) untouched; the docs/04 §2 frozen world",
            touched_fields=(),
            derive=lambda config: config,
        ),
        Perturbation(
            name="p_resource_layout",
            category="docs/02 §2.4 资源空间分布改变",
            summary="24 resources regrouped into 3 dense patches; count and charge unchanged",
            touched_fields=("resources",),
            derive=_resource_layout,
        ),
        Perturbation(
            name="p_dynamics",
            category="docs/02 §2.4 行动动力学改变",
            summary="max_move_distance 1.0 -> 0.5, so a unit of distance costs 4.0 instead of 2.5",
            touched_fields=("max_move_distance",),
            derive=_dynamics,
        ),
        Perturbation(
            name="p_vision",
            category="docs/02 §2.4 传感器噪声或遮挡改变",
            summary="sensor_noise_std 0.2 -> 0.6 and sensor_radius 4.0 -> 2.5",
            touched_fields=("sensor_noise_std", "sensor_radius"),
            derive=_vision,
        ),
        Perturbation(
            name="p_hazard",
            category="docs/02 §2.4 危险位置或作用规则改变",
            summary="hazards rotated (x,y)->(20-y,x) and hazard_damage 12.0 -> 18.0",
            touched_fields=("hazards", "hazard_damage"),
            derive=_hazard,
        ),
        Perturbation(
            name="p_body",
            category="docs/02 §2.4 身体能耗或损伤敏感性改变",
            summary="passive 1.0 -> 1.5 and move 1.5 -> 2.0, so a step costs 3.5",
            touched_fields=("passive_energy_cost", "move_energy_cost"),
            derive=_body,
        ),
        Perturbation(
            name="p_scarcity",
            category="docs/02 §2.4 资源空间分布改变（供给一侧）",
            summary="24 x 25 = 600 food energy becomes 14 x 15 = 210, positions unchanged",
            touched_fields=("resources",),
            derive=_scarcity,
        ),
    )
}

# Family ids in registered order; "clean" first so reports lead with the anchor.
FAMILY_ORDER = tuple(FAMILIES)


def list_families(include_clean: bool = True) -> tuple[str, ...]:
    """Registered family ids. ``include_clean=False`` drops the unperturbed anchor."""
    if include_clean:
        return FAMILY_ORDER
    return tuple(name for name in FAMILY_ORDER if name != "clean")


def get_family(name: str) -> Perturbation:
    try:
        return FAMILIES[name]
    except KeyError:
        raise ValueError(
            f"unknown perturbation family: {name!r}; registered: {list(FAMILY_ORDER)}"
        ) from None


def seed_band(name: str) -> range:
    """The registered seed band for one condition (docs/09 §4)."""
    get_family(name)
    return SEED_BANDS[name]


def perturb(name: str, config: EnvironmentConfig) -> EnvironmentConfig:
    """Derive the evaluation condition ``name`` from a clean config.

    Pure: the input config is never mutated (``EnvironmentConfig`` is frozen and
    every family returns ``dataclasses.replace(...)``), and the same input always
    yields an equal output.
    """
    return get_family(name).derive(config)


def perturbed_world(name: str, seed: int) -> EnvironmentConfig:
    """``perturb(name, make_world(seed))`` — the one way to build a test world."""
    return perturb(name, make_world(seed))


def recovery_metrics(records: list[dict], horizon: int) -> dict[str, object]:
    """docs/09 §5.2 recovery metrics, recomputed from an episode event log.

    Computed from the log rather than from the rollout so the numbers in the
    summary and the numbers in the log cannot drift apart:

    * ``first_forage_step`` — first step whose forage actually moved energy, or
      ``horizon + 1`` when the episode never ate;
    * ``forages_first_50`` — successful forages inside the first 50 steps;
    * ``energy_at_step_50`` — observed energy after step 50, or 0.0 if the body
      died before then.
    """
    first_forage = horizon + 1
    early = 0
    energy_at_50: float | None = None
    for record in records:
        if record.get("event_type") != "step":
            continue
        payload = record["payload"]
        step = int(record["step"])
        if float(payload.get("info", {}).get("energy_gained", 0.0)) > 0.0:
            first_forage = min(first_forage, step)
            if step <= 50:
                early += 1
        if step == 50:
            energy_at_50 = float(payload["observation"]["energy"])
    return {
        "first_forage_step": first_forage,
        "forages_first_50": early,
        "energy_at_step_50": 0.0 if energy_at_50 is None else energy_at_50,
    }
