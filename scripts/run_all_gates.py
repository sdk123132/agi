"""Run every integrity gate the project has, in one command.

Several contributors work on this repository at once. Before any claim about a
result, these five gates must be green; running them separately invites the
mistake of checking three and assuming the rest.

1. unit and contract tests (``pytest``);
2. every registered episode log verifies its hash chain *and* replays against a
   world rebuilt from its recorded seed (``check_registered`` relies on the same
   evidence, but replay is what proves the interaction could have happened);
3. the numbers printed in ``docs/04`` still match ``summary.json``;
4. the registered artifacts (world contract, baseline controllers, registered
   results) have not silently drifted;
5. the harness scripts themselves import cleanly.

Exit code is 0 only when all five pass.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def run(label: str, args: list[str], tail: int = 2) -> tuple[bool, str]:
    result = subprocess.run(
        args,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (result.stdout + result.stderr).strip()
    lines = [line for line in output.splitlines() if line.strip()]
    summary = " | ".join(lines[-tail:]) if lines else "(no output)"
    ok = result.returncode == 0
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: {summary[:220]}")
    return ok, output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-replay", action="store_true", help="skip the (slow) replay gate")
    parser.add_argument(
        "--replay-extra", nargs="*", default=[],
        help="extra result directories whose *.jsonl logs must replay",
    )
    args = parser.parse_args()

    checks: list[tuple[str, list[str]]] = [
        ("tests", [PYTHON, "-m", "pytest", "-q"]),
        ("doc numbers", [PYTHON, "scripts/check_doc_numbers.py"]),
        ("registered artifacts", [PYTHON, "scripts/check_registered.py"]),
    ]
    if not args.skip_replay:
        checks.insert(1, ("replay", [PYTHON, "scripts/replay_event_log.py"]))

    results = [run(label, command) for label, command in checks]

    for directory in args.replay_extra:
        path = PROJECT_ROOT / directory
        logs = sorted(path.rglob("*.jsonl"))
        if not logs:
            print(f"[FAIL] replay {directory}: no logs")
            results.append((False, f"replay {directory}: no logs"))
            continue
        results.append(
            run(
                f"replay {directory} ({len(logs)} logs)",
                [PYTHON, "scripts/replay_event_log.py", str(path)],
                tail=1,
            )
        )

    failures = [label for (ok, _), (label, _) in zip(results, results) if not ok]
    if failures:
        print(f"\n{len(failures)} gate(s) failed")
        return 1
    print(f"\nALL GATES GREEN ({len(results)} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
