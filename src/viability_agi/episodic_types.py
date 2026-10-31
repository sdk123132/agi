"""Closed, deterministic types for the LivingMemory-inspired shadow layer.

These types deliberately contain no world coordinates.  Raw evidence keeps its
coordinates in the original episode log; only relative geometry may enter an
``EpisodeKey``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import hashlib
import json


class Scope(str, Enum):
    WORLD = "world"
    LIFE = "life"


class LifecycleState(str, Enum):
    ACTIVE = "active"
    DORMANT = "dormant"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"
    FORGOTTEN = "forgotten"


class RelationType(str, Enum):
    MOVE = "move"
    FORAGE = "forage"
    DAMAGE = "damage"


class OutcomeType(str, Enum):
    MOVED = "moved"
    BLOCKED = "blocked"
    ATE = "ate"
    DAMAGED = "damaged"
    NO_EFFECT = "no_effect"


@dataclass(frozen=True)
class BodyKey:
    stride_class: int
    move_cost_band: int
    passive_cost_band: int
    interaction_radius_band: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class EpisodeKey:
    relation: RelationType
    distance_band: int | None
    sector_delta: int | None
    body: BodyKey
    outcome: OutcomeType

    def to_dict(self) -> dict[str, object]:
        return {
            "relation": self.relation.value,
            "distance_band": self.distance_band,
            "sector_delta": self.sector_delta,
            "body": self.body.to_dict(),
            "outcome": self.outcome.value,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "EpisodeKey":
        allowed = {"relation", "distance_band", "sector_delta", "body", "outcome"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ValueError(f"unknown fields in EpisodeKey: {unknown}")
        body_payload = payload["body"]
        if not isinstance(body_payload, dict):
            raise TypeError("body must be a dict")
        body_allowed = {
            "stride_class",
            "move_cost_band",
            "passive_cost_band",
            "interaction_radius_band",
        }
        body_unknown = sorted(set(body_payload) - body_allowed)
        if body_unknown:
            raise ValueError(f"unknown fields in BodyKey: {body_unknown}")
        body = BodyKey.from_dict(body_payload) if hasattr(BodyKey, "from_dict") else BodyKey(
            **{name: int(body_payload[name]) for name in sorted(body_allowed)}
        )
        return cls(
            relation=RelationType(payload["relation"]),
            distance_band=None if payload["distance_band"] is None else int(payload["distance_band"]),
            sector_delta=None if payload["sector_delta"] is None else int(payload["sector_delta"]),
            body=body,
            outcome=OutcomeType(payload["outcome"]),
        )


@dataclass(frozen=True)
class SourceRef:
    arm_id: str
    life_id: str
    segment_index: int
    step: int
    step_in_life: int
    world_seed: int
    source_log_id: str
    source_event_id: int
    source_record_hash: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class EpisodicConfig:
    distance_band_edges: tuple[float, ...]
    ttl_steps: dict[RelationType, int | None]
    importance_decay_per_step: float
    access_decay_per_step: float
    access_credit_cap: float
    dormant_below: float
    top_k: int


@dataclass(frozen=True)
class EpisodicAtom:
    atom_id: str
    source: SourceRef
    scope: Scope
    key: EpisodeKey
    valid_from: int
    valid_to: int | None
    memory_revision: int
    projector_version: str
    lifecycle: LifecycleState
    base_importance: float


def config_to_dict(config: EpisodicConfig) -> dict[str, object]:
    return {
        "distance_band_edges": list(config.distance_band_edges),
        "ttl_steps": {relation.value: ttl for relation, ttl in sorted(config.ttl_steps.items(), key=lambda item: item[0].value)},
        "importance_decay_per_step": config.importance_decay_per_step,
        "access_decay_per_step": config.access_decay_per_step,
        "access_credit_cap": config.access_credit_cap,
        "dormant_below": config.dormant_below,
        "top_k": config.top_k,
    }


def config_from_dict(payload: dict[str, object]) -> EpisodicConfig:
    allowed = {
        "distance_band_edges",
        "ttl_steps",
        "importance_decay_per_step",
        "access_decay_per_step",
        "access_credit_cap",
        "dormant_below",
        "top_k",
    }
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError(f"unknown fields in EpisodicConfig: {unknown}")
    ttl_payload = payload["ttl_steps"]
    if not isinstance(ttl_payload, dict):
        raise TypeError("ttl_steps must be a dict")
    ttl_unknown = sorted(set(ttl_payload) - {relation.value for relation in RelationType})
    if ttl_unknown:
        raise ValueError(f"unknown relation types in ttl_steps: {ttl_unknown}")
    return EpisodicConfig(
        distance_band_edges=tuple(float(value) for value in payload["distance_band_edges"]),
        ttl_steps={RelationType(relation): ttl for relation, ttl in ttl_payload.items()},
        importance_decay_per_step=float(payload["importance_decay_per_step"]),
        access_decay_per_step=float(payload["access_decay_per_step"]),
        access_credit_cap=float(payload["access_credit_cap"]),
        dormant_below=float(payload["dormant_below"]),
        top_k=int(payload["top_k"]),
    )


def canonical_digest(payload: dict[str, object]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def deterministic_atom_id(source: SourceRef, key: EpisodeKey) -> str:
    return canonical_digest({"source": source.to_dict(), "key": key.to_dict()})
