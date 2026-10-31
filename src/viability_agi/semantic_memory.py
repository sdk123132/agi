"""H3 cross-generation semantic memory v1 (docs/35 §2-§3).

One semantic memory entry = one audited life: behavior statistics recomputed
deterministically from the episode event log (never taken from the LLM), a
controlled tag vocabulary derived mechanically from those statistics and the
world-family summary, and an LLM narrative that is display/audit view only.

Discipline boundaries inherited from docs/35 §0/§2 (all load-bearing here):

  * ``llm_generated`` is an entry-level constant ``True``: the whole entry
    collection is a derivative of the narration pipeline and never enters an
    evidence chain; only "which entries were retrieved, with what parameters"
    is ever recorded into summaries;
  * ``behavior_stats`` are recomputed from the source log (``stats_source =
    "event-log-recompute"``); two independent recomputes must agree bitwise;
  * retrieval and tier mapping are PURE functions of (entries, query) — no
    clock, no RNG, no I/O in the scoring path — so a retrieval result can be
    written into an audit record and replayed bitwise (docs/35 §2.3);
  * the store is append-only JSONL with an entry-level SHA-256 hash chain in
    the style of ``event_log.py``, plus a manifest whose ``entry_sha256`` is
    cross-checked on every load; any mismatch is fail-closed.

This module imports NOTHING from the rest of the package (docs/35 §3.4:
"不 import 任何神经模块") — it is pure stdlib and duck-types the world family
via :func:`family_summary_from_family`.

Registered draft constants (docs/35 §2.2/§2.3/§3.3; D2 ruling: draft defaults
stand until the Day-3 pilot, then they are frozen into the pre-registration):
retrieval weights, Gaussian sigmas, tag thresholds and the three-tier
``trip_margin`` mapping all live in the constant block below, centrally, for
registration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import statistics
from typing import Any, Iterable, NamedTuple, Sequence

# -- schema --------------------------------------------------------------------

SCHEMA_VERSION = 1
STATS_SOURCE = "event-log-recompute"
PIPELINE_VERSION = "semantic-memory-v1"
STORE_FILENAME = "semantic_memory.jsonl"
MANIFEST_FILENAME = "manifest.jsonl"
GENESIS_PREVIOUS_HASH = "0" * 64

ENTRY_FIELDS = (
    "memory_id",
    "schema_version",
    "llm_generated",
    "model",
    "generation",
    "family_id",
    "family_digest",
    "family_summary",
    "world_seed",
    "source_log",
    "source_log_sha256",
    "narrative",
    "behavior_stats",
    "stats_source",
    "tags",
    "created_utc",
    "pipeline_version",
)

# -- retrieval constants (docs/35 §2.3 draft defaults; D2) ----------------------

FAMILY_MATCH_FULL = 1.0       # identical family_digest
FAMILY_MATCH_LAYOUT_ONLY = 0.5  # digest mismatch, same layout_mode (fallback)
FAMILY_MATCH_NONE = 0.0

RETRIEVAL_WEIGHTS = {
    "family": 0.4,
    "world": 0.3,
    "stats": 0.2,
    "tag": 0.1,
}

# World-structure dimensions and their Gaussian scales (table-world scale).
WORLD_SUMMARY_KEYS = (
    "resource_count",
    "hazard_count",
    "hazard_damage",
    "resource_energy",
    "width",
    "height",
)
WORLD_SIGMAS = {
    "resource_count": 10.0,
    "hazard_count": 5.0,
    "hazard_damage": 6.0,
    "resource_energy": 10.0,
    "width": 10.0,
    "height": 10.0,
}

# Behavior-statistic dimensions and their Gaussian scales (docs/35 §2.3:
# draft defaults span the v0 range 38 steps / 1 meal .. 300 steps / 114 meals).
BEHAVIOR_STAT_KEYS = (
    "steps_survived",
    "forage_count",
    "energy_gained",
    "damage_count",
)
STATS_SIGMAS = {
    "steps_survived": 150.0,
    "forage_count": 30.0,
    "energy_gained": 100.0,
    "damage_count": 5.0,
}

DEFAULT_K = 3

REQUIRED_FAMILY_SUMMARY_KEYS = frozenset(WORLD_SUMMARY_KEYS) | {"layout_mode"}
# Registered body-parameter subset stored with each entry (docs/35 §2.1-3),
# so retrieval and tag derivation never need to consult the family registry.
BODY_SUMMARY_KEYS = (
    "initial_energy",
    "initial_integrity",
    "passive_energy_cost",
    "move_energy_cost",
)
LAYOUT_MODES = ("uniform", "clustered")

# -- tier-mapping constants (docs/35 §3.3 mechanism (a); D1/D2 rulings) ---------

TIER_THRESHOLDS = {
    "damage_per_50_steps": 1.0,  # θ_d: avg hazard hits per 50 steps
    "steps_low": 100.0,          # θ_s: short historical life
    "forage_density": 0.1,       # θ_f: same threshold as the forage-rich tag
    "steps_long": 150.0,         # θ_l: same threshold as the long-life tag
}
# docs/35 §11 D1 ruling: CAUTIOUS 10.0 / NEUTRAL 5.0 / BOLD 2.5 on trip_margin.
TRIP_MARGIN_BY_TIER = {
    "CAUTIOUS": 10.0,
    "NEUTRAL": 5.0,
    "BOLD": 2.5,
}
DEFAULT_TIER = "NEUTRAL"

# -- controlled tag vocabulary (docs/35 §2.2 draft defaults; D2) -----------------

TAG_THRESHOLDS = {
    "early_death_max_steps": 50,       # steps_survived < 50
    "short_life_max_steps": 150,       # 50 <= steps < 150
    "forage_rich_min_density": 0.1,    # forage_count / max(1, steps) >= 0.1
    "forage_poor_max_density": 0.04,   # forage_count / max(1, steps) < 0.04
    "damage_heavy_min_count": 3,       # absolute count; 5x12 = death on table
    "table_hazard_pressure": 0.02,     # docs/26 §2, docs/31 §3: 8 / 400
    "table_resource_pressure": 0.06,   # 24 / 400
    "dense_pressure_multiplier": 2.0,  # dense iff pressure > 2x table baseline
    "sparse_pressure_multiplier": 0.5, # sparse iff pressure < 0.5x baseline
    "table_hazard_damage": 12.0,       # hard iff > 12.0, mild iff < 12.0
    "table_resource_energy": 25.0,     # thin iff < 25.0, rich iff > 25.0
}

CONTROLLED_TAG_VOCABULARY = frozenset(
    {
        "lived-full",
        "early-death",
        "short-life",
        "long-life",
        "forage-rich",
        "forage-poor",
        "damage-heavy",
        "damage-free",
        "layout-uniform",
        "layout-clustered",
        "hazard-dense",
        "hazard-sparse",
        "resource-dense",
        "resource-sparse",
        "hazard-hard",
        "hazard-mild",
        "food-thin",
        "food-rich",
    }
)

# World-side tags can be formed for a QUERY (a family is known before a life
# starts); behavior-side tags need a lived life and are honestly left empty on
# the query side of the life-start retrieval mode (docs/35 §2.3 tag term).
WORLD_SIDE_TAGS = frozenset(
    {
        "layout-uniform",
        "layout-clustered",
        "hazard-dense",
        "hazard-sparse",
        "resource-dense",
        "resource-sparse",
        "hazard-hard",
        "hazard-mild",
        "food-thin",
        "food-rich",
    }
)
BEHAVIOR_SIDE_TAGS = CONTROLLED_TAG_VOCABULARY - WORLD_SIDE_TAGS

_BEHAVIOR_STATS_KEYS_REQUIRED = frozenset(BEHAVIOR_STAT_KEYS) | {"died", "lived_full"}


# -- errors ----------------------------------------------------------------------


class SemanticMemoryError(Exception):
    """Base class for semantic-memory failures."""


class SemanticMemoryValidationError(SemanticMemoryError, ValueError):
    """An entry (or query) violates the v1 schema / controlled vocabulary."""


class SemanticMemoryIntegrityError(SemanticMemoryError):
    """Store file, hash chain or manifest failed verification (fail-closed)."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = list(problems)
        super().__init__("; ".join(self.problems) or "unknown integrity problem")


