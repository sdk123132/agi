"""L1 learnability-gate criteria (docs/42 registered): paired CIs for O1 vs A'
and O1 vs F on the p_dynamics registered band (600-679, n=80).

Per-seed survival steps come from the per-episode JSONL logs (step-event
count, the project's standard steps measure). A' comes from the frozen
phase-1 summary (raw reflex steps, ascending registered seeds).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402


def steps_from_log(path: Path) -> float:
    records = JsonlEventLog(path).read()
    return float(sum(1 for r in records if r["event_type"] == "step"))


def per_seed_steps_from_logs(logs_dir: Path, condition: str) -> dict[int, float]:
    out: dict[int, float] = {}
    for path in sorted(logs_dir.glob(f"{condition}_*.jsonl")):
        seed = int(path.stem.split("_")[-1])
        out[seed] = steps_from_log(path)
    if not out:
        raise SystemExit(f"no {condition}_*.jsonl logs in {logs_dir}")
    return out


def a_prime_steps(a_frozen: Path, condition: str, seeds: list[int]) -> dict[int, float]:
    payload = json.loads(a_frozen.read_text(encoding="utf-8"))
    raw = payload["raw"][condition]["reflex"]["steps"]
    if len(raw) != len(seeds):
        raise SystemExit(f"A' steps length {len(raw)} != {len(seeds)} seeds")
    return {int(seed): float(steps) for seed, steps in zip(seeds, raw)}


def paired(o1: dict[int, float], other: dict[int, float]) -> dict:
    seeds = sorted(set(o1) & set(other))
    if len(seeds) != 80:
        raise SystemExit(f"paired seeds = {len(seeds)} != 80")
    diffs = [o1[s] - other[s] for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "n": len(seeds),
        "mean_diff": statistics.fmean(diffs),
        "ci95": [low, high],
        "sd": statistics.stdev(diffs),
        "three_state": (
            "pass" if low > 0 else "confirmed_failure" if high < 0 else "indeterminate"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--o1-summary", required=True, help="for the output location + protocol check")
    parser.add_argument("--o1-logs", required=True)
    parser.add_argument("--f-logs", required=True)
    parser.add_argument("--a-frozen", required=True)
    parser.add_argument("--condition", default="p_dynamics")
    args = parser.parse_args()

    o1 = per_seed_steps_from_logs(Path(args.o1_logs), args.condition)
    f_arm = per_seed_steps_from_logs(Path(args.f_logs), args.condition)
    seeds = sorted(o1)
    if seeds != list(range(600, 680)):
        raise SystemExit(f"O1 seeds not the registered band: {seeds[:3]}...{seeds[-3:]}")
    a_prime = a_prime_steps(Path(args.a_frozen), args.condition, seeds)

    result = {
        "condition": args.condition,
        "criterion_1_O1_vs_A_prime": paired(o1, a_prime),
        "criterion_2_O1_vs_F": paired(o1, f_arm),
        "means": {
            "O1_mean": statistics.fmean(o1.values()),
            "A_prime_mean": statistics.fmean(a_prime.values()),
            "F_mean": statistics.fmean(f_arm.values()),
        },
        "note": "docs/42 registered criteria; paired_bootstrap_ci imported, not copied.",
    }
    out = Path(args.o1_summary).parent / "l1_gate_criteria.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
