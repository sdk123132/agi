"""Controlled mutation checks for the episodic shadow admission suite."""

from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "viability_agi"
PYTHON = sys.executable

MUTATIONS = [
    (
        "EpisodeKey accepts absolute coordinate again",
        "episodic_types.py",
        "unknown = sorted(set(payload) - allowed)",
        "unknown = []",
        "tests/test_episodic_types.py::test_episode_key_rejects_absolute_coordinates_and_extra_fields",
    ),
    (
        "future causal bound removed",
        "episodic_memory.py",
        "if atom.source.step_in_life > current_step_in_life:",
        "if False:",
        "tests/test_episodic_memory.py::test_future_atom_is_rejected",
    ),
    (
        "invisible consumed entity accepted",
        "episodic_projector.py",
        "if entity_id is not None and entity_id not in visible_ids:",
        "if False:",
        "tests/test_episodic_projector.py::test_consumed_entity_must_have_been_visible_before_the_action",
    ),
    (
        "access cap removed",
        "episodic_memory.py",
        "new_credit = min(self.config.access_credit_cap, decayed + 1.0)",
        "new_credit = decayed + 1.0",
        "tests/test_episodic_memory.py::test_access_cannot_extend_ttl_or_revive_forgotten",
    ),
    (
        "source hash mismatch accepted",
        "episodic_journal.py",
        'if record["record_hash"] != source.source_record_hash:',
        "if False:",
        "tests/test_episodic_rebuild.py::test_rebuild_rejects_a_rehashed_but_unmatched_source",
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
    originals = {name: (SOURCE / name).read_text(encoding="utf-8") for name in {item[1] for item in MUTATIONS}}
    failures = 0
    print(f"{'mutation':52s}{'test fails':>12}{'restored passes':>17}")
    for label, filename, good, bad, test in MUTATIONS:
        path = SOURCE / filename
        original = originals[filename]
        if good not in original:
            print(f"{label:52s}{'SKIPPED (anchor missing)':>29}")
            failures += 1
            continue
        path.write_text(original.replace(good, bad, 1), encoding="utf-8")
        try:
            broke = not run(test)
        finally:
            path.write_text(original, encoding="utf-8")
        restored = run(test)
        print(f"{label:52s}{str(broke):>12}{str(restored):>17}")
        if not broke or not restored:
            failures += 1
    for filename, original in originals.items():
        (SOURCE / filename).write_text(original, encoding="utf-8")
    print(f"\n{'EPISODIC MUTATION CHECK PASSED' if not failures else 'EPISODIC MUTATION CHECK FAILED'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