# -- small helpers ----------------------------------------------------------------


def canonical_json(payload: Any) -> str:
    """Canonical serialization for hashing, mirroring ``event_log._hash``."""
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def entry_sha256(entry: dict[str, Any]) -> str:
    """SHA-256 over the canonical JSON of the entry (manifest cross-check key)."""
    return sha256_text(canonical_json(entry))


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """Read a JSONL file into dicts, ignoring blank lines."""
    text = Path(path).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def source_log_stem(source_log: str) -> str:
    """Platform-independent stem of the recorded source-log path."""
    return PurePosixPath(source_log.replace("\\", "/")).stem


def derive_memory_id(generation: int, source_log: str, source_log_sha256: str) -> str:
    """``sem-g<generation>-<log stem>-<sha256[:8]>`` (docs/35 §2.1-5).

    Same source log re-imported into the same generation yields the same id,
    which makes ingestion naturally idempotent.
    """
    return f"sem-g{generation}-{source_log_stem(source_log)}-{source_log_sha256[:8]}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# -- entry schema -----------------------------------------------------------------


def validate_entry(entry: dict[str, Any]) -> None:
    """Full v1 entry validation. Raises SemanticMemoryValidationError.

    Mechanical, side-effect free; used at construction, at append and on load,
    so a hand-edited or downgraded entry cannot enter the store silently.
    """

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise SemanticMemoryValidationError(message)

    def require_int(name: str, value: Any, minimum: int) -> None:
        require(
            isinstance(value, int) and not isinstance(value, bool),
            f"{name} must be an int, got {value!r}",
        )
        require(value >= minimum, f"{name}={value} below minimum {minimum}")

    def require_number(name: str, value: Any, minimum: float = 0.0) -> None:
        require(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value)),
            f"{name} must be a finite number, got {value!r}",
        )
        require(float(value) >= minimum, f"{name}={value} below minimum {minimum}")

    def require_hex64(name: str, value: Any) -> None:
        require(
            isinstance(value, str)
            and len(value) == 64
            and all(c in "0123456789abcdef" for c in value),
            f"{name} must be a 64-char lowercase hex digest, got {value!r}",
        )

    require(isinstance(entry, dict), "entry must be a dict")
    unknown = sorted(set(entry) - set(ENTRY_FIELDS))
    require(not unknown, f"unknown entry fields: {unknown}")
    missing = sorted(set(ENTRY_FIELDS) - set(entry))
    require(not missing, f"missing entry fields: {missing}")

    require(entry["schema_version"] == SCHEMA_VERSION, "schema_version must be 1")
    # Entry-level constant-true marker: the whole collection derives from the
    # LLM narration pipeline and never enters an evidence chain (docs/35 §2.1-7).
    require(entry["llm_generated"] is True, "llm_generated must be exactly True")
    require(
        entry["model"] is None or isinstance(entry["model"], str),
        "model must be a string or null",
    )

    require_int("generation", entry["generation"], 1)
    require(
        isinstance(entry["family_id"], str) and entry["family_id"],
        "family_id must be a non-empty string",
    )
    require_hex64("family_digest", entry["family_digest"])
    require_int("world_seed", entry["world_seed"], 0)

    summary = entry["family_summary"]
    require(isinstance(summary, dict), "family_summary must be a dict")
    for key in WORLD_SUMMARY_KEYS:
        require(key in summary, f"family_summary missing registered key {key!r}")
        require_number(f"family_summary.{key}", summary[key])
    require(
        summary.get("layout_mode") in LAYOUT_MODES,
        f"family_summary.layout_mode must be one of {LAYOUT_MODES}",
    )
    for key in BODY_SUMMARY_KEYS:
        if key in summary:
            require_number(f"family_summary.{key}", summary[key])

    require(
        isinstance(entry["source_log"], str) and entry["source_log"],
        "source_log must be a non-empty string",
    )
    require_hex64("source_log_sha256", entry["source_log_sha256"])
    require(isinstance(entry["narrative"], str), "narrative must be a string")

    stats = entry["behavior_stats"]
    require(isinstance(stats, dict), "behavior_stats must be a dict")
    require(
        set(stats) == set(_BEHAVIOR_STATS_KEYS_REQUIRED),
        f"behavior_stats must have exactly the keys {sorted(_BEHAVIOR_STATS_KEYS_REQUIRED)}",
    )
    require_int("steps_survived", stats["steps_survived"], 0)
    require_int("forage_count", stats["forage_count"], 0)
    require_int("damage_count", stats["damage_count"], 0)
    require_number("energy_gained", stats["energy_gained"])
    require(isinstance(stats["died"], bool), "died must be a bool")
    require(isinstance(stats["lived_full"], bool), "lived_full must be a bool")

    require(entry["stats_source"] == STATS_SOURCE, "stats_source must be event-log-recompute")

    tags = entry["tags"]
    require(
        isinstance(tags, list) and all(isinstance(t, str) for t in tags),
        "tags must be a list of strings",
    )
    require(len(set(tags)) == len(tags), "tags must be unique")
    outside = sorted(set(tags) - CONTROLLED_TAG_VOCABULARY)
    require(not outside, f"tags outside the controlled vocabulary: {outside}")
    require(tags == sorted(tags), "tags must be sorted (mechanical derivation order)")

    require(
        isinstance(entry["created_utc"], str) and entry["created_utc"],
        "created_utc must be a non-empty string",
    )
    require(
        isinstance(entry["pipeline_version"], str) and entry["pipeline_version"],
        "pipeline_version must be a non-empty string",
    )

    expected_id = derive_memory_id(
        entry["generation"], entry["source_log"], entry["source_log_sha256"]
    )
    require(
        entry["memory_id"] == expected_id,
        f"memory_id {entry['memory_id']!r} does not match the derivation {expected_id!r}",
    )


