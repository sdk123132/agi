"""docs/62 §6 rework item ③ -- pure triple-hard-assertion helpers for the A' arm.

Deliberately dependency-free (no numpy, no ``viability_agi`` imports) so the
assertions can be unit-tested on any machine and imported cheaply by a runner.
Each helper raises ``SystemExit`` with an auditable message; callers pass plain
data (seed, payload, sha strings, directory path).

Design (reconstructed from the 2026-11-01 smoke spec ``smoke_evidence.json``,
whose implementation was lost to the CRLF revert described in §6):

* ``reset_assertion`` -- the reset event's ``perturbation`` must equal the
  condition's expected perturbation (``None`` for clean, which records the key
  as absent). This is the exact field that was wrong in §6: every condition's
  reset record showed ``"p_hazard"``.
* ``world_assertion`` -- the world actually used must be byte-identical to an
  independently declared construction (``make_world`` / ``perturbed_world``
  called directly, NOT through ``eval_world``). A hard-coded construction
  therefore produces a sha mismatch instead of silently passing.
* ``seed_assertion`` -- the output directory's condition must be a registered
  docs/62 condition, must agree with the run's declared condition, and the seed
  must fall inside that condition's registered segment. A directory that does
  not parse to a registered condition is a no-op (it may be a scratch path).
"""

from __future__ import annotations

from pathlib import Path

# Registered segment per condition, exactly as consumed on disk (docs/62 §2 plus
# the §6 p_scarcity correction: the offset column slipped, so the segment truly
# consumed was 420000-421099, not the table's 370500-371599).
CONDITION_SEGMENTS: dict[str, tuple[int, int]] = {
    "clean": (300000, 301099),
    "p_resource_layout": (310500, 311599),
    "p_dynamics": (320600, 321699),
    "p_vision": (330700, 331799),
    "p_hazard": (340800, 341899),
    "p_body": (350900, 351999),
    "p_scarcity": (420000, 421099),
}

# Directory-name prefixes the runners use for a condition's episode directory.
_DIR_PREFIXES = ("h1v2gen_aprime_", "aprime_")


def parse_dir_condition(out_dir) -> str | None:
    """Extract the condition from an episode directory name, or ``None``.

    ``results/h1v2gen_aprime_p_dynamics`` -> ``"p_dynamics"``; a path that does
    not carry a known prefix returns ``None`` (assertions treat it as a no-op).
    """
    name = Path(str(out_dir)).name
    for prefix in _DIR_PREFIXES:
        if name.startswith(prefix):
            remainder = name[len(prefix):]
            return remainder or None
    return None


def reset_assertion(seed: int, reset_payload: dict | None, expected_perturbation) -> None:
    """Assertion 1: reset-event perturbation equals the condition's expectation."""
    actual = (reset_payload or {}).get("perturbation")
    if actual != expected_perturbation:
        raise SystemExit(
            f"reset assertion: seed {seed} reset payload perturbation {actual!r} "
            f"!= expected {expected_perturbation!r} (clean = field absent)"
        )


def world_assertion(seed: int, condition: str, built_sha: str, declared_sha: str) -> None:
    """Assertion 2: the live world's sha equals the independently built one."""
    if built_sha != declared_sha:
        raise SystemExit(
            f"world assertion: seed {seed} condition {condition!r} built sha "
            f"{built_sha} != declared construction sha {declared_sha}"
        )


def seed_assertion(seed: int, out_dir, declared_perturbation) -> None:
    """Assertion 3: directory condition / declared condition / seed agree."""
    dir_condition = parse_dir_condition(out_dir)
    if dir_condition is None:
        return  # non-registered scratch directory -> no-op
    if dir_condition not in CONDITION_SEGMENTS:
        raise SystemExit(
            f"seed assertion: directory condition {dir_condition!r} (from {out_dir}) "
            f"is not a registered docs/62 condition"
        )
    declared_label = declared_perturbation if declared_perturbation is not None else "clean"
    if dir_condition != declared_label:
        raise SystemExit(
            f"seed assertion: directory {out_dir} declares condition {dir_condition!r} "
            f"but the run declares perturbation {declared_perturbation!r} -- refusing"
        )
    low, high = CONDITION_SEGMENTS[dir_condition]
    if not (low <= int(seed) <= high):
        raise SystemExit(
            f"seed assertion: seed {seed} outside the segment registered for directory "
            f"condition {dir_condition!r} ({low}-{high})"
        )
