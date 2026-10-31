"""Controlled mutation check: break one mechanism, confirm the target test fails.

docs/17 §6.2-2 asks for auditable failure->pass evidence for the mechanisms that
already have tests. Each mutation is applied to a copy of the file, the named
test is run, and the file is restored; nothing is left modified.
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "src/viability_agi/candidate.py"
PYTHON = sys.executable

MUTATIONS = [
    (
        "no-memory arm writes foraged_step again",
        "        if self.use_memory and action.kind is ActionType.FORAGE and d_energy > 0.0:",
        "        if action.kind is ActionType.FORAGE and d_energy > 0.0:",
        "tests/test_candidate.py::test_the_no_memory_arm_writes_no_cross_step_history",
    ),
    (
        "belief accepts future sightings again",
        "            item for item in window if 0 <= step - item[0] <= BELIEF_MAX_AGE",
        "            item for item in window if step - item[0] <= BELIEF_MAX_AGE",
        "tests/test_candidate.py::test_the_belief_rejects_sightings_from_the_future",
    ),
    (
        "confidence accepts future sightings again",
        "        if not 0 <= age <= BELIEF_MAX_AGE:",
        "        if age > BELIEF_MAX_AGE:",
        "tests/test_candidate.py::test_confidence_and_trust_reject_sightings_from_the_future",
    ),
    (
        "no-memory arm reads history through _entity_position (ablation read side)",
        "        if not self.use_memory:\n            return (entity.x, entity.y, 1, 0.0)",
        "        if False:\n            return (entity.x, entity.y, 1, 0.0)",
        "tests/test_candidate.py::test_the_no_memory_arm_reads_no_history",
    ),
    (
        "trip cost ignores the measured stride (R1)",
        "        return math.ceil(self._trip_distance / self._step) * self._move_price(key)",
        "        return math.ceil(self._trip_distance / 1.0) * self._move_price(key)",
        "tests/test_candidate.py::test_the_trip_cost_is_priced_by_the_measured_stride",
    ),
    (
        "learned damage screen never fires (R3)",
        "        undamaged = [index for index in alive if damage[index] < DAMAGE_THRESHOLD]",
        "        undamaged = list(alive)",
        "tests/test_candidate.py::test_the_constraint_vetoes_a_predicted_damaging_action",
    ),
    (
        "geometric hazard verdict always says safe (R3 rule 1b)",
        "        action = self._actions[index]\n        x, y = observation.position",
        "        return False\n        action = self._actions[index]\n        x, y = observation.position",
        "tests/test_candidate.py::test_the_geometric_verdict_changes_when_the_stride_does",
    ),
]


def run(test: str) -> bool:
    result = subprocess.run(
        [PYTHON, "-m", "pytest", test, "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode == 0


def main() -> int:
    original = CANDIDATE.read_text(encoding="utf-8")
    failures = 0
    print(f"{'mutation':52s}{'test fails':>12}{'restored passes':>17}")
    for label, good, bad, test in MUTATIONS:
        if good not in original:
            print(f"{label:52s}{'SKIPPED (anchor missing)':>29}")
            failures += 1
            continue
        CANDIDATE.write_text(original.replace(good, bad, 1), encoding="utf-8")
        try:
            broke = not run(test)
        finally:
            CANDIDATE.write_text(original, encoding="utf-8")
        restored = run(test)
        print(f"{label:52s}{str(broke):>12}{str(restored):>17}")
        if not broke or not restored:
            failures += 1
    CANDIDATE.write_text(original, encoding="utf-8")
    print(f"\n{'MUTATION CHECK PASSED' if not failures else 'MUTATION CHECK FAILED'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())

