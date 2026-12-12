"""Machine-enforced C5b portfolio ledger (docs/0025)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

BRANCH_ORDER: tuple[str, ...] = ("B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8")
BRANCH_STATES: tuple[str, ...] = (
    "preregistered",
    "worlds_frozen",
    "implemented",
    "executed",
    "adjudicated",
)
BRANCH_VERDICTS: frozenset[str] = frozenset({
    "C5B_BRANCH_PASS_SCOPED",
    "C5B_GAIN_PASS_SCOPED",
    "C5B_NO_GAIN",
    "REPRESENTATION_LABEL_ONLY",
    "BUDGET_OR_TARGET_LEAK",
    "C5B_APPARATUS_FAIL",
    "C5B_NONDETERMINISTIC_OR_UNREPLICATED",
})
SUB_REASONS: frozenset[str] = frozenset({
    "AMBIGUOUS_VARIANT_SET",
    "NO_ADMISSIBLE_VARIANT",
    "TIEBREAK_DOMINATED",
    "NEW_ARM_REGRESSES",
    "UNFALSIFIABLE_INTERPOLATOR",
    "BUDGET_CHANGE_REQUESTED",
})
WORLDS_PER_BRANCH = 3
EVIDENCE_ROOTS = ("results/", "docs/")

BRANCH_SPECS: dict[str, dict[str, str]] = {
    "B1": {"name": "分段候选", "impl": "piecewise_switch_v1", "source": "F4"},
    "B2": {"name": "有理函数", "impl": "rational_linear_v1", "source": "F4"},
    "B3": {"name": "三次单位", "impl": "cubic_unit_v1", "source": "F4"},
    "B4": {"name": "复合候选", "impl": "composite_offset_affine_v1", "source": "F1+F3"},
    "B5": {"name": "证据形状排序", "impl": "shape_order_v1", "source": "F3"},
    "B6": {"name": "同预算探针再分配", "impl": "probe_realloc_v1", "source": "F4"},
    "B7": {"name": "选择性弃权/再询问", "impl": "selective_abstain_v1", "source": "F2+F3"},
    "B8": {"name": "源侧规则合成", "impl": "source_rule_v1", "source": "F1-F4"},
}


class LedgerError(ValueError):
    """Raised when a portfolio transition violates docs/0025."""


def branch_index(branch: str) -> int:
    try:
        return BRANCH_ORDER.index(branch)
    except ValueError as exc:
        raise LedgerError(f"unknown branch {branch!r}; only B1-B8 are allowed") from exc


def branch_spec(branch: str) -> dict[str, str]:
    branch_index(branch)
    return {"branch": branch, **BRANCH_SPECS[branch]}


def _copy(value):
    return copy.deepcopy(value)


def _last_state(entries: list[dict], branch: str) -> str | None:
    state = None
    for entry in entries:
        if entry.get("branch") == branch:
            state = entry.get("state")
    return state


def _branch_states(entries: list[dict]) -> dict[str, str]:
    out = {}
    for branch in BRANCH_ORDER:
        state = _last_state(entries, branch)
        if state:
            out[branch] = state
    return out


def _adjudicated(entries: list[dict]) -> list[str]:
    return [b for b in BRANCH_ORDER if _last_state(entries, b) == "adjudicated"]


def portfolio_verdict(ledger: dict) -> str:
    entries = ledger.get("entries", [])
    verdicts = [e.get("verdict") for e in entries if e.get("state") == "adjudicated"]
    if any(v in {"C5B_BRANCH_PASS_SCOPED", "C5B_GAIN_PASS_SCOPED"} for v in verdicts):
        return "PASSED"
    if any(v == "BUDGET_OR_TARGET_LEAK" for v in verdicts):
        return "HALTED"
    if len(_adjudicated(entries)) == len(BRANCH_ORDER):
        return "C5B_PORTFOLIO_EXHAUSTED"
    return "IN_PROGRESS"


def _is_stopped(ledger: dict) -> bool:
    return portfolio_verdict(ledger) != "IN_PROGRESS"


def next_branch(ledger: dict) -> str | None:
    if _is_stopped(ledger):
        return None
    for branch in BRANCH_ORDER:
        if _last_state(ledger.get("entries", []), branch) != "adjudicated":
            return branch
    return None


def _validate_relative(path: str) -> None:
    if not isinstance(path, str) or not path:
        raise LedgerError("evidence path must be a non-empty relative string")
    p = Path(path)
    if p.is_absolute() or ".." in p.parts:
        raise LedgerError(f"evidence path escape: {path!r}")
    if not any(path.startswith(root) for root in EVIDENCE_ROOTS):
        raise LedgerError(f"evidence path must be under results/ or docs/: {path!r}")


def validate_worlds(worlds: dict, entries: list[dict] | None = None) -> None:
    seen: set[str] = set()
    for branch, names in worlds.items():
        branch_index(branch)
        if not isinstance(names, (list, tuple)) or len(names) != WORLDS_PER_BRANCH:
            raise LedgerError(f"{branch}: exactly {WORLDS_PER_BRANCH} world names required")
        if len(set(names)) != len(names):
            raise LedgerError(f"{branch}: duplicate world names")
        for name in names:
            if not isinstance(name, str) or not name:
                raise LedgerError(f"{branch}: invalid world name")
            if name in seen:
                raise LedgerError(f"world reused across branches: {name!r}")
            seen.add(name)


def _check_order(entries: list[dict]) -> None:
    last_index = -1
    seen_adjudicated = set()
    for entry in entries:
        branch = entry.get("branch")
        idx = branch_index(branch)
        if idx < last_index:
            raise LedgerError("branch order must be non-decreasing")
        last_index = max(last_index, idx)
        if idx > 0:
            previous = BRANCH_ORDER[idx - 1]
            # A later branch can only start after the previous branch is adjudicated.
            start_states = {"preregistered"}
            if entry.get("state") in start_states and previous not in seen_adjudicated:
                raise LedgerError(f"{branch} cannot start before {previous} is adjudicated")
        if entry.get("state") == "adjudicated":
            seen_adjudicated.add(branch)


def validate_entries(entries: list[dict], worlds: dict | None = None) -> None:
    if not isinstance(entries, list):
        raise LedgerError("entries must be a list")
    _check_order(entries)
    for entry in entries:
        if not isinstance(entry, dict):
            raise LedgerError("entry must be an object")
        branch = entry.get("branch")
        branch_index(branch)
        state = entry.get("state")
        if state not in BRANCH_STATES:
            raise LedgerError(f"unknown state {state!r}")
        if state == "adjudicated":
            verdict = entry.get("verdict")
            if verdict not in BRANCH_VERDICTS:
                raise LedgerError(f"unknown or disallowed branch verdict {verdict!r}")
            evidence = entry.get("evidence")
            if not isinstance(evidence, list) or not evidence:
                raise LedgerError("adjudicated entry requires evidence")
            for path in evidence:
                _validate_relative(path)
            sub_reason = entry.get("sub_reason")
            if verdict == "C5B_NO_GAIN":
                if sub_reason not in SUB_REASONS:
                    raise LedgerError("C5B_NO_GAIN requires a valid sub_reason")
            elif sub_reason is not None:
                raise LedgerError("sub_reason is only allowed with C5B_NO_GAIN")
        else:
            if entry.get("verdict") is not None or entry.get("sub_reason") is not None:
                raise LedgerError("verdict/sub_reason only allowed in adjudicated state")
        if state == "preregistered":
            prereg = entry.get("prereg")
            if prereg is not None:
                _validate_relative(prereg)
    if worlds is not None:
        validate_worlds(worlds, entries)


def empty_ledger() -> dict:
    return {
        "schema_version": 1,
        "project": "14_条件承接RSI",
        "phase": "C5b",
        "branch_order": list(BRANCH_ORDER),
        "worlds": {},
        "entries": [],
    }


def load_ledger(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise LedgerError("ledger must be an object")
    if tuple(payload.get("branch_order", ())) != BRANCH_ORDER:
        raise LedgerError("branch_order drift")
    ledger = _copy(payload)
    ledger.setdefault("worlds", {})
    ledger.setdefault("entries", [])
    validate_entries(ledger["entries"], ledger["worlds"])
    return ledger


def append(ledger: dict, entry: dict) -> dict:
    current = load_ledger(ledger)
    if _is_stopped(current):
        raise LedgerError("portfolio is stopped; no further writes")
    candidate = _copy(entry)
    branch = candidate.get("branch")
    idx = branch_index(branch)
    state = candidate.get("state")
    if state == "worlds_frozen":
        raise LedgerError("use register_worlds() for worlds_frozen")
    previous_state = _last_state(current["entries"], branch)
    if previous_state is None:
        if state != "preregistered":
            raise LedgerError("first entry for a branch must be preregistered")
        if idx > 0 and BRANCH_ORDER[idx - 1] not in _adjudicated(current["entries"]):
            raise LedgerError(f"cannot start {branch} before {BRANCH_ORDER[idx - 1]} is adjudicated")
    else:
        if previous_state == "adjudicated":
            raise LedgerError(f"{branch}: adjudicated branches are immutable")
        expected = BRANCH_STATES[BRANCH_STATES.index(previous_state) + 1]
        if state != expected:
            raise LedgerError(f"{branch}: expected next state {expected!r}, got {state!r}")
    if state == "preregistered":
        candidate.setdefault("prereg", None)
        candidate.setdefault("evidence", [])
    if state == "adjudicated":
        candidate.setdefault("sub_reason", None)
    current["entries"].append(candidate)
    validate_entries(current["entries"], current["worlds"])
    return current


def register_worlds(ledger: dict, branch: str, names: list[str] | tuple[str, ...]) -> dict:
    current = load_ledger(ledger)
    branch_index(branch)
    if _is_stopped(current):
        raise LedgerError("portfolio is stopped; no further writes")
    if _last_state(current["entries"], branch) != "preregistered":
        raise LedgerError(f"{branch}: worlds_frozen requires prior preregistered state")
    idx = branch_index(branch)
    if idx > 0 and BRANCH_ORDER[idx - 1] not in _adjudicated(current["entries"]):
        raise LedgerError(f"{branch} cannot freeze worlds before {BRANCH_ORDER[idx - 1]} is adjudicated")
    if branch in current["worlds"]:
        raise LedgerError(f"{branch}: worlds already frozen")
    frozen = tuple(names)
    if len(frozen) != WORLDS_PER_BRANCH or len(set(frozen)) != WORLDS_PER_BRANCH:
        raise LedgerError(f"{branch}: exactly {WORLDS_PER_BRANCH} unique world names required")
    current["worlds"][branch] = list(frozen)
    validate_worlds(current["worlds"])
    current["entries"].append({"branch": branch, "state": "worlds_frozen", "evidence": []})
    validate_entries(current["entries"], current["worlds"])
    return current


def branch_states(ledger: dict) -> dict[str, str]:
    current = load_ledger(ledger)
    return _branch_states(current["entries"])


def adjudicated(ledger: dict) -> list[str]:
    current = load_ledger(ledger)
    return _adjudicated(current["entries"])