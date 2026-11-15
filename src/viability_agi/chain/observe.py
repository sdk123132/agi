"""The bridge from a hash-chained episode log to the chain learner.

Every transition the learner sees carries the record hash of the step it came from, so
a claim's support and its counterexamples are pointers into a tamper-evident log rather
than entries in a private buffer. ``role`` decides which side of the split a world feeds:
``fit`` worlds drive induction, ``validation`` worlds only judge candidates.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..environment import Action, ActionType, Observation, ObservedEntity
from .learn import ChainLearner
from .types import Anchor, Transition


def transitions_from_log(path: str | Path) -> list[Transition]:
    """Rebuild every transition from a hash-chained log alone, with no world re-run.

    The reset record carries the first pre-state and each step record carries its own
    post-state, so pre = the previous record's observation. This is what lets a third
    party recompute the judgment without trusting the runner (docs/930 D6).
    """
    path = Path(path)
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines() if line
    ]

    def entities(rows: list[dict[str, Any]]) -> tuple[ObservedEntity, ...]:
        return tuple(
            ObservedEntity(r["entity_id"], r["kind"], r["x"], r["y"], r.get("remaining_energy"))
            for r in rows
        )

    def observation(d: dict[str, Any]) -> Observation:
        return Observation(
            position=tuple(d["position"]), energy=d["energy"], integrity=d["integrity"],
            step=d["step"], alive=d["alive"],
            visible_resources=entities(d["visible_resources"]),
            visible_hazards=entities(d["visible_hazards"]),
        )

    out: list[Transition] = []
    previous: Observation | None = None
    for row in rows:
        if row["event_type"] == "reset":
            previous = observation(row["payload"]["observation"])
            continue
        if row["event_type"] != "step":
            continue
        payload = row["payload"]
        current = observation(payload["observation"])
        a = payload["action"]
        out.append(Transition(
            pre=previous, action=Action(ActionType(a["kind"]), a["dx"], a["dy"]),
            post=current, info=dict(payload["info"]),
            anchor=Anchor(str(path), int(row["step"]), str(row["record_hash"])),
        ))
        previous = current
    return out


class ChainObserver:
    def __init__(self, learner: ChainLearner, log_path: str | Path, role: str = "fit") -> None:
        if role not in ("fit", "validation"):
            raise ValueError("role must be fit or validation")
        self.learner = learner
        self.log_path = str(log_path)
        self.role = role

    def on_reset(self, **_: Any) -> None:
        return None

    def on_step(
        self,
        *,
        controller: Any,
        previous: Observation,
        action: Action,
        current: Observation,
        info: dict[str, Any],
        source_record: Any,
        segment_index: int = 0,
        step_in_life: int = 0,
    ) -> None:
        anchor = Anchor(
            log=self.log_path,
            step=int(source_record.step),
            record_hash=str(source_record.record_hash),
        )
        transition = Transition(
            pre=previous, action=action, post=current, info=dict(info), anchor=anchor,
        )
        if self.role == "fit":
            self.learner.observe_fit(transition)
        else:
            self.learner.observe_validation(transition)