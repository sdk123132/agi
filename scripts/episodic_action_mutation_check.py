"""Controlled mutations for action-time episodic recall."""

from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "viability_agi"
PYTHON = sys.executable

MUTATIONS = [
    (
        "exact episode-key matching removed",
        "episodic_memory.py",
        "identity = self._identity(query, scope, world_seed)\n        for atom_id in self._lookup.get(identity, ()):\n            atom = self._atoms[atom_id]\n            if atom.scope is not scope:\n                continue\n            if scope is Scope.WORLD and atom.source.world_seed != world_seed:\n                continue\n            if atom.source.step_in_life > current_step_in_life or atom.valid_from > current_step_in_life:\n                continue\n            if atom.valid_to is not None and current_step_in_life > atom.valid_to:\n                continue\n            if atom.lifecycle is LifecycleState.ACTIVE:\n                pass\n            elif include_dormant and atom.lifecycle is LifecycleState.DORMANT:\n                pass\n            else:\n                continue\n            if atom.key != query:\n                continue",
        "identity = next(iter(self._lookup))\n        for atom_id in self._lookup.get(identity, ()):\n            atom = self._atoms[atom_id]\n            if atom.scope is not scope:\n                continue\n            if scope is Scope.WORLD and atom.source.world_seed != world_seed:\n                continue\n            if atom.source.step_in_life > current_step_in_life or atom.valid_from > current_step_in_life:\n                continue\n            if atom.valid_to is not None and current_step_in_life > atom.valid_to:\n                continue\n            if atom.lifecycle is LifecycleState.ACTIVE:\n                pass\n            elif include_dormant and atom.lifecycle is LifecycleState.DORMANT:\n                pass\n            else:\n                continue\n            if False:\n                continue",
        "tests/test_episodic_memory.py::test_non_matching_episode_key_is_not_recalled",
    ),
    (
        "safe-alternative fallback removed",
        "episodic_action.py",
        "return filtered or list(allowed)",
        "return filtered",
        "tests/test_episodic_action.py::test_all_repeatedly_dangerous_actions_fall_back_to_the_original_set",
    ),
    (
        "action input marked as shadow only",
        "episodic_memory.py",
        '"used_for_action": used_for_action,',
        '"used_for_action": False,',
        "tests/test_episodic_memory.py::test_action_recall_is_audited_as_an_action_input",
    ),
    (
        "counterevidence ignored in veto decision",
        "episodic_action.py",
        "vetoed = damage_support >= self.min_damage_support and damage_support > safe_support",
        "vetoed = damage_support >= self.min_damage_support",
        "tests/test_episodic_action.py::test_counterevidence_requires_confident_net_damage_support",
    ),
    (
        "minimum damage confidence removed",
        "episodic_action.py",
        "vetoed = damage_support >= self.min_damage_support and damage_support > safe_support",
        "vetoed = damage_support > safe_support",
        "tests/test_episodic_action.py::test_counterevidence_requires_confident_net_damage_support",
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
    print(f"\n{'EPISODIC ACTION MUTATION CHECK PASSED' if not failures else 'EPISODIC ACTION MUTATION CHECK FAILED'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
