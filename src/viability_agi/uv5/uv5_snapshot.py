# -*- coding: utf-8 -*-
"""AL26 uv5_snapshot.py: full versionable learning state of the uv4v2 agent.

[ALGO-LAB 探索] Extends the AL8 memory snapshot (algorithms/l1_loop/
snapshot.py, 40 CuriosityAgent fields, reused verbatim) with the uv4
LEARNING state, because in uv5 the closed loop gates *learning updates*,
and in uv4v2 learning = memory updates AND the RLS theta stream:

  c1  _rls (ReachRLS): r_hat / P / n_updates are behavioral; the skip/clamp
      counters are provenance.  delta_sq_late is an unbounded diagnostic
      list -- excluded (documented in the prereg).
  c1  _stride_rls (ExactRLS): s_hat / P / n_updates (self.stride itself is
      already versioned in the AL8 field list).
  c3  kappa_violations / _clean_since: the application-freeze state.
  --  attempt_log / _n_log_seen: the attempt stream and its feed pointer.
      Rolling them back together with the RLS keeps the feed consistent
      after a rollback (no re-feed, no skip).
  --  UV1Agent ledger state (tab/w/_td_prev/...): inert under the uv3
      frozen config (use_residual=False, ov_enabled=False -> _residual and
      _td_update never run), but versioned anyway so the snapshot is the
      complete "history recoverable" state regardless of config.

Same machinery as AL8: canonical JSON + SHA-256 digest, capture/restore
with double-sided deepcopy isolation.  S2 restore-equivalence for the
UV4Agent class (including the RLS fields) is the gate for everything else.
"""
from __future__ import annotations

import copy
import json
import math
from typing import Any

from viability_agi.l1.snapshot import (  # noqa: F401  (re-exported)
    MemorySnapshot, _decode_specials, _meta_of, _normalize, recompute_digest)

SCHEMA = "uv4v2_state_v1"

# AL8's 40 memory fields, verbatim (single source: the AL8 module).
from viability_agi.l1.snapshot import STATE_FIELDS as AL8_STATE_FIELDS

UV5_EXTRA_FIELDS: tuple[str, ...] = (
    # c1: RLS filters (behavioral core + provenance counters)
    "_rls_state", "_stride_rls_state",
    # c3: kappa application-freeze state
    "kappa_violations", "_clean_since",
    # attempt stream + feed pointer (kept consistent with the RLS)
    "attempt_log", "_n_log_seen",
    # UV1Agent ledger (inert under uv3 config, versioned for completeness)
    "tab", "w", "_td_prev", "_td_prev_t", "_disc_mark",
    "intake_total", "disc_events", "c_disc_sum", "c_disc_n", "uv_census",
)

UV5_STATE_FIELDS = AL8_STATE_FIELDS + UV5_EXTRA_FIELDS

# diagnostic-only attributes, deliberately NOT versioned (preregistered):
#   traj_rhat, traj_stride, traj_applied, uv4 (census dict), _rls.delta_sq_late
DIAG_ONLY = ("traj_rhat", "traj_stride", "traj_applied", "uv4")


def _rls_state_of(agent) -> dict[str, Any]:
    r = agent._rls
    return {
        "r_hat": float(r.r_hat), "P": float(r.P),
        "n_updates": int(r.n_updates),
        "n_skipped_band": int(r.n_skipped_band),
        "n_skipped_innov": int(r.n_skipped_innov),
        "n_clamped": int(r.n_clamped),
        "n_stepcapped": int(r.n_stepcapped),
        "last_innov": float(r.last_innov),
    }


def _stride_rls_state_of(agent) -> dict[str, Any]:
    r = agent._stride_rls
    return {
        "s_hat": float(r.s_hat), "P": float(r.P),
        "n_updates": int(r.n_updates), "n_clamped": int(r.n_clamped),
    }


def _dec_float_dict(v):
    # type-preserving decode (ints stay ints, floats stay floats -- the
    # canonical digest sees int 0 and float 0.0 as different tokens)
    return {str(k): _decode_specials(x) for k, x in v.items()}


def _dec_int_float_dict(v):
    return {str(k): _decode_specials(x) for k, x in v.items()}


def _dec_td_prev(v):
    if v is None:
        return None
    return ([float(x) for x in v[0]], float(v[1]), float(v[2]), float(v[3]))


