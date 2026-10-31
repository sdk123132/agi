"""Byte-identity proof for the H2 family-field contract change (docs/34 §2.2-6/7).

Compares the pre-change and post-change ``run_episode``/``replay`` on the
default (no family arguments) path. The pre-change code is the frozen backup
of ``src/viability_agi/episode.py`` and ``src/viability_agi/replay.py`` taken
before the edit; it is re-imported as a separate package
(``viability_agi_before``) built from a copy of the current package with those
two files swapped back to the originals. Everything else (agents, environment,
event_log, perturbations, ...) is unchanged, so the copy isolates exactly the
two edited modules.

Checks, per seed/controller/perturbation case:
  1. the event-log file written by the post-change ``run_episode`` on the
     default path is byte-identical to the one written by the pre-change code.
     ``JsonlEventLog`` stamps every record with a wall-clock ``created_utc``
     and folds it into the record hash, so the harness pins both copies' clock
     to one fixed instant: the only field that could never repeat across two
     runs is held constant, and every other byte — payloads, hashes, ids —
     must and does match;
  2. the post-change ``replay`` report equals the pre-change report on the
     same log;
  3. (frozen evidence) replaying a registered frozen log through both versions
     yields identical reports.

Exit code 0 iff every case is byte-identical. Dev tool: not part of the gates,
kept under scripts/ as the evidence artifact for the contract change report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

DEFAULT_BACKUP_DIR = Path(r"C:\Users\MR\AppData\Local\Temp\h2_contract_backup")

SEEDS = [0, 1, 7, 999, 455_079]
CONTROLLERS = ("reflex", "random")
PERTURBATIONS = ("p_hazard", "p_vision")
HORIZON = 120


def build_before_package(backup_dir: Path, workspace: Path) -> Path:
    """Copy the current package aside and swap the two edited files back."""
    src = PROJECT_ROOT / "src"
    before_src = workspace / "src_before"
    before_src.mkdir(parents=True)
    shutil.copytree(
        src / "viability_agi",
        before_src / "viability_agi_before",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    for name in ("episode.py", "replay.py"):
        backup = backup_dir / f"{name}.orig"
        if not backup.exists():
            raise SystemExit(f"missing pre-change backup: {backup}")
        target = before_src / "viability_agi_before" / name
        target.write_bytes(backup.read_bytes())
    return before_src


def load_packages(before_src: Path):
    import importlib

    before_root = str(before_src)
    if before_root not in sys.path:
        sys.path.insert(0, before_root)
    before_episode = importlib.import_module("viability_agi_before.episode")
    before_replay = importlib.import_module("viability_agi_before.replay")
    after_episode = importlib.import_module("viability_agi.episode")
    after_replay = importlib.import_module("viability_agi.replay")
    before_env = importlib.import_module("viability_agi_before.environment")
    after_env = importlib.import_module("viability_agi.environment")
    before_agents = importlib.import_module("viability_agi_before.agents")
    after_agents = importlib.import_module("viability_agi.agents")
    before_log = importlib.import_module("viability_agi_before.event_log")
    after_log = importlib.import_module("viability_agi.event_log")

    # Pin the wall clock in BOTH event-log copies so created_utc — the one
    # field that can never repeat across two runs — is constant, letting the
    # comparison be raw-byte rather than modulo-timestamp.
    fixed_now = datetime(2026, 10, 31, 12, 0, 0, tzinfo=timezone.utc)

    class _FixedClock:
        @staticmethod
        def now(tz=None):
            return fixed_now

    before_log.datetime = _FixedClock
    after_log.datetime = _FixedClock
    before_perturbations = importlib.import_module("viability_agi_before.perturbations")
    after_perturbations = importlib.import_module("viability_agi.perturbations")
    return (
        (
            before_episode,
            before_replay,
            before_env,
            before_agents,
            before_log,
            before_perturbations,
        ),
        (
            after_episode,
            after_replay,
            after_env,
            after_agents,
            after_log,
            after_perturbations,
        ),
    )


def run_case(modules, tmp: Path, label: str, seed: int, controller: str, perturbation):
    """Write one default-path episode log with both versions; return the bytes.

    The perturbation cases mirror the registered suite (``run_perturbation_suite``):
    the world is ``perturbed_world(condition, seed)`` and the label rides along.
    """
    before, after = modules
    b_episode, b_env, b_agents, b_log, b_perturbations = before[0], before[2], before[3], before[4], before[5]
    a_episode, a_env, a_agents, a_log, a_perturbations = after[0], after[2], after[3], after[4], after[5]

    paths = []
    for tag, episode, env_mod, agents_mod, log_mod, perturbations in (
        ("before", b_episode, b_env, b_agents, b_log, b_perturbations),
        ("after", a_episode, a_env, a_agents, a_log, a_perturbations),
    ):
        config = (
            perturbations.perturbed_world(perturbation, seed)
            if perturbation is not None
            else episode.make_world(seed)
        )
        path = tmp / f"{tag}-{label}.jsonl"
        log = log_mod.JsonlEventLog(path, agent_id=label)
        episode.run_episode(
            env_mod.ViabilityEnv(config),
            agents_mod.build_controller(controller, config, seed=seed),
            HORIZON,
            log,
            perturbation=perturbation,
        )
        paths.append(path)
    return paths


def stream_diff(before_path: Path, after_path: Path) -> str:
    """Diagnose the first record pair that differs in any field but created_utc."""
    before_lines = [json.loads(line) for line in before_path.read_text(encoding="utf-8").splitlines() if line]
    after_lines = [json.loads(line) for line in after_path.read_text(encoding="utf-8").splitlines() if line]
    if len(before_lines) != len(after_lines):
        return f"record count {len(before_lines)} != {len(after_lines)}"
    for index, (left, right) in enumerate(zip(before_lines, after_lines)):
        left.pop("created_utc", None)
        right.pop("created_utc", None)
        if left != right:
            keys = sorted(set(left) | set(right))
            fields = [
                key for key in keys if left.get(key) != right.get(key)
            ]
            return f"record {index} differs in fields {fields}"
    return "no field-level difference outside created_utc"


def replay_case(modules, log_path: Path):
    before, after = modules
    b_replay, a_replay = before[1], after[1]
    return b_replay.replay(log_path), a_replay.replay(log_path)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backup-dir", type=Path, default=DEFAULT_BACKUP_DIR,
        help="directory holding episode.py.orig / replay.py.orig (pre-change)",
    )
    parser.add_argument(
        "--frozen-log", type=Path, default=None,
        help="a registered frozen log to replay through both versions "
        "(default: results/phase1_candidate/candidate-seed0.jsonl if present)",
    )
    args = parser.parse_args()

    workspace = Path(tempfile.mkdtemp(prefix="h2_byte_identical_"))
    failures = 0
    try:
        before_src = build_before_package(args.backup_dir, workspace)
        modules = load_packages(before_src)
        before, after = modules
        tmp = workspace / "logs"
        tmp.mkdir()

        cases = []
        for seed in SEEDS:
            for controller in CONTROLLERS:
                cases.append((f"{controller}-seed{seed}", seed, controller, None))
        for perturbation in PERTURBATIONS:
            cases.append((f"reflex-{perturbation}", 0, "reflex", perturbation))

        print(f"pre-change package: {before_src}")
        print(f"backup dir:         {args.backup_dir}")
        print(f"cases: {len(cases)} (horizon {HORIZON}, default path, no family args)")
        print()
        header = f"{'case':<28}{'before sha256':<20}{'after sha256':<20}{'replay':>8}  verdict"
        print(header)
        print("-" * len(header))
        for label, seed, controller, perturbation in cases:
            before_path, after_path = run_case(modules, tmp, label, seed, controller, perturbation)
            before_bytes = before_path.read_bytes()
            after_bytes = after_path.read_bytes()
            identical = before_bytes == after_bytes
            before_report, after_report = replay_case(modules, before_path)
            replay_identical = before_report == after_report
            ok = identical and replay_identical and after_report["replayed"]
            if not ok:
                failures += 1
            print(
                f"{label:<28}{sha256(before_bytes)[:16]:<20}{sha256(after_bytes)[:16]:<20}"
                f"{str(replay_identical):>8}  "
                f"{'BYTE-IDENTICAL' if ok else 'DIFFERS'}"
            )
            if not identical:
                print(
                    "  raw bytes differ; first stream-level difference:\n"
                    f"    {stream_diff(before_path, after_path)}"
                )
            if not replay_identical:
                print(f"  replay report differs:\n    before={before_report}\n    after={after_report}")
            elif not after_report["replayed"]:
                print(f"  replay mismatches: {after_report['mismatches']}")

        frozen = args.frozen_log
        if frozen is None:
            candidate = PROJECT_ROOT / "results" / "phase1_candidate" / "candidate-seed0.jsonl"
            frozen = candidate if candidate.exists() else None
        if frozen is not None and Path(frozen).exists():
            before_report, after_report = replay_case(modules, Path(frozen))
            frozen_identical = before_report == after_report
            if not frozen_identical or not after_report["replayed"]:
                failures += 1
            print()
            print(
                f"frozen log {Path(frozen).name}: replay report before==after -> "
                f"{frozen_identical}, replayed={after_report['replayed']}, "
                f"steps={after_report['steps']}"
            )
        else:
            print("\nfrozen log: none available, skipped")

        print()
        if failures == 0:
            print(
                "VERDICT: BYTE-IDENTICAL — every default-path event log (raw "
                "file bytes, pinned-clock) and every replay report matches the "
                "pre-change code exactly."
            )
            return 0
        print(f"VERDICT: FAILED — {failures} case(s) differ from the pre-change code.")
        return 1
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
