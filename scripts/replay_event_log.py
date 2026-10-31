"""Verify and replay episode event logs against the frozen phase-0 world."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.replay import replay  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "logs", nargs="*", default=None,
        help=(
            "event log files or directories (searched recursively); defaults to "
            "every *.jsonl under results/phase0_baselines"
        ),
    )
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    return parser.parse_args()


def expand(paths: list[str]) -> list[Path]:
    """Files pass through; a directory contributes every *.jsonl below it."""
    expanded: list[Path] = []
    for item in paths:
        path = Path(item)
        expanded.extend(sorted(path.rglob("*.jsonl")) if path.is_dir() else [path])
    return expanded


def main() -> int:
    args = parse_args()
    default_dir = PROJECT_ROOT / "results" / "phase0_baselines"
    paths = expand(args.logs) if args.logs else sorted(default_dir.glob("*.jsonl"))
    if not paths:
        print(f"no event logs found in {default_dir}")
        return 1

    reports = [replay(path) for path in paths]
    episode_reports = [item for item in reports if item["kind"] == "episode"]
    skipped = [item for item in reports if item["kind"] != "episode"]
    if not episode_reports:
        print("no episode logs found in the supplied paths")
        return 1
    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        header = (
            f"{'log':<28}{'events':>7}{'chain':>7}{'replay':>7}"
            f"{'steps':>7}{'food':>6}{'reward':>9}  mismatches"
        )
        print(header)
        print("-" * len(header))
        for item in episode_reports:
            print(
                f"{str(item['log']):<28}{int(item['events']):>7}"
                f"{str(item['chain_verified']):>7}{str(item['replayed']):>7}"
                f"{int(item['steps']):>7}{int(item['resources_consumed']):>6}"
                f"{float(item['reward']):>9.2f}  {'; '.join(item['mismatches'][:2])}"
            )
        for item in skipped:
            print(
                f"{str(item['log']):<28}{'skipped':>7}  not an episode log "
                f"({item['kind']}, chain_verified={item['chain_verified']})"
            )
    clean = sum(
        1 for item in episode_reports if item["chain_verified"] and item["replayed"]
    )
    print(
        f"\n{clean}/{len(episode_reports)} episode logs verified and replayed cleanly"
        + (f" ({len(skipped)} non-episode files skipped)" if skipped else "")
    )
    return 0 if clean == len(episode_reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
