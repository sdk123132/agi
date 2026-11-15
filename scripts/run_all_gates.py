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
5. the harness scripts themselves import cleanly;
6. every axis-A result written after the identity cutoff carries `comparison{arm, control,
   anchor, question_id}` (docs/757 warned for two rounds; docs/761 made it strict).

Exit code is 0 only when all of them pass.

AL122/F182: the registered gate prints "digests: N cached, M computed" and this
runner used to echo only the last two lines, which are exactly the cache line and
the verdict - so the one number that says HOW MUCH was verified never reached the
human. It now shows three lines and, with --strict, refuses a run that leaned on
the cache (use ``check_registered.py --no-cache`` before publishing).
"""

from __future__ import annotations

import argparse
import os
import re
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
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: {summary[:260]}")
    return ok, output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-replay", action="store_true", help="skip the (slow) replay gate")
    parser.add_argument(
        "--replay-extra", nargs="*", default=[],
        help="extra result directories whose *.jsonl logs must replay",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="fail if the registered gate reused cached digests (publishing needs --no-cache)",
    )
    args = parser.parse_args()

    checks: list[tuple[str, list[str]]] = [
        ("tests", [PYTHON, "-m", "pytest", "-q"]),
        ("doc numbers", [PYTHON, "scripts/check_doc_numbers.py"]),
        ("registered artifacts", [PYTHON, "scripts/check_registered.py"]),
        # docs/761: warn mode ran its two rounds (docs/757, docs/758).  --no-write because the
        # checker's JSON is append-only and a gate must judge, not write.
        ("axis-A identity", [PYTHON, "scripts/axisA_identity_check.py", "--strict",
                              "--no-write"]),
        # docs/812: the claims table expires; warn rounds are over.
        ("avoidable gaps", [PYTHON, "scripts/avoidable_gap_check.py", "--strict",
                             "--no-write"]),
        # docs/820: a block-level mean without its block vector can never be rechecked.
        ("block vectors", [PYTHON, "scripts/block_vector_check.py", "--strict",
                             "--no-write"]),
        # docs/846: the symbol scan stops warning and starts failing from document 846 on.
        ("symbols", [PYTHON, "scripts/symbol_scan.py", "--strict", "--no-write"]),
        # docs/1362: owner authorised making the H8 criterion detector a BLOCKING gate.
        # Progressive enforcement: a pre-registration that ships a schema must be clean
        # (RED/AMBER block); one without a schema is `not_formalized` and does NOT block,
        # because natural-language criteria cannot be formalised. Cutoff 1362, no
        # retroactive penalty. A standing regression self-test keeps the three historical
        # pathological criteria RED every run so the gate is never a silent no-op.
        ("prereg criteria", [PYTHON, "scripts/prereg_gate_sweep.py", "--strict", "--no-write"]),
    ]
    if not args.skip_replay:
        checks.insert(1, ("replay", [PYTHON, "scripts/replay_event_log.py"]))

    results: list[tuple[str, bool, str]] = []
    for label, command in checks:
        # docs/409: --strict means "prove it", so the inner gate must recompute
        # every digest rather than merely complain that it used the cache. Set the
        # variable for the duration of the call only (subprocesses inherit env).
        strict_here = args.strict and label == "registered artifacts"
        if strict_here:
            os.environ["CHECK_REGISTERED_NO_CACHE"] = "1"
        try:
            ok, output = run(label, command,
                             tail=3 if label == "registered artifacts" else 2)
        finally:
            if strict_here:
                os.environ.pop("CHECK_REGISTERED_NO_CACHE", None)
        results.append((label, ok, output))

    if args.strict:
        for label, ok, output in list(results):
            if label != "registered artifacts":
                continue
            m = re.search(r"digests: (\d+) cached, (\d+) computed", output)
            if not ok or m is None:
                print("[FAIL] strict: could not read the digest counts")
                results.append(("strict digests", False, ""))
            elif int(m.group(1)) > 0:
                print(f"[FAIL] strict: {m.group(1)} digests came from the cache")
                results.append(("strict digests", False, ""))

    for directory in args.replay_extra:
        path = PROJECT_ROOT / directory
        logs = sorted(path.rglob("*.jsonl"))
        if not logs:
            print(f"[FAIL] replay {directory}: no logs")
            results.append((f"replay {directory}", False, ""))
            continue
        ok, output = run(f"replay {directory} ({len(logs)} logs)",
                         [PYTHON, "scripts/replay_event_log.py", str(path)], tail=1)
        results.append((f"replay {directory}", ok, output))

    failures = [label for label, ok, _ in results if not ok]
    if failures:
        print(f"\n{len(failures)} gate(s) failed: {', '.join(failures)}")
        return 1
    print(f"\nALL GATES GREEN ({len(results)} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
