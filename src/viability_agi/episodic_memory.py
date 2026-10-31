"""Deterministic episodic state, lifecycle, bounded reinforcement and recall."""

from __future__ import annotations

from dataclasses import replace
import json

from .episodic_journal import EpisodicJournal, SourceResolver
from .episodic_types import (
    EpisodicAtom,
    EpisodicConfig,
    EpisodeKey,
    LifecycleState,
    Scope,
    canonical_digest,
)


class _ReplayJournal:
    """Journal facade used by rebuild: state changes, but no new authoritative writes."""

    def __init__(self, journal: EpisodicJournal):
        self._journal = journal

    def __getattr__(self, name):
        return getattr(self._journal, name)

    def append(self, *args, **kwargs):
        return None


class EpisodicMemory:
    def __init__(
        self,
        *,
        arm_id: str,
        life_id: str,
        config: EpisodicConfig,
        resolver: SourceResolver,
        journal: EpisodicJournal,
        record_operations: bool = True,
    ):
        self.arm_id = arm_id
        self.life_id = life_id
        self.config = config
        self.resolver = resolver
        self.journal = journal if record_operations else _ReplayJournal(journal)
        self._atoms: dict[str, EpisodicAtom] = {}
        self._access: dict[str, dict[str, float | int]] = {}
        self._lookup: dict[str, list[str]] = {}
        self._revision = 0

    @staticmethod
    def _identity(key: EpisodeKey, scope: Scope, world_seed: int) -> str:
        return canonical_digest({
            "key": key.to_dict(),
            "scope": scope.value,
            "world_seed": world_seed if scope is Scope.WORLD else None,
        })

    @property
    def episodic_revision(self) -> int:
        return self._revision

    def ingest(self, atom: EpisodicAtom, current_step_in_life: int) -> str:
        self.resolver.resolve(atom.source)
        if atom.source.step_in_life > current_step_in_life:
            raise ValueError("cannot ingest an atom from the future")
        if atom.source.arm_id != self.arm_id or atom.source.life_id != self.life_id:
            raise ValueError("atom identity does not match this memory")
        if atom.atom_id in self._atoms:
            return atom.atom_id
        before = self._revision
        after = before + 1
        stored = replace(atom, memory_revision=after)
        self.journal.append(
            "transition_observed",
            current_step_in_life,
            {
                "atom_id": atom.atom_id,
                "source": atom.source.to_dict(),
                "scope": atom.scope.value,
                "body": atom.key.body.to_dict(),
            },
            before,
            after,
        )
        self._atoms[atom.atom_id] = stored
        identity = self._identity(atom.key, atom.scope, atom.source.world_seed)
        self._lookup.setdefault(identity, []).append(atom.atom_id)
        self._access[atom.atom_id] = {"credit": 0.0, "last_access_step": atom.valid_from}
        self._revision = after
        return atom.atom_id

    def recall(
        self,
        query: EpisodeKey,
        *,
        world_seed: int,
        scope: Scope,
        current_step_in_life: int,
        include_dormant: bool = False,
        used_for_action: bool = False,
    ) -> list[EpisodicAtom]:
        candidates = []
        identity = self._identity(query, scope, world_seed)
        for atom_id in self._lookup.get(identity, ()):
            atom = self._atoms[atom_id]
            if atom.scope is not scope:
                continue
            if scope is Scope.WORLD and atom.source.world_seed != world_seed:
                continue
            if atom.source.step_in_life > current_step_in_life or atom.valid_from > current_step_in_life:
                continue
            if atom.valid_to is not None and current_step_in_life > atom.valid_to:
                continue
            if atom.lifecycle is LifecycleState.ACTIVE:
                pass
            elif include_dormant and atom.lifecycle is LifecycleState.DORMANT:
                pass
            else:
                continue
            if atom.key != query:
                continue
            candidates.append(atom)

        def score(atom: EpisodicAtom) -> float:
            age = current_step_in_life - atom.valid_from
            return atom.base_importance * (self.config.importance_decay_per_step ** age) + self.access_credit(atom.atom_id)

        candidates.sort(
            key=lambda atom: (
                -score(atom),
                json.dumps(atom.key.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                atom.atom_id,
            )
        )
        recalled = candidates[: self.config.top_k]
        before = self._revision
        after = before + (1 if recalled else 0)
        pending_access = dict(self._access)
        for atom in recalled:
            previous = pending_access[atom.atom_id]
            elapsed = current_step_in_life - int(previous["last_access_step"])
            decayed = float(previous["credit"]) * (self.config.access_decay_per_step ** elapsed)
            new_credit = min(self.config.access_credit_cap, decayed + 1.0)
            pending_access[atom.atom_id] = {"credit": new_credit, "last_access_step": current_step_in_life}
        self.journal.append(
            "action_recalled" if used_for_action else "shadow_recalled",
            current_step_in_life,
            {
                "query_key": query.to_dict(),
                "world_seed": world_seed,
                "scope": scope.value,
                "memory_read_references": [atom.atom_id for atom in recalled],
                "used_for_action": used_for_action,
            },
            before,
            after,
        )
        self._access = pending_access
        self._revision = after
        return recalled

    def transition(self, atom_id: str, state: LifecycleState, current_step_in_life: int) -> None:
        atom = self._atoms[atom_id]
        if atom.lifecycle is state:
            return
        before = self._revision
        after = before + 1
        self.journal.append(
            "lifecycle_transition",
            current_step_in_life,
            {"atom_id": atom_id, "state": state.value},
            before,
            after,
        )
        self._atoms[atom_id] = replace(atom, lifecycle=state, memory_revision=after)
        self._revision = after

    def access_credit(self, atom_id: str) -> float:
        return float(self._access.get(atom_id, {}).get("credit", 0.0))

    @staticmethod
    def _atom_to_dict(atom: EpisodicAtom) -> dict[str, object]:
        return {
            "atom_id": atom.atom_id,
            "source": atom.source.to_dict(),
            "scope": atom.scope.value,
            "key": atom.key.to_dict(),
            "valid_from": atom.valid_from,
            "valid_to": atom.valid_to,
            "memory_revision": atom.memory_revision,
            "projector_version": atom.projector_version,
            "lifecycle": atom.lifecycle.value,
            "base_importance": atom.base_importance,
        }

    def canonical_state(self) -> dict[str, object]:
        atoms = []
        for atom_id in sorted(self._atoms):
            atom = self._atoms[atom_id]
            access = self._access[atom_id]
            atoms.append({
                **self._atom_to_dict(atom),
                "access_credit": float(access["credit"]),
                "last_access_step": int(access["last_access_step"]),
            })
        return {
            "arm_id": self.arm_id,
            "life_id": self.life_id,
            "episodic_revision": self._revision,
            "atoms": atoms,
        }

    def canonical_index(self) -> dict[str, object]:
        grouped: dict[str, list[str]] = {}
        for atom in self._atoms.values():
            identity = canonical_digest({
                "key": atom.key.to_dict(),
                "scope": atom.scope.value,
                "world_seed": atom.source.world_seed if atom.scope is Scope.WORLD else None,
            })
            grouped.setdefault(identity, []).append(atom.atom_id)
        return {
            identity: sorted(atom_ids)
            for identity, atom_ids in sorted(grouped.items())
        }

    def save_checkpoint(self, directory, *, parent_checkpoint_sha256: str | None = None):
        import hashlib
        import json
        from pathlib import Path
        from .episodic_types import config_to_dict

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / "episodic_checkpoint.json"
        records = self.journal.read()
        journal_head = records[-1]["record_hash"] if records else "0" * 64
        payload = {
            "checkpoint_version": 1,
            "kind": "episodic-memory",
            "lineage": {
                "arm_id": self.arm_id,
                "life_id": self.life_id,
                "parent_checkpoint_sha256": parent_checkpoint_sha256,
            },
            "projector_version": self.journal.projector_version,
            "journal_head": journal_head,
            "config": config_to_dict(self.config),
            "state": self.canonical_state(),
            "canonical_index": self.canonical_index(),
        }
        digest = canonical_digest(payload)
        payload["integrity"] = {"protected_digest": digest}
        data = (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_bytes(data)
        temporary.replace(target)
        manifest = {
            "checkpoint": target.name,
            "checkpoint_sha256": hashlib.sha256(data).hexdigest(),
            "protected_digest": digest,
        }
        manifest_target = target.with_name(target.name + ".manifest.json")
        manifest_data = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        manifest_temporary = manifest_target.with_name(manifest_target.name + ".tmp")
        manifest_temporary.write_bytes(manifest_data)
        manifest_temporary.replace(manifest_target)
        return target

    @classmethod
    def load_checkpoint(cls, directory, *, resolver: SourceResolver, journal: EpisodicJournal, config: EpisodicConfig):
        import hashlib
        import json
        from pathlib import Path
        from .episodic_types import BodyKey, SourceRef, config_to_dict

        target = Path(directory) / "episodic_checkpoint.json"
        manifest_target = target.with_name(target.name + ".manifest.json")
        if not manifest_target.exists():
            raise ValueError("registered manifest is missing")
        data = target.read_bytes()
        payload = json.loads(data.decode("utf-8"))
        manifest = json.loads(manifest_target.read_text(encoding="utf-8"))
        if manifest.get("checkpoint_sha256") != hashlib.sha256(data).hexdigest():
            raise ValueError("checkpoint does not match its registered manifest")
        protected = {key: value for key, value in payload.items() if key != "integrity"}
        digest = canonical_digest(protected)
        if payload["integrity"]["protected_digest"] != digest:
            raise ValueError("checkpoint embedded digest mismatch")
        if manifest.get("protected_digest") != digest:
            raise ValueError("checkpoint does not match its registered manifest")
        lineage = payload["lineage"]
        if lineage["arm_id"] != journal.arm_id or lineage["life_id"] != journal.life_id:
            raise ValueError("checkpoint identity mismatch")
        if payload["projector_version"] != journal.projector_version:
            raise ValueError("checkpoint projector version mismatch")
        if payload["config"] != config_to_dict(config):
            raise ValueError("checkpoint configuration mismatch")
        records = journal.read()
        journal_head = records[-1]["record_hash"] if records else "0" * 64
        if payload["journal_head"] != journal_head:
            raise ValueError("checkpoint journal head mismatch")

        memory = cls(arm_id=journal.arm_id, life_id=journal.life_id, config=config, resolver=resolver, journal=journal)
        state = payload["state"]
        for item in state["atoms"]:
            source = SourceRef(**item["source"])
            key_payload = item["key"]
            key = EpisodeKey.from_dict(key_payload)
            atom = EpisodicAtom(
                atom_id=item["atom_id"],
                source=source,
                scope=Scope(item["scope"]),
                key=key,
                valid_from=item["valid_from"],
                valid_to=item["valid_to"],
                memory_revision=item["memory_revision"],
                projector_version=item["projector_version"],
                lifecycle=LifecycleState(item["lifecycle"]),
                base_importance=item["base_importance"],
            )
            memory._atoms[atom.atom_id] = atom
            identity = memory._identity(atom.key, atom.scope, atom.source.world_seed)
            memory._lookup.setdefault(identity, []).append(atom.atom_id)
            memory._access[atom.atom_id] = {
                "credit": item["access_credit"],
                "last_access_step": item["last_access_step"],
            }
        memory._revision = state["episodic_revision"]
        if memory.canonical_index() != payload["canonical_index"]:
            raise ValueError("checkpoint canonical index mismatch")
        return memory