@dataclass
class SemanticMemoryEntry:
    """One audited life in the cross-generation memory (docs/35 §2.1)."""

    memory_id: str
    generation: int
    family_id: str
    family_digest: str
    family_summary: dict[str, Any] = field(default_factory=dict)
    world_seed: int = 0
    source_log: str = ""
    source_log_sha256: str = ""
    behavior_stats: dict[str, Any] = field(default_factory=dict)
    created_utc: str = ""
    narrative: str = ""
    tags: list[str] = field(default_factory=list)
    model: str | None = None
    llm_generated: bool = True
    schema_version: int = SCHEMA_VERSION
    stats_source: str = STATS_SOURCE
    pipeline_version: str = PIPELINE_VERSION

    def __post_init__(self) -> None:
        # Canonicalize the one float-bearing stat so two constructions of the
        # same life serialize identically (int 0 vs float 0.0 in JSON).
        stats = dict(self.behavior_stats)
        if "energy_gained" in stats:
            stats["energy_gained"] = float(stats["energy_gained"])
        self.behavior_stats = stats
        self.tags = list(self.tags)
        self.family_summary = dict(self.family_summary)
        validate_entry(self.to_dict())

    def to_dict(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in ENTRY_FIELDS}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SemanticMemoryEntry":
        if not isinstance(data, dict):
            raise SemanticMemoryValidationError("entry must be a dict")
        unknown = sorted(set(data) - set(ENTRY_FIELDS))
        if unknown:
            raise SemanticMemoryValidationError(f"unknown entry fields: {unknown}")
        missing = sorted(set(ENTRY_FIELDS) - set(data))
        if missing:
            raise SemanticMemoryValidationError(f"missing entry fields: {missing}")
        return cls(**data)


# -- deterministic statistics recompute (docs/35 §2.1-2) ---------------------------


