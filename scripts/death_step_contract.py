"""docs/850: the death-step contract.

Every per-life record produced from 850 on must carry `steps` (an int) and `death_step`
(an int, or None when the life survived to the horizon).  Records written before the rule
are listed in LEGACY_FIELDS_ABSENT and are not rewritten - the same append-only shape as
docs/820 used for block vectors.
"""
from __future__ import annotations

from typing import Any

HORIZON_DEFAULT = 20


def validate(life: dict, horizon: int = HORIZON_DEFAULT) -> list[str]:
    """Return a list of problems; empty means the record satisfies docs/850."""
    problems = []
    if "steps" not in life:
        problems.append("missing steps")
    if "death_step" not in life:
        problems.append("missing death_step")
    if problems:
        return problems
    steps, death = life["steps"], life["death_step"]
    alive = life.get("alive")
    if not isinstance(steps, int):
        problems.append("steps is not an int")
    if death is not None and not isinstance(death, int):
        problems.append("death_step is neither int nor null")
    if isinstance(steps, int) and steps < 0:
        problems.append("steps is negative")
    if death is not None and isinstance(death, int):
        if death < 0 or (isinstance(steps, int) and death > steps):
            problems.append("death_step out of range")
    if alive is not None:
        if bool(alive) and death is not None:
            problems.append("alive with a death_step")
        if not bool(alive) and death is None:
            problems.append("dead without a death_step")
    return problems


def died_before(life: dict, cutoff: int) -> bool:
    """True when this life died strictly before `cutoff` steps."""
    death = life.get("death_step")
    return death is not None and death < cutoff