_DECODERS_UV5: dict[str, Any] = {
    "_rls_state": _dec_float_dict,
    "_stride_rls_state": _dec_float_dict,
    "attempt_log": lambda v: [
        {k: _decode_specials(x) for k, x in sorted(a.items())} for a in v],
    "_td_prev": _dec_td_prev,
    "uv_census": _dec_int_float_dict,
    "tab": lambda v: [[float(x) for x in row] for row in v],
    "w": lambda v: [float(x) for x in v],
}


class UV5Snapshot:
    """A complete rollback-able learning state of a uv4v2 agent."""

    __slots__ = ("fields", "digest", "meta")

    def __init__(self, fields: dict[str, Any], digest: str, meta: dict):
        self.fields = fields
        self.digest = digest
        self.meta = meta

    def to_jsonable(self) -> dict:
        return {
            "schema": SCHEMA,
            "digest": self.digest,
            "meta": self.meta,
            "fields": _normalize(self.fields),
        }

    @classmethod
    def from_jsonable(cls, obj: dict) -> "UV5Snapshot":
        if obj.get("schema") != SCHEMA:
            raise ValueError(f"snapshot schema mismatch: {obj.get('schema')!r}")
        fields = {}
        for name, value in obj["fields"].items():
            dec = _DECODERS_UV5.get(name)
            fields[name] = dec(value) if dec else _decode_specials(value)
        snap = cls(fields=fields, digest=obj["digest"], meta=obj.get("meta", {}))
        if recompute_uv5_digest(fields) != snap.digest:
            raise ValueError("snapshot digest mismatch after decode")
        return snap


def recompute_uv5_digest(fields: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"schema": SCHEMA, "fields": _normalize(fields)},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    import hashlib
    return hashlib.sha256(canonical).hexdigest()


def capture_uv5(agent) -> UV5Snapshot:
    """Capture the full learning state (memory + theta + kappa + stream)."""
    fields = {}
    for name in UV5_STATE_FIELDS:
        if name in ("_rls_state", "_stride_rls_state"):
            continue          # read off the live filter objects below
        fields[name] = copy.deepcopy(getattr(agent, name))
    fields["_rls_state"] = _rls_state_of(agent)
    fields["_stride_rls_state"] = _stride_rls_state_of(agent)
    return UV5Snapshot(fields=fields,
                       digest=recompute_uv5_digest(fields),
                       meta=_meta_of(agent))


def restore_uv5(agent, snap: UV5Snapshot) -> None:
    """Write a snapshot back into the agent (rollback / verification lives).

    The RLS filter objects are mutated in place (their frozen config -- lam,
    s_n, bounds -- is constructor state and never changes); every other
    field is deep-copied off the snapshot so multiple consumers never alias.
    """
    missing = [n for n in UV5_STATE_FIELDS if n not in snap.fields]
    if missing:
        raise ValueError(f"snapshot missing fields: {missing}")
    for name in UV5_STATE_FIELDS:
        if name in ("_rls_state", "_stride_rls_state"):
            continue          # the live filter objects are mutated below
        setattr(agent, name, copy.deepcopy(snap.fields[name]))
    rs = snap.fields["_rls_state"]
    r = agent._rls
    r.r_hat = float(rs["r_hat"])
    r.P = float(rs["P"])
    r.n_updates = int(rs["n_updates"])
    r.n_skipped_band = int(rs["n_skipped_band"])
    r.n_skipped_innov = int(rs["n_skipped_innov"])
    r.n_clamped = int(rs["n_clamped"])
    r.n_stepcapped = int(rs["n_stepcapped"])
    r.last_innov = float(rs["last_innov"])
    ss = snap.fields["_stride_rls_state"]
    sr = agent._stride_rls
    sr.s_hat = float(ss["s_hat"])
    sr.P = float(ss["P"])
    sr.n_updates = int(ss["n_updates"])
    sr.n_clamped = int(ss["n_clamped"])
    # self.stride is versioned via the AL8 field list; keep the ExactRLS and
    # the applied stride consistent (they are written together by uv4v2).
    agent.stride = float(sr.s_hat)


def uv5_snapshot_diff(a: UV5Snapshot, b: UV5Snapshot) -> dict[str, Any]:
    changed = []
    for name in UV5_STATE_FIELDS:
        if _normalize(a.fields[name]) != _normalize(b.fields[name]):
            changed.append(name)
    for name in ("_rls_state", "_stride_rls_state"):
        if _normalize(a.fields[name]) != _normalize(b.fields[name]):
            if name not in changed:
                changed.append(name)
    return {"changed_fields": changed, "n_changed": len(changed)}
