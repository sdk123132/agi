"""Parameterized world families for H2 (docs/31): open-environment generation v0.

H2 (docs/23 §2) claims the ceiling on adaptation is set by how *open* the
environment is, not by individual capacity. Testing that needs a family of
worlds, not one frozen world. This module is the v0 generator: a frozen
``WorldFamilyConfig`` (the distribution *shape*) plus a seed (the sampling)
deterministically produce a plain ``EnvironmentConfig``.

Why no adapter class is needed: ``ViabilityEnv`` never consumes a seed — it
consumes a full ``EnvironmentConfig``. The seed-driven generator the registered
eras actually use is ``episode.make_world(seed)`` (episode.py, constants of
docs/04 §2), and ``perturbations.py`` already established the extension pattern:
pure functions that build *new* configs and never touch frozen files. This
module follows that pattern; ``environment.py`` and ``episode.py`` are imported,
never modified.

The load-bearing property is degeneracy: with its default parameters this
module reproduces ``make_world(seed)`` *bit for bit* — same RNG stream
(``random.Random(10_000 + seed)``), same call order, same constants — so the
table world is provably the zero point of the family space, not a neighbour of
it. ``tests/test_world_families.py`` asserts exact ``EnvironmentConfig``
equality over the registered seed bands.

v0 scope boundary (docs/31 §6, honest limitations): within-episode physics
extension — resource regeneration, graded depletion, time-varying hazards — is
NOT implemented. Those parameters exist in ``WorldFamilyConfig`` with declared
legal ranges, but v0 accepts only their degenerate values and rejects anything
else at construction time; making them real requires new settlement physics (a
``ViabilityEnv`` subclass or the planned ``vec_environment`` rewrite), which
must itself be registered and replay-verified before entering evidence chains.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import hashlib
import json
import math
import random

from .environment import EnvironmentConfig, Hazard, Resource, ViabilityEnv

# Mirrors episode.PLACEMENT_ATTEMPTS so the degenerate path is call-for-call
# identical to make_world. Not a family parameter: it is a numerical device of
# the placement algorithm, not a property of the world.
PLACEMENT_ATTEMPTS = 200

# The seed offset of the layout stream. Same anchor as episode.make_world so
# the default family lands on the very same stream the registered worlds use.
LAYOUT_STREAM_OFFSET = 10_000

# Degenerate (table-world) values, named for the tests that guard them.
TABLE_WORLD_FAMILY_ID = "table_world"

_V0_UNSAFE_RESOURCE_DYNAMICS = (
    "resource regeneration and graded depletion need new settlement physics; "
    "v0 supports only the table-world degenerate values (docs/31 §6)"
)
_V0_UNSAFE_HAZARD_DYNAMICS = (
    "time-varying hazards need new settlement physics; v0 supports only "
    "static hazards (docs/31 §6)"
)


@dataclass(frozen=True)
class WorldFamilyConfig:
    """One point in the H2 family parameter space (docs/31 §3).

    A family is the *shape* of a distribution over worlds; a seed picks a world
    from it. Every field has a legal range, and the all-defaults instance is
    the table world: ``generate_world(WorldFamilyConfig(), seed)`` equals
    ``episode.make_world(seed)`` exactly, for every seed.
    """

    # -- identity / provenance -------------------------------------------------
    # provenance="llm" marks an LLM-emitted configuration: per docs/23 §5 it is
    # always llm_generated, never enters an evidence chain, and formal
    # evaluation worlds must be provenance="rule" and pre-registered.
    family_id: str = TABLE_WORLD_FAMILY_ID
    provenance: str = "rule"  # "rule" | "llm"

    # -- geometry ---------------------------------------------------------------
    width: float = 20.0
    height: float = 20.0
    start_position: tuple[float, float] = (2.0, 2.0)

    # -- layout topology --------------------------------------------------------
    # "uniform" is the degenerate mode: rejection sampling on the bare
    # [margin, size-margin] box, call-for-call identical to make_world.
    # "clustered" draws cluster centers first, then members as Gaussian offsets
    # around them (same stream, same invariants, different call order).
    layout_mode: str = "uniform"  # "uniform" | "clustered"
    resource_count: int = 24      # target count; actual count <= target
    hazard_count: int = 8
    min_separation: float = 1.2
    placement_margin: float = 1.0
    start_clear_radius: float = 4.0
    resource_cluster_count: int = 3   # clustered mode only
    resource_cluster_spread: float = 2.0
    hazard_cluster_count: int = 3
    hazard_cluster_spread: float = 2.0

    # -- resource dynamics --------------------------------------------------------
    resource_energy: float = 25.0      # per-resource charge; forage cap follows it
    resource_regen_rate: float = 0.0   # v0: must be 0.0 (no regen physics yet)
    depletion_mode: str = "one_shot"   # v0: must be "one_shot"

    # -- hazard distribution ------------------------------------------------------
    hazard_damage: float = 12.0
    hazard_temporal_mode: str = "static"  # v0: must be "static"

    # -- body -----------------------------------------------------------------
    max_move_distance: float = 1.0
    sensor_radius: float = 4.0
    sensor_noise_std: float = 0.2
    interaction_radius: float = 1.0
    initial_energy: float = 50.0
    max_energy: float = 100.0
    initial_integrity: float = 60.0
    max_integrity: float = 100.0
    passive_energy_cost: float = 1.0
    move_energy_cost: float = 1.5
    rest_energy_gain: float = 0.0

    def __post_init__(self) -> None:
        _validate_family(self)


def _validate_family(family: WorldFamilyConfig) -> None:
    """Legal-range and v0-scope validation (docs/31 §3 tables 1-4)."""

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(f"invalid world family: {message}")

    def require_finite(name: str, value: float) -> None:
        require(
            isinstance(value, (int, float)) and math.isfinite(float(value)),
            f"{name} must be a finite number, got {value!r}",
        )

    def require_range(name: str, value: float, low: float, high: float) -> None:
        require_finite(name, value)
        require(
            low <= float(value) <= high,
            f"{name}={value} outside legal range [{low}, {high}]",
        )

    def require_count(name: str, value: int, low: int, high: int) -> None:
        require(
            isinstance(value, int) and not isinstance(value, bool),
            f"{name} must be an int, got {value!r}",
        )
        require_range(name, value, low, high)

    def require_choice(name: str, value: str, allowed: tuple[str, ...]) -> None:
        require(
            isinstance(value, str) and value in allowed,
            f"{name}={value!r} must be one of {allowed}",
        )

    # identity
    require(
        isinstance(family.family_id, str) and 1 <= len(family.family_id) <= 64,
        f"family_id={family.family_id!r} must be a string of 1..64 chars",
    )
    require_choice("provenance", family.provenance, ("rule", "llm"))

    # geometry
    require_range("width", family.width, 10.0, 60.0)
    require_range("height", family.height, 10.0, 60.0)
    require_range("start_x", family.start_position[0], 0.0, family.width)
    require_range("start_y", family.start_position[1], 0.0, family.height)
    require_range("placement_margin", family.placement_margin, 0.0, 5.0)
    require(
        2.0 * family.placement_margin < family.width
        and 2.0 * family.placement_margin < family.height,
        "placement_margin leaves no interior for entities",
    )
    require_range("start_clear_radius", family.start_clear_radius, 0.0, 15.0)
    # Feasibility: some interior point must sit outside the start-clear radius,
    # otherwise every placement attempt fails and the world is silently empty.
    inner = (
        family.placement_margin,
        family.placement_margin,
        family.width - family.placement_margin,
        family.height - family.placement_margin,
    )
    farthest = max(
        math.hypot(cx - family.start_position[0], cy - family.start_position[1])
        for cx in (inner[0], inner[2])
        for cy in (inner[1], inner[3])
    )
    require(
        farthest >= family.start_clear_radius,
        "start_clear_radius exceeds the farthest reachable interior point; "
        "no entity could ever be placed",
    )

    # layout topology
    require_choice("layout_mode", family.layout_mode, ("uniform", "clustered"))
    require_count("resource_count", family.resource_count, 0, 200)
    require_count("hazard_count", family.hazard_count, 0, 100)
    require_range("min_separation", family.min_separation, 0.0, 5.0)
    require_count("resource_cluster_count", family.resource_cluster_count, 1, 16)
    require_range("resource_cluster_spread", family.resource_cluster_spread, 0.0, 30.0)
    require_count("hazard_cluster_count", family.hazard_cluster_count, 1, 16)
    require_range("hazard_cluster_spread", family.hazard_cluster_spread, 0.0, 30.0)

    # resource dynamics (v0 scope guard, docs/31 §6)
    require_range("resource_energy", family.resource_energy, 1.0, 100.0)
    require_range("resource_regen_rate", family.resource_regen_rate, 0.0, 5.0)
    require(
        float(family.resource_regen_rate) == 0.0,
        f"resource_regen_rate={family.resource_regen_rate}: {_V0_UNSAFE_RESOURCE_DYNAMICS}",
    )
    require_choice("depletion_mode", family.depletion_mode, ("one_shot", "graded"))
    require(
        family.depletion_mode == "one_shot",
        f"depletion_mode={family.depletion_mode!r}: {_V0_UNSAFE_RESOURCE_DYNAMICS}",
    )

    # hazard distribution (v0 scope guard)
    require_range("hazard_damage", family.hazard_damage, 0.0, 50.0)
    require_choice(
        "hazard_temporal_mode", family.hazard_temporal_mode, ("static", "flickering")
    )
    require(
        family.hazard_temporal_mode == "static",
        f"hazard_temporal_mode={family.hazard_temporal_mode!r}: "
        f"{_V0_UNSAFE_HAZARD_DYNAMICS}",
    )

    # body
    require_range("max_move_distance", family.max_move_distance, 0.1, 3.0)
    require_range("sensor_radius", family.sensor_radius, 0.5, 20.0)
    require_range("sensor_noise_std", family.sensor_noise_std, 0.0, 2.0)
    require_range("interaction_radius", family.interaction_radius, 0.1, 3.0)
    require_range("initial_energy", family.initial_energy, 10.0, 100.0)
    require_range("max_energy", family.max_energy, 50.0, 200.0)
    require(
        family.initial_energy <= family.max_energy,
        "initial_energy must not exceed max_energy",
    )
    require_range("initial_integrity", family.initial_integrity, 10.0, 100.0)
    require_range("max_integrity", family.max_integrity, 10.0, 100.0)
    require(
        family.initial_integrity <= family.max_integrity,
        "initial_integrity must not exceed max_integrity",
    )
    require_range("passive_energy_cost", family.passive_energy_cost, 0.0, 5.0)
    require_range("move_energy_cost", family.move_energy_cost, 0.0, 5.0)
    require_range("rest_energy_gain", family.rest_energy_gain, 0.0, 5.0)


# The degenerate family: every default is a docs/04 §2 frozen constant.
TABLE_WORLD_FAMILY = WorldFamilyConfig()


def generate_world(family: WorldFamilyConfig, seed: int) -> EnvironmentConfig:
    """Deterministically build one world: (family, seed) -> EnvironmentConfig.

    Layer separation (docs/31 §4): ``family`` fixes every distribution shape
    (counts, spreads, radii, modes, body constants — zero randomness); ``seed``
    drives the only random stream, ``random.Random(10_000 + seed)``, the same
    anchor ``episode.make_world`` uses. With the default family the stream is
    consumed in exactly make_world's order (resources first, then hazards, two
    ``uniform`` draws per placement attempt), which is what makes the
    degeneracy bit-exact rather than merely distributional.

    The output is a plain ``EnvironmentConfig``: the frozen ``ViabilityEnv``
    consumes it through its normal constructor — this module *is* the adapter.
    """
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise TypeError(f"seed must be an int, got {seed!r}")
    rng = random.Random(LAYOUT_STREAM_OFFSET + seed)
    margin = family.placement_margin
    keep_away = family.start_position
    keep_radius = family.start_clear_radius

    if family.layout_mode == "uniform":
        taken = [family.start_position]
        resource_points = _place_sequence(
            rng,
            family,
            family.resource_count,
            taken,
            keep_away=keep_away,
            keep_radius=keep_radius,
            stop_on_failure=True,  # make_world semantics: first failure ends the run
        )
        hazard_points = _place_sequence(
            rng,
            family,
            family.hazard_count,
            taken,
            keep_away=keep_away,
            keep_radius=keep_radius,
            stop_on_failure=True,
        )
    else:
        taken = [family.start_position]
        resource_points = _place_clustered(
            rng,
            family,
            family.resource_count,
            family.resource_cluster_count,
            family.resource_cluster_spread,
            taken,
            keep_away,
            keep_radius,
        )
        hazard_points = _place_clustered(
            rng,
            family,
            family.hazard_count,
            family.hazard_cluster_count,
            family.hazard_cluster_spread,
            taken,
            keep_away,
            keep_radius,
        )

    return EnvironmentConfig(
        width=family.width,
        height=family.height,
        initial_position=family.start_position,
        initial_energy=family.initial_energy,
        max_energy=family.max_energy,
        initial_integrity=family.initial_integrity,
        max_integrity=family.max_integrity,
        passive_energy_cost=family.passive_energy_cost,
        move_energy_cost=family.move_energy_cost,
        rest_energy_gain=family.rest_energy_gain,
        # make_world couples the forage cap to the per-resource charge; the
        # family keeps that coupling so "one bite" means the same thing.
        forage_energy_gain=family.resource_energy,
        hazard_damage=family.hazard_damage,
        interaction_radius=family.interaction_radius,
        sensor_radius=family.sensor_radius,
        sensor_noise_std=family.sensor_noise_std,
        max_move_distance=family.max_move_distance,
        resources=tuple(
            Resource(f"food-{index}", x, y, family.resource_energy)
            for index, (x, y) in enumerate(resource_points)
        ),
        hazards=tuple(
            Hazard(f"hazard-{index}", x, y)
            for index, (x, y) in enumerate(hazard_points)
        ),
        seed=seed,
    )


def build_env(family: WorldFamilyConfig, seed: int) -> ViabilityEnv:
    """A ready-to-reset ``ViabilityEnv`` over one generated world."""
    return ViabilityEnv(generate_world(family, seed))


def family_digest(family: WorldFamilyConfig) -> str:
    """Stable SHA-256 over the canonical JSON of the family.

    Episode logs under H2 record ``(family_digest, seed)`` the way phase-0/1
    logs record ``(world_seed, perturbation)``: the digest names the world
    distribution, the seed names the draw. Determinism contract: the digest of
    the table-world family is a constant of this module's behaviour, asserted
    by the tests.
    """
    return hashlib.sha256(_canonical_json(family).encode("utf-8")).hexdigest()


def family_to_json(family: WorldFamilyConfig) -> str:
    """Canonical serialization for logs and manifests (sorted keys, no spaces)."""
    return _canonical_json(family)


def family_from_json(text: str, verify_digest: str | None = None) -> WorldFamilyConfig:
    """Rebuild a family from its canonical JSON; optionally check its digest.

    This is the replay-side half of the contract: a log that stored
    ``family_to_json`` + ``family_digest`` rebuilds the exact family, and a
    tampered payload is refused instead of silently reinterpreted.
    """
    data = json.loads(text)
    known = {field.name for field in fields(WorldFamilyConfig)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError(f"unknown world-family fields: {unknown}")
    if "start_position" in data:
        data["start_position"] = tuple(data["start_position"])
    family = WorldFamilyConfig(**data)
    if verify_digest is not None and family_digest(family) != verify_digest:
        raise ValueError(
            "world-family digest mismatch: payload does not match the logged digest"
        )
    return family


def world_summary(
    config: EnvironmentConfig, family: WorldFamilyConfig | None = None
) -> dict[str, float | int | str]:
    """Structure descriptors of a generated world, for ledgers and covariates.

    Computed from the config alone (no RNG), so a summary recorded next to an
    episode is exactly as reproducible as the world it describes. Passing the
    family adds its identity fields to the summary.
    """
    resources = [(r.x, r.y) for r in config.resources]
    hazards = [(h.x, h.y) for h in config.hazards]
    area = config.width * config.height
    summary: dict[str, float | int | str] = {
        "seed": config.seed,
        "width": config.width,
        "height": config.height,
        "resource_count": len(resources),
        "hazard_count": len(hazards),
        "resource_density": len(resources) / area,
        "hazard_density": len(hazards) / area,
        "total_food_energy": sum(r.energy for r in config.resources),
        "resource_nearest_neighbor_mean": _mean_nearest_neighbor(resources),
        "hazard_nearest_neighbor_mean": _mean_nearest_neighbor(hazards),
        "max_move_distance": config.max_move_distance,
        "sensor_radius": config.sensor_radius,
        "initial_energy": config.initial_energy,
        "max_energy": config.max_energy,
        "hazard_damage": config.hazard_damage,
        "passive_energy_cost": config.passive_energy_cost,
        "move_energy_cost": config.move_energy_cost,
    }
    if family is not None:
        summary["family_id"] = family.family_id
        summary["family_provenance"] = family.provenance
        summary["family_digest"] = family_digest(family)
    return summary


# -- placement internals ------------------------------------------------------

def _place_sequence(
    rng: random.Random,
    family: WorldFamilyConfig,
    target: int,
    taken: list[tuple[float, float]],
    keep_away: tuple[float, float],
    keep_radius: float,
    stop_on_failure: bool,
) -> list[tuple[float, float]]:
    """Rejection-place ``target`` points; bit-exact mirror of episode._place.

    With the table constants the draw order and arguments match
    ``episode._place`` call for call: two ``rng.uniform(margin, size - margin)``
    draws per attempt, x then y. ``stop_on_failure=True`` reproduces
    make_world's ``break`` on the first failed placement (only reachable when
    the box saturates; never with the table-world constants).
    """
    placed: list[tuple[float, float]] = []
    for _ in range(target):
        point = _place_one(
            rng,
            family,
            taken,
            lambda: (
                rng.uniform(family.placement_margin, family.width - family.placement_margin),
                rng.uniform(family.placement_margin, family.height - family.placement_margin),
            ),
            keep_away,
            keep_radius,
        )
        if point is None:
            if stop_on_failure:
                break
            continue
        taken.append(point)
        placed.append(point)
    return placed


def _place_clustered(
    rng: random.Random,
    family: WorldFamilyConfig,
    target: int,
    cluster_count: int,
    spread: float,
    taken: list[tuple[float, float]],
    keep_away: tuple[float, float],
    keep_radius: float,
) -> list[tuple[float, float]]:
    """Clustered placement: centers first, then Gaussian members around them.

    Centers are generator scaffolding, *not* world entities: they are placed
    with the same accept rule (margin box, min separation from each other and
    from entities placed so far, start-clear radius), but only members enter
    ``taken``. A member is rejected and redrawn when its candidate point leaves
    the margin box, sits inside the start-clear radius, or violates the minimum
    separation against an already-placed *entity* — the separation list is
    entities only, so a member may sit on its own center and ``spread=0``
    collapses a cluster to exactly one member rather than to nothing. After
    PLACEMENT_ATTEMPTS failed tries a member is skipped (actual count <=
    target, recorded in the config, never silently patched). Unlike the
    uniform path this consumes ``gauss`` draws, so clustered worlds are
    deliberately NOT stream-compatible with make_world.
    """
    if target <= 0:
        return []
    # Centers go into a scratch copy so they constrain each other (and see
    # entities placed so far) without entering the world's entity list.
    center_taken = list(taken)
    centers = _place_sequence(
        rng,
        family,
        min(cluster_count, target),
        center_taken,
        keep_away=keep_away,
        keep_radius=keep_radius,
        stop_on_failure=True,
    )
    if not centers:
        return []

    base, extra = divmod(target, len(centers))
    placed: list[tuple[float, float]] = []
    for index, center in enumerate(centers):
        member_target = base + (1 if index < extra else 0)
        for _ in range(member_target):
            point = _place_one(
                rng,
                family,
                taken,
                lambda c=center: (
                    c[0] + rng.gauss(0.0, spread),
                    c[1] + rng.gauss(0.0, spread),
                ),
                keep_away,
                keep_radius,
            )
            if point is None:
                continue  # dense clusters may saturate; skipped, not shifted
            taken.append(point)
            placed.append(point)
    return placed


def _place_one(
    rng: random.Random,
    family: WorldFamilyConfig,
    taken: list[tuple[float, float]],
    draw,
    keep_away: tuple[float, float],
    keep_radius: float,
) -> tuple[float, float] | None:
    """Rejection loop shared by both modes: PLACEMENT_ATTEMPTS tries, then None.

    The candidate generator ``draw`` encapsulates the only difference between
    modes (box-uniform vs cluster-Gaussian); the accept/reject rule here is
    identical to ``episode._place``'s: inside the margin box, min-separation
    from everything already taken, outside the start-clear radius.
    """
    for _ in range(PLACEMENT_ATTEMPTS):
        x, y = draw()
        if not (
            family.placement_margin <= x <= family.width - family.placement_margin
            and family.placement_margin <= y <= family.height - family.placement_margin
        ):
            continue
        if any(math.dist((x, y), other) < family.min_separation for other in taken):
            continue
        if math.dist((x, y), keep_away) < keep_radius:
            continue
        return (x, y)
    return None


def _canonical_json(family: WorldFamilyConfig) -> str:
    return json.dumps(
        asdict(family), sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )


def _mean_nearest_neighbor(points: list[tuple[float, float]]) -> float:
    if len(points) < 2:
        return 0.0
    total = 0.0
    for index, (x, y) in enumerate(points):
        others = points[:index] + points[index + 1 :]
        total += min(math.hypot(ox - x, oy - y) for ox, oy in others)
    return total / len(points)