def recompute_behavior_stats(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Recompute behavior statistics from raw episode event-log records.

    口径 (docs/35 §2.1-2, mirroring ``llm_narrate.narrate_episode``'s extraction
    and ``episodic_action_probe.damage_events_per_hundred``'s counting):

      * ``steps_survived`` = number of ``step`` events;
      * ``forage_count``   = step events with non-empty ``info.consumed_resource_id``;
      * ``energy_gained``  = sum of ``info.energy_gained`` (``math.fsum``: exact,
        order-independent — two independent recomputes agree bitwise);
      * ``died`` / ``lived_full`` = last step's ``observation.alive``;
      * ``damage_count``   = number of times ``observation.integrity`` drops
        across the step sequence, baseline taken from the ``reset`` record
        (v1-new口径; v0 narration has no damage figure).

    Requires the log to start with a ``reset`` event and contain >= 1 step
    event; anything else raises ``ValueError`` (an audit treats that as a
    failed recompute, never as a silent zero).
    """
    if not records:
        raise ValueError("episode log is empty")
    if records[0].get("event_type") != "reset":
        raise ValueError("episode log must start with a reset event")
    reset_observation = records[0].get("payload", {}).get("observation", {})
    previous_integrity = float(reset_observation["integrity"])

    steps = [record for record in records if record.get("event_type") == "step"]
    if not steps:
        raise ValueError("episode log has no step events")

    forage_count = 0
    energy_readings: list[float] = []
    damage_count = 0
    for record in steps:
        info = record.get("payload", {}).get("info", {})
        if info.get("consumed_resource_id"):
            forage_count += 1
        energy_readings.append(float(info.get("energy_gained", 0.0)))
        integrity = float(record.get("payload", {}).get("observation", {})["integrity"])
        if integrity < previous_integrity:
            damage_count += 1
        previous_integrity = integrity

    alive_last = bool(steps[-1]["payload"]["observation"]["alive"])
    return {
        "steps_survived": len(steps),
        "forage_count": forage_count,
        "energy_gained": math.fsum(energy_readings),
        "damage_count": damage_count,
        "died": not alive_last,
        "lived_full": alive_last,
    }


# -- controlled tag derivation (docs/35 §2.2) ---------------------------------------


def derive_behavior_tags(stats: dict[str, Any]) -> list[str]:
    """Mechanical behavior-side tags from behavior_stats (threshold constants
    in ``TAG_THRESHOLDS``; golden samples: docs/35 §2.2)."""
    thresholds = TAG_THRESHOLDS
    tags: set[str] = set()
    steps = int(stats["steps_survived"])
    if stats["lived_full"]:
        tags.add("lived-full")
    if steps < thresholds["early_death_max_steps"]:
        tags.add("early-death")
    elif steps < thresholds["short_life_max_steps"]:
        tags.add("short-life")
    elif not stats["lived_full"]:
        tags.add("long-life")
    density = stats["forage_count"] / max(1, steps)
    if density >= thresholds["forage_rich_min_density"]:
        tags.add("forage-rich")
    elif density < thresholds["forage_poor_max_density"]:
        tags.add("forage-poor")
    if stats["damage_count"] >= thresholds["damage_heavy_min_count"]:
        tags.add("damage-heavy")
    elif stats["damage_count"] == 0:
        tags.add("damage-free")
    return sorted(tags)


def derive_world_tags(family_summary: dict[str, Any]) -> list[str]:
    """Mechanical world-side tags from the registered family_summary subset."""
    thresholds = TAG_THRESHOLDS
    tags: set[str] = set()
    mode = family_summary.get("layout_mode")
    if mode == "uniform":
        tags.add("layout-uniform")
    elif mode == "clustered":
        tags.add("layout-clustered")
    area = float(family_summary["width"]) * float(family_summary["height"])
    hazard_pressure = float(family_summary["hazard_count"]) / area
    if hazard_pressure > thresholds["table_hazard_pressure"] * thresholds["dense_pressure_multiplier"]:
        tags.add("hazard-dense")
    elif hazard_pressure < thresholds["table_hazard_pressure"] * thresholds["sparse_pressure_multiplier"]:
        tags.add("hazard-sparse")
    resource_pressure = float(family_summary["resource_count"]) / area
    if resource_pressure > thresholds["table_resource_pressure"] * thresholds["dense_pressure_multiplier"]:
        tags.add("resource-dense")
    elif resource_pressure < thresholds["table_resource_pressure"] * thresholds["sparse_pressure_multiplier"]:
        tags.add("resource-sparse")
    hazard_damage = float(family_summary["hazard_damage"])
    if hazard_damage > thresholds["table_hazard_damage"]:
        tags.add("hazard-hard")
    elif hazard_damage < thresholds["table_hazard_damage"]:
        tags.add("hazard-mild")
    resource_energy = float(family_summary["resource_energy"])
    if resource_energy < thresholds["table_resource_energy"]:
        tags.add("food-thin")
    elif resource_energy > thresholds["table_resource_energy"]:
        tags.add("food-rich")
    return sorted(tags)


def derive_tags(stats: dict[str, Any], family_summary: dict[str, Any]) -> list[str]:
    """Full controlled tag set: sorted union of behavior-side and world-side."""
    return sorted(set(derive_behavior_tags(stats)) | set(derive_world_tags(family_summary)))


# -- family-side helpers ------------------------------------------------------------


def family_summary_from_family(family: Any) -> dict[str, Any]:
    """Registered family_summary subset, duck-typed off a WorldFamilyConfig.

    Duck typing keeps this module import-free (docs/35 §3.4); the caller may
    additionally cross-check the counts against ``generate_world`` output.
    """
    summary: dict[str, Any] = {"layout_mode": family.layout_mode}
    for key in WORLD_SUMMARY_KEYS + BODY_SUMMARY_KEYS:
        summary[key] = getattr(family, key)
    return summary


def _entries_of(source: Any) -> list[SemanticMemoryEntry]:
    """Accept a SemanticMemoryStore, a sequence of entries, or raw dicts."""
    if hasattr(source, "entries"):
        return list(source.entries())
    entries = []
    for item in source:
        entries.append(_coerce_entry(item))
    return entries


def _coerce_entry(item: Any) -> SemanticMemoryEntry:
    if isinstance(item, SemanticMemoryEntry):
        return item
    if isinstance(item, dict):
        return SemanticMemoryEntry.from_dict(item)
    raise TypeError(f"not a semantic memory entry: {item!r}")


def family_profile(
    entries: Any,
    family_digest: str | None = None,
    max_generation: int | None = None,
) -> dict[str, Any]:
    """Aggregate profile of audited entries (docs/35 §2.4): mean/sd of the four
    behavior statistics over entries of one family (optionally up to a
    generation), plus ``n_entries``. Pure mechanical aggregation; the mean is
    the life-start query's behavior_stats input (docs/35 §2.3 S term).

    ``sd`` is the sample sd (``statistics.stdev``) for n >= 2, else 0.0.
    With no matching entries ``mean``/``sd`` are empty and ``n_entries`` is 0.
    """
    selected = []
    for entry in _entries_of(entries):
        if family_digest is not None and entry.family_digest != family_digest:
            continue
        if max_generation is not None and entry.generation > max_generation:
            continue
        selected.append(entry)
    if not selected:
        return {"n_entries": 0, "mean": {}, "sd": {}}
    mean = {
        key: statistics.fmean(e.behavior_stats[key] for e in selected)
        for key in BEHAVIOR_STAT_KEYS
    }
    sd = {
        key: (
            statistics.stdev([e.behavior_stats[key] for e in selected])
            if len(selected) >= 2
            else 0.0
        )
        for key in BEHAVIOR_STAT_KEYS
    }
    return {"n_entries": len(selected), "mean": mean, "sd": sd}


# -- retrieval (docs/35 §2.3) ---------------------------------------------------------


class RetrievalHit(NamedTuple):
    entry: SemanticMemoryEntry
    score: float
    components: dict[str, float]


class RetrievalQuery(NamedTuple):
    family_digest: str
    family_summary: dict[str, Any]
    behavior_stats: dict[str, float]
    tags: tuple[str, ...]


def build_life_start_query(
    family_digest: str,
    family_summary: dict[str, Any],
    profile: dict[str, Any],
) -> RetrievalQuery | None:
    """Life-start query (docs/35 §3.1 default mode): behavior_stats come from
    the audited family profile's means; query tags carry ONLY world-side tags
    (behavior-side tags have no query value — honestly empty, docs/35 §2.3).

    Returns None when the profile is empty (caller falls back to NEUTRAL).
    """
    if profile.get("n_entries", 0) <= 0:
        return None
    stats = {
        key: float(profile["mean"][key])  # type: ignore[index]
        for key in BEHAVIOR_STAT_KEYS
    }
    return RetrievalQuery(
        family_digest=family_digest,
        family_summary=dict(family_summary),
        behavior_stats=stats,
        tags=tuple(derive_world_tags(family_summary)),
    )


def _validate_query_summary(summary: dict[str, Any]) -> None:
    if not isinstance(summary, dict):
        raise SemanticMemoryValidationError("query family_summary must be a dict")
    missing = sorted(REQUIRED_FAMILY_SUMMARY_KEYS - set(summary))
    if missing:
        raise SemanticMemoryValidationError(
            f"query family_summary missing registered keys: {missing}"
        )
    for key in WORLD_SUMMARY_KEYS:
        value = summary[key]
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
            raise SemanticMemoryValidationError(
                f"query family_summary.{key} must be a finite number"
            )


def _validate_query_stats(stats: dict[str, Any]) -> None:
    if not isinstance(stats, dict):
        raise SemanticMemoryValidationError("query behavior_stats must be a dict")
    missing = sorted(set(BEHAVIOR_STAT_KEYS) - set(stats))
    if missing:
        raise SemanticMemoryValidationError(
            f"query behavior_stats missing keys: {missing}"
        )
    for key in BEHAVIOR_STAT_KEYS:
        value = stats[key]
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
            raise SemanticMemoryValidationError(
                f"query behavior_stats.{key} must be a finite number"
            )


def _family_term(query_digest: str, query_summary: dict[str, Any], entry: SemanticMemoryEntry) -> float:
    if entry.family_digest == query_digest:
        return FAMILY_MATCH_FULL
    if entry.family_summary.get("layout_mode") == query_summary.get("layout_mode"):
        return FAMILY_MATCH_LAYOUT_ONLY
    return FAMILY_MATCH_NONE


def _world_term(query_summary: dict[str, Any], entry: SemanticMemoryEntry) -> float:
    exponent = 0.0
    summary = entry.family_summary
    for key in WORLD_SUMMARY_KEYS:  # fixed order -> fixed float op order
        sigma = WORLD_SIGMAS[key]
        delta = float(query_summary[key]) - float(summary[key])
        exponent += (delta * delta) / (2.0 * sigma * sigma)
    return math.exp(-exponent)


def _stats_term(query_stats: dict[str, Any], entry: SemanticMemoryEntry) -> float:
    exponent = 0.0
    stats = entry.behavior_stats
    for key in BEHAVIOR_STAT_KEYS:  # fixed order -> fixed float op order
        sigma = STATS_SIGMAS[key]
        delta = float(query_stats[key]) - float(stats[key])
        exponent += (delta * delta) / (2.0 * sigma * sigma)
    return math.exp(-exponent)


def _tag_term(query_tags: Iterable[str], entry: SemanticMemoryEntry) -> float:
    overlap = len(set(query_tags) & set(entry.tags))
    return overlap / max(1, len(entry.tags))


def retrieve(
    store: Any,
    query_family_digest: str,
    query_family_summary: dict[str, Any],
    query_behavior_stats: dict[str, Any],
    k: int = DEFAULT_K,
    query_tags: Iterable[str] = (),
) -> list[RetrievalHit]:
    """Structured retrieval, pure function of (entries, query) (docs/35 §2.3).

    ``score = 0.4*F + 0.3*W + 0.2*S + 0.1*T`` with F in {1.0, 0.5, 0} by
    family_digest / layout_mode fallback, W and S Gaussian kernels over the
    registered summary/stat subsets, and T the controlled-tag overlap ratio.
    Ranking: score descending, ties broken by ``memory_id`` ascending;
    top-k (default 3); entries with score <= 0 are not returned; an empty
    store returns [] (caller falls back to the NEUTRAL prior, docs/35 §3.3).
    """
    if not isinstance(k, int) or isinstance(k, bool):
        raise TypeError("k must be an int")
    if k < 0:
        raise ValueError("k must be >= 0")
    _validate_query_summary(query_family_summary)
    _validate_query_stats(query_behavior_stats)
    query_tags = tuple(query_tags)

    hits: list[RetrievalHit] = []
    for entry in _entries_of(store):
        family = _family_term(query_family_digest, query_family_summary, entry)
        world = _world_term(query_family_summary, entry)
        stats = _stats_term(query_behavior_stats, entry)
        tag = _tag_term(query_tags, entry)
        weights = RETRIEVAL_WEIGHTS
        score = (
            weights["family"] * family
            + weights["world"] * world
            + weights["stats"] * stats
            + weights["tag"] * tag
        )
        if score <= 0.0:
            continue
        hits.append(
            RetrievalHit(
                entry=entry,
                score=score,
                components={"family": family, "world": world, "stats": stats, "tag": tag},
            )
        )
    hits.sort(key=lambda hit: (-hit.score, hit.entry.memory_id))
    return hits[:k]


# -- three-tier trip_margin mapping (docs/35 §3.3 mechanism (a); D1 ruling) --------


class TierDecision(NamedTuple):
    tier: str
    trip_margin: float
    aggregates: dict[str, float | int | None]


def map_to_trip_margin(
    hits: Sequence[Any], thresholds: dict[str, float] | None = None
) -> TierDecision:
    """Sim-weighted aggregate of retrieved entries -> one of three tiers.

    Aggregates (docs/35 §3.3): ``p_steps`` = sim-weighted mean of
    steps_survived; ``p_forage_density`` = sim-weighted mean of
    forage_count/max(1, steps); ``p_damage50`` = sim-weighted mean of
    damage_count*50/max(1, steps) (per-50-step normalization so long lives do
    not dilute short ones). ``RetrievalHit`` items contribute their retrieval
    score as sim; bare entries contribute sim 1.0 (uniform).

    Decision order: CAUTIOUS (``p_damage50 > θ_d`` OR ``p_steps < θ_s``) wins
    over BOLD (``p_forage_density > θ_f`` AND ``p_steps > θ_l``); everything
    else is NEUTRAL. Empty input -> NEUTRAL = the registered default, which is
    exactly the off-state behavior (docs/35 §3.3-3).
    """
    active = {**TIER_THRESHOLDS, **(thresholds or {})}
    scored: list[tuple[SemanticMemoryEntry, float]] = []
    for item in hits:
        if isinstance(item, RetrievalHit):
            scored.append((item.entry, float(item.score)))
        else:
            scored.append((_coerce_entry(item), 1.0))
    if not scored:
        return TierDecision(
            tier=DEFAULT_TIER,
            trip_margin=TRIP_MARGIN_BY_TIER[DEFAULT_TIER],
            aggregates={
                "p_steps": None,
                "p_forage_density": None,
                "p_damage50": None,
                "n_hits": 0,
            },
        )

    total_sim = math.fsum(sim for _entry, sim in scored)
    if total_sim <= 0.0:
        raise ValueError("retrieval similarities must sum to a positive value")

    def weighted_mean(value_of) -> float:
        return math.fsum(sim * value_of(entry) for entry, sim in scored) / total_sim

    p_steps = weighted_mean(lambda e: float(e.behavior_stats["steps_survived"]))
    p_forage_density = weighted_mean(
        lambda e: e.behavior_stats["forage_count"] / max(1, int(e.behavior_stats["steps_survived"]))
    )
    p_damage50 = weighted_mean(
        lambda e: e.behavior_stats["damage_count"] * 50.0
        / max(1, int(e.behavior_stats["steps_survived"]))
    )

    if (
        p_damage50 > active["damage_per_50_steps"]
        or p_steps < active["steps_low"]
    ):
        tier = "CAUTIOUS"
    elif (
        p_forage_density > active["forage_density"]
        and p_steps > active["steps_long"]
    ):
        tier = "BOLD"
    else:
        tier = DEFAULT_TIER
    return TierDecision(
        tier=tier,
        trip_margin=TRIP_MARGIN_BY_TIER[tier],
        aggregates={
            "p_steps": p_steps,
            "p_forage_density": p_forage_density,
            "p_damage50": p_damage50,
            "n_hits": len(scored),
        },
    )


# -- entry construction from an episode log -------------------------------------------


def build_entry_from_episode_log(
    log_path: str | Path,
    generation: int,
    family_id: str,
    family_digest: str,
    family_summary: dict[str, Any],
    *,
    world_seed: int | None = None,
    narrative: str = "",
    model: str | None = None,
    source_log: str | None = None,
    created_utc: str | None = None,
    pipeline_version: str = PIPELINE_VERSION,
) -> SemanticMemoryEntry:
    """Build one validated entry from an episode JSONL event log.

    Deterministic recompute only: behavior statistics come from
    :func:`recompute_behavior_stats` on the log's records; tags from
    :func:`derive_tags`; the narrative is whatever the caller supplies (LLM
    product, or empty in the offline-degraded mode — the structured channel
    never depends on LLM availability, docs/35 §10 D8). ``source_log`` fixes
    the recorded provenance path (defaults to the given path in POSIX form);
    ``world_seed`` defaults to the reset payload's value.
    """
    path = Path(log_path)
    records = read_jsonl(path)
    if not records or records[0].get("event_type") != "reset":
        raise ValueError(f"{path}: not an episode log (no leading reset event)")
    stats = recompute_behavior_stats(records)
    if world_seed is None:
        payload_seed = records[0].get("payload", {}).get("world_seed", 0)
        world_seed = int(payload_seed)
    digest = sha256_bytes(path.read_bytes())
    recorded_source = source_log if source_log is not None else path.as_posix()
    memory_id = derive_memory_id(generation, recorded_source, digest)
    tags = derive_tags(stats, family_summary)
    return SemanticMemoryEntry(
        memory_id=memory_id,
        generation=generation,
        family_id=family_id,
        family_digest=family_digest,
        family_summary=dict(family_summary),
        world_seed=int(world_seed),
        source_log=recorded_source,
        source_log_sha256=digest,
        behavior_stats=stats,
        created_utc=created_utc or utc_now_iso(),
        narrative=narrative,
        tags=tags,
        model=model,
        llm_generated=True,
        schema_version=SCHEMA_VERSION,
        stats_source=STATS_SOURCE,
        pipeline_version=pipeline_version,
    )


# -- eval-side per-life injection (docs/35 §3.1/§3.3/§3.4; D1/D3/D8 rulings) --------


class SemanticPriorInjector:
    """Life-start retrieval -> trip_margin tier, with the protocol trail.

    The eval constructs one injector at startup (fail-closed store load) and
    calls :meth:`life_start` exactly once per life, before its first action
    (D3: retrieval once at life start; the tier is constant within a life).
    The returned row doubles as the per-life protocol record of docs/35 §3.4
    (top-k memory_ids, scores, tier, effective trip_margin) — the eval copies
    :attr:`lives` into its summary's protocol block.

    Profile resolution (docs/35 §2.4/§6.2): the query family's own audited
    profile when it has entries ("family"); otherwise the global profile over
    all audited entries ("global") — an unseen family then retrieves through
    the digest-mismatch path (F=0.5/0), which IS the gen-2 test condition;
    with no audited entries at all ("empty") the row falls back to NEUTRAL =
    the registered default, mathematically the off state (docs/35 §3.3-3).
    """

    def __init__(
        self,
        store_dir: str | Path,
        k: int = DEFAULT_K,
        *,
        max_generation: int | None = None,
    ) -> None:
        self.store = SemanticMemoryStore(store_dir)
        self.store_dir = Path(store_dir)
        self.k = int(k)
        if self.k < 1:
            raise ValueError(f"k must be >= 1, got {self.k}")
        self.max_generation = max_generation
        self.lives: list[dict[str, Any]] = []
        self._profile_cache: dict[str, tuple[str, dict[str, Any]]] = {}

    def profile_for(self, family_digest: str) -> tuple[str, dict[str, Any]]:
        """(profile_source, profile) with the unseen-family fallback above."""
        if family_digest not in self._profile_cache:
            family = family_profile(
                self.store,
                family_digest=family_digest,
                max_generation=self.max_generation,
            )
            if family["n_entries"] > 0:
                self._profile_cache[family_digest] = ("family", family)
            else:
                everything = family_profile(
                    self.store, max_generation=self.max_generation
                )
                source = "global" if everything["n_entries"] > 0 else "empty"
                self._profile_cache[family_digest] = (source, everything)
        return self._profile_cache[family_digest]

    def life_start(
        self,
        condition: str,
        seed: int,
        family_id: str,
        family_digest: str,
        family_summary: dict[str, Any],
    ) -> dict[str, Any]:
        """One life's retrieval; returns (and records) its protocol row."""
        profile_source, profile = self.profile_for(family_digest)
        row: dict[str, Any] = {
            "condition": condition,
            "seed": int(seed),
            "family_id": family_id,
            "family_digest": family_digest,
            "k": self.k,
            "profile_source": profile_source,
            "memory_ids": [],
            "scores": [],
            "tier": DEFAULT_TIER,
            "trip_margin": TRIP_MARGIN_BY_TIER[DEFAULT_TIER],
        }
        if profile_source == "empty":
            row["fallback"] = "empty-store"
            self.lives.append(row)
            return row

        query = build_life_start_query(family_digest, family_summary, profile)
        hits = retrieve(
            self.store,
            query.family_digest,
            query.family_summary,
            query.behavior_stats,
            k=self.k,
            query_tags=query.tags,
        )
        decision = map_to_trip_margin(hits)
        row["memory_ids"] = [hit.entry.memory_id for hit in hits]
        row["scores"] = [hit.score for hit in hits]
        row["tier"] = decision.tier
        row["trip_margin"] = decision.trip_margin
        if not hits:
            row["fallback"] = "no-hit"
        elif hits[0].components["family"] == FAMILY_MATCH_FULL:
            row["fallback"] = "none"
        else:
            row["fallback"] = "digest-mismatch"
        self.lives.append(row)
        return row


# -- append-only store with hash chain + manifest (docs/35 §2.5) -----------------------


def _record_hash(entry: dict[str, Any], previous_hash: str) -> str:
    return sha256_text(canonical_json({"entry": entry, "previous_hash": previous_hash}))


# The single wall-clock field: two builds of the same life differ only here, so
# the duplicate-id idempotence check must ignore it (every other field — stats,
# tags, digest, narrative, model — is content; a difference there is a conflict).
_VOLATILE_FIELDS = ("created_utc",)


def _content_fingerprint(entry: dict[str, Any]) -> str:
    return canonical_json(
        {key: value for key, value in entry.items() if key not in _VOLATILE_FIELDS}
    )


class SemanticMemoryStore:
    """Append-only JSONL store: one line per entry, entry-level SHA-256 chain.

    Line format (chain style of ``event_log.py``)::

        {"entry": {...}, "previous_hash": <hex>, "record_hash": <hex>}

    ``record_hash`` = SHA-256 over the canonical JSON of ``{"entry",
    "previous_hash"}``; ``previous_hash`` chains to the previous line's
    ``record_hash`` (genesis ``"0"*64``). ``manifest.jsonl`` carries one line
    per append (``memory_id, entry_sha256, generation, family_digest,
    created_utc, pipeline_version``) and is cross-checked line-by-line on
    every load. Entries are append-only: a duplicate id with identical content
    is a no-op (natural idempotence, docs/35 §2.1-5); a duplicate id with
    different content is rejected. Any tampering is fail-closed on load.
    """

    def __init__(self, directory: str | Path, *, verify_on_load: bool = True) -> None:
        self.directory = Path(directory)
        self._entries: list[SemanticMemoryEntry] = []
        self._manifest: list[dict[str, Any]] = []
        self._record_hashes: list[str] = []
        entries, manifest, hashes, problems = self._scan()
        self._entries = entries
        self._manifest = manifest
        self._record_hashes = hashes
        if verify_on_load and problems:
            raise SemanticMemoryIntegrityError(problems)

    # -- paths ------------------------------------------------------------

    @property
    def store_path(self) -> Path:
        return self.directory / STORE_FILENAME

    @property
    def manifest_path(self) -> Path:
        return self.directory / MANIFEST_FILENAME

    # -- reading -----------------------------------------------------------

    def entries(self) -> list[SemanticMemoryEntry]:
        return list(self._entries)

    def entry(self, memory_id: str) -> SemanticMemoryEntry | None:
        for candidate in self._entries:
            if candidate.memory_id == memory_id:
                return candidate
        return None

    def memory_ids(self) -> list[str]:
        return [entry.memory_id for entry in self._entries]

    def manifest_lines(self) -> list[dict[str, Any]]:
        return list(self._manifest)

    def __len__(self) -> int:
        return len(self._entries)

    def inverted_index(self) -> dict[str, list[str]]:
        """``dict[tag, sorted list of memory_ids]``, rebuilt from entries."""
        index: dict[str, list[str]] = {}
        for entry in self._entries:
            for tag in entry.tags:
                index.setdefault(tag, []).append(entry.memory_id)
        return {tag: sorted(ids) for tag, ids in sorted(index.items())}

    # -- verification --------------------------------------------------------

    def _scan(
        self,
    ) -> tuple[
        list[SemanticMemoryEntry], list[dict[str, Any]], list[str], list[str]
    ]:
        """Read both files from disk and verify everything. Fail-closed."""
        problems: list[str] = []
        entries: list[SemanticMemoryEntry] = []
        manifest: list[dict[str, Any]] = []
        hashes: list[str] = []

        store_exists = self.store_path.exists()
        manifest_exists = self.manifest_path.exists()
        if manifest_exists and not store_exists:
            problems.append("manifest exists without a store file")
            return entries, manifest, hashes, problems

        if store_exists:
            previous_hash = GENESIS_PREVIOUS_HASH
            seen_ids: set[str] = set()
            text = self.store_path.read_text(encoding="utf-8")
            lines = text.splitlines()
            for lineno, line in enumerate(lines, start=1):
                if not line.strip():
                    problems.append(f"store line {lineno}: blank line (append-only writer never emits one)")
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    problems.append(f"store line {lineno}: invalid JSON ({error})")
                    continue
                if not isinstance(record, dict) or set(record) != {
                    "entry",
                    "previous_hash",
                    "record_hash",
                }:
                    problems.append(f"store line {lineno}: unexpected record shape")
                    continue
                if record["previous_hash"] != previous_hash:
                    problems.append(f"store line {lineno}: previous_hash chain broken")
                expected_hash = _record_hash(record["entry"], record["previous_hash"])
                if record["record_hash"] != expected_hash:
                    problems.append(f"store line {lineno}: record_hash mismatch")
                try:
                    entry = SemanticMemoryEntry.from_dict(record["entry"])
                except SemanticMemoryValidationError as error:
                    problems.append(f"store line {lineno}: entry invalid ({error})")
                    previous_hash = record["record_hash"]
                    continue
                if entry.memory_id in seen_ids:
                    problems.append(f"store line {lineno}: duplicate memory_id {entry.memory_id}")
                seen_ids.add(entry.memory_id)
                entries.append(entry)
                hashes.append(record["record_hash"])
                previous_hash = record["record_hash"]

            if manifest_exists:
                try:
                    manifest = read_jsonl(self.manifest_path)
                except json.JSONDecodeError as error:
                    problems.append(f"manifest: invalid JSON ({error})")
                    manifest = []
                if len(manifest) != len(entries):
                    problems.append(
                        f"manifest has {len(manifest)} lines but the store has {len(entries)} entries"
                    )
                for index, line_data in enumerate(manifest):
                    if index >= len(entries):
                        break
                    entry = entries[index]
                    expected = {
                        "memory_id": entry.memory_id,
                        "entry_sha256": entry_sha256(entry.to_dict()),
                        "generation": entry.generation,
                        "family_digest": entry.family_digest,
                        "created_utc": entry.created_utc,
                        "pipeline_version": entry.pipeline_version,
                    }
                    for key, value in expected.items():
                        if line_data.get(key) != value:
                            problems.append(
                                f"manifest line {index + 1}: {key} mismatch "
                                f"(manifest {line_data.get(key)!r} vs entry {value!r})"
                            )
        return entries, manifest, hashes, problems

    def verify(self) -> list[str]:
        """Re-scan the store from disk; return the list of problems (empty = ok)."""
        _entries, _manifest, _hashes, problems = self._scan()
        return problems

    # -- appending -------------------------------------------------------------

    def append(
        self,
        entry: SemanticMemoryEntry | dict[str, Any],
        *,
        verify_source_log: bool = False,
    ) -> str:
        """Append one validated entry; returns "appended" or "skipped".

        ``verify_source_log=True`` enforces the second ingestion gate of
        docs/35 §2.5: the recorded ``source_log`` must exist and hash to the
        recorded ``source_log_sha256``. A crash between the two file appends
        leaves a manifest/store mismatch that the next load detects
        (fail-closed), never a silently accepted half-entry.
        """
        data = entry.to_dict() if isinstance(entry, SemanticMemoryEntry) else dict(entry)
        validate_entry(data)
        memory_id = data["memory_id"]

        existing = self.entry(memory_id)
        if existing is not None:
            if _content_fingerprint(existing.to_dict()) == _content_fingerprint(data):
                return "skipped"
            raise SemanticMemoryIntegrityError(
                [f"memory_id {memory_id} already exists with different content"]
            )

        if verify_source_log:
            source = Path(data["source_log"])
            if not source.is_absolute():
                source = Path.cwd() / source
            if not source.exists():
                raise SemanticMemoryIntegrityError(
                    [f"source log not found: {data['source_log']}"]
                )
            actual = sha256_bytes(source.read_bytes())
            if actual != data["source_log_sha256"]:
                raise SemanticMemoryIntegrityError(
                    [
                        f"source log hash mismatch for {data['source_log']}: "
                        f"recorded {data['source_log_sha256']} vs actual {actual}"
                    ]
                )

        previous_hash = self._record_hashes[-1] if self._record_hashes else GENESIS_PREVIOUS_HASH
        record_hash = _record_hash(data, previous_hash)
        store_line = json.dumps(
            {"entry": data, "previous_hash": previous_hash, "record_hash": record_hash},
            ensure_ascii=False,
            sort_keys=True,
        )
        manifest_line_data = {
            "memory_id": data["memory_id"],
            "entry_sha256": entry_sha256(data),
            "generation": data["generation"],
            "family_digest": data["family_digest"],
            "created_utc": data["created_utc"],
            "pipeline_version": data["pipeline_version"],
        }
        manifest_line = json.dumps(manifest_line_data, ensure_ascii=False, sort_keys=True)

        self.directory.mkdir(parents=True, exist_ok=True)
        with self.store_path.open("a", encoding="utf-8") as handle:
            handle.write(store_line + "\n")
        with self.manifest_path.open("a", encoding="utf-8") as handle:
            handle.write(manifest_line + "\n")

        self._entries.append(SemanticMemoryEntry.from_dict(data))
        self._manifest.append(manifest_line_data)
        self._record_hashes.append(record_hash)
        return "appended"
