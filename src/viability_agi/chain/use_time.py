"""Use-time admissibility of a claim, as a machine-checkable src object (docs/1365).

Until now this semantics lived only in a scripts/inbox micro-mirror, so the
no-false-block result (V16) was a theorem ABOUT A MIRROR, not about this repo's
own code (docs/1323 limit). This module ports two clauses into src so they can be
contract-tested here:

  A6  fact-first ordering. Recompute the dependency facts at the point of use;
      TTL/epoch is a fallback that governs ONLY the undecidable case (bottom).
      A TTL pre-filter in front of decidable-and-true facts wrongly blocks them.
  A2  single-source derivation. The check's inputs are derived from ONE journal
      prefix snapshot, not read piecemeal from live parallel state, so a cleared
      or stale account cannot flip a verdict mid-check.

DEFAULT OFF: `fact_first=False` reproduces the historical epoch branch order
verbatim, and nothing in the existing call graph imports this module yet.

Branch order is ported line-for-line from the verified mirror; the eight reasons
are part of the contract, not cosmetic labels.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Sequence

SP = 40  # phase_seal scheduling stride, same constant as the H2 device

REASONS = (
    "no_evidence_window",
    "same_epoch",
    "stale_epoch",
    "eid_refuted_since_evidence",
    "never_seen",
    "latest_sighting_is_contra",
    "not_reobserved_current_epoch",
    "facts_unrefuted_fresh",
)

FACT_REASONS = ("undecidable_ttl_domain", "facts_valid", "fact_refuted")


def fact_layer(facts_true: bool | None) -> tuple[bool, str]:
    """H4 layer-1 semantics: recompute dependency facts at the point of use.

    ``None`` means undecidable (bottom) -> hand over to the TTL fallback. This is
    the ONLY domain TTL governs under A6.
    """
    if facts_true is None:
        return False, "undecidable_ttl_domain"
    return (True, "facts_valid") if facts_true else (False, "fact_refuted")


def _epoch_ok(
    rule: str,
    ev_steps: Sequence[int],
    contra_steps: Sequence[int],
    contra_by_eid: Sequence[int],
    seen: int | None,
    now: int,
) -> tuple[bool, str]:
    """Historical epoch branch order, ported verbatim (mirror lines 72-94)."""
    if not ev_steps:
        return True, "no_evidence_window"
    oldest = min(ev_steps)
    if rule == "phase_seal":
        same_epoch = (oldest // SP) == (now // SP)
    else:
        same_epoch = not (contra_steps and contra_steps[-1] > oldest)
    if same_epoch:
        return True, "same_epoch"
    if rule in ("epoch_strict", "phase_seal"):
        return False, "stale_epoch"
    if any(s > oldest for s in contra_by_eid):
        return False, "eid_refuted_since_evidence"
    s0 = contra_steps[-1] if contra_steps else -1
    if seen is None:
        return False, "never_seen"
    if any(s == seen for s in contra_by_eid):
        return False, "latest_sighting_is_contra"
    if seen < s0:
        return False, "not_reobserved_current_epoch"
    return True, "facts_unrefuted_fresh"


def use_time_ok(
    rule: str,
    ev_steps: Sequence[int],
    contra_steps: Sequence[int],
    contra_by_eid: Sequence[int],
    seen: int | None,
    now: int,
    *,
    facts_true: bool | None = None,
    fact_first: bool = False,
) -> tuple[bool, str]:
    """May this claim be used at this step?

    ``fact_first=False`` (default) is the historical behaviour, byte for byte.
    ``fact_first=True`` enables A6: decidable facts decide; TTL/epoch only ever
    governs the undecidable case.
    """
    if not fact_first:
        return _epoch_ok(rule, ev_steps, contra_steps, contra_by_eid, seen, now)
    ok, reason = fact_layer(facts_true)
    if reason != "undecidable_ttl_domain":
        return ok, reason
    return _epoch_ok(rule, ev_steps, contra_steps, contra_by_eid, seen, now)


@dataclass(frozen=True)
class CheckInputs:
    """An immutable prefix snapshot: the whole input of one check (A2)."""

    eid: str
    ev_steps: tuple[int, ...]
    contra_steps: tuple[int, ...]
    contra_by_eid: tuple[int, ...]
    seen: int | None
    now: int


def derive_inputs(events: Iterable[dict[str, Any]], eid: str, upto: int) -> CheckInputs:
    """Derive every check input from ONE journal prefix (A2 single source).

    ``events`` are journal records with keys: step, kind ('evidence'|'contra'|
    'sighting'), eid. Only records with step <= upto are visible, so a later
    injection cannot reach into an already-taken snapshot.
    """
    ev: list[int] = []
    contra: list[int] = []
    by_eid: list[int] = []
    seen: int | None = None
    for e in events:
        step = int(e["step"])
        if step > upto:
            continue
        kind = e.get("kind")
        if kind == "contra":
            contra.append(step)
            if e.get("eid") == eid:
                by_eid.append(step)
        elif kind == "evidence" and e.get("eid") == eid:
            ev.append(step)
        elif kind == "sighting" and e.get("eid") == eid:
            seen = step if seen is None else max(seen, step)
    contra.sort()
    return CheckInputs(eid, tuple(sorted(ev)), tuple(contra), tuple(sorted(by_eid)), seen, upto)


def check_from_journal(
    events: Iterable[dict[str, Any]],
    eid: str,
    now: int,
    rule: str = "epoch_or_unrefuted",
    *,
    facts_true: bool | None = None,
    fact_first: bool = False,
) -> tuple[bool, str]:
    """A2 end to end: snapshot once, then judge from that snapshot only."""
    snap = derive_inputs(events, eid, now)
    return use_time_ok(rule, snap.ev_steps, snap.contra_steps, snap.contra_by_eid,
                       snap.seen, snap.now, facts_true=facts_true, fact_first=fact_first)