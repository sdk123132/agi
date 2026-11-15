"""docs/62 §6 rework item ⑤ -- uniform damage-rate recomputation from raw logs.

The §5 damage column was produced by different code paths per arm. This script
throws both columns away and recomputes damage for BOTH arms (C-TR and A')
from the raw episode JSONL logs with one code path:

    damage_events = number of steps whose observation.integrity decreased vs the
                    previous step (the reset observation is the baseline), i.e.
                    the codebase's ``damage_event_count`` definition;
    damage_events_per_hundred = 100 * damage_events / n_steps.

It then pairs per seed (C-TR − A', same seed) and reports the mean paired
difference with a deterministic percentile bootstrap 95% CI (stdlib only, so it
runs without numpy). Output: ``results/h1v2gen_aprime_damage_recompute.json``.

Also cross-checks the A' mean against each condition's ``summary.json`` when
present, so a silent drift between the recompute and the stored summary is
caught rather than trusted.
"""

from __future__ import annotations

import json
import random
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"

# condition -> (A' dir, C-TR dir)
CONDITIONS = {
    "clean": ("h1v2gen_aprime_clean", "h1v2gen_ctr_clean"),
    "p_resource_layout": ("h1v2gen_aprime_p_resource_layout", "h1v2gen_ctr_p_resource_layout"),
    "p_dynamics": ("h1v2gen_aprime_p_dynamics", "h1v2gen_ctr_p_dynamics"),
    "p_vision": ("h1v2gen_aprime_p_vision", "h1v2gen_ctr_p_vision"),
    "p_hazard": ("h1v2gen_aprime_p_hazard", "h1v2gen_ctr_p_hazard"),
    "p_body": ("h1v2gen_aprime_p_body", "h1v2gen_ctr_p_body"),
    "p_scarcity": ("h1v2gen_aprime_p_scarcity", "h1v2gen_ctr_p_scarcity"),
}

BOOTSTRAP_SEED = 20261101
BOOTSTRAP_RESAMPLES = 20000


def read_events(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def damage_from_log(path: Path) -> dict:
    previous = None
    damage = 0
    n_steps = 0
    last_alive = False
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            obs = record["payload"]["observation"]
            integrity = float(obs["integrity"])
            event_type = record.get("event_type")
            if event_type == "reset":
                previous = integrity
                continue
            if event_type != "step":
                continue
            n_steps += 1
            damage += int(integrity < previous)
            previous = integrity
            last_alive = bool(obs.get("alive", False))
    if n_steps == 0:
        raise SystemExit(f"no step events: {path}")
    return {
        "damage_events": damage,
        "damage_events_per_hundred": 100.0 * damage / n_steps,
        "steps": n_steps,
        "survived": last_alive,
    }


def index_seeds(directory: Path, pattern: str, seed_extract) -> dict[int, Path]:
    out: dict[int, Path] = {}
    for path in sorted(directory.glob(pattern)):
        seed = seed_extract(path)
        if seed is not None:
            out[seed] = path
    return out


def bootstrap_ci(diffs: list[float]) -> tuple[float, float]:
    if len(diffs) == 1:
        return diffs[0], diffs[0]
    rng = random.Random(BOOTSTRAP_SEED)
    n = len(diffs)
    means = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        means.append(statistics.fmean(diffs[rng.randrange(n)] for _ in range(n)))
    means.sort()
    low = means[int(0.025 * BOOTSTRAP_RESAMPLES)]
    high = means[int(0.975 * BOOTSTRAP_RESAMPLES)]
    return low, high


def three_state(low: float, high: float) -> str:
    if low > 0:
        return "C-TR_higher"
    if high < 0:
        return "C-TR_lower"
    return "indeterminate"


def a_seed(path: Path) -> int:
    # results/h1v2gen_aprime_<c>/target-<seed>.jsonl
    return int(path.stem.split("-", 1)[1])


def ctr_seed(path: Path) -> int:
    # results/h1v2gen_ctr_<c>/<c>_<seed>.jsonl
    return int(path.stem.rsplit("_", 1)[1])


def main() -> int:
    report = {"what": "docs/62 §6 rework ⑤ uniform damage recompute from raw logs",
              "method": "damage_event_count (integrity decrease vs reset baseline); "
                        "paired C-TR − A' per seed; percentile bootstrap 95% CI",
              "conditions": {}}
    print(f"{'condition':20s} {'n':>4s} {'A_dmg':>7s} {'C_dmg':>7s} {'diff':>7s} {'CI':>18s} {'state':>14s} {'sum_chk':>8s}")
    for cond, (a_dir, c_dir) in CONDITIONS.items():
        a_map = index_seeds(RESULTS / a_dir, "target-*.jsonl", a_seed)
        c_map = index_seeds(RESULTS / c_dir, f"{cond}_*.jsonl", ctr_seed)
        seeds = sorted(set(a_map) & set(c_map))
        if not seeds:
            print(f"{cond:20s}  -- no paired logs (A'={len(a_map)}, C-TR={len(c_map)})")
            continue
        a_rates, c_rates, diffs = [], [], []
        a_damage = c_damage = 0
        for seed in seeds:
            a = damage_from_log(a_map[seed])
            c = damage_from_log(c_map[seed])
            a_rates.append(a["damage_events_per_hundred"])
            c_rates.append(c["damage_events_per_hundred"])
            a_damage += a["damage_events"]
            c_damage += c["damage_events"]
            diffs.append(c["damage_events_per_hundred"] - a["damage_events_per_hundred"])
        low, high = bootstrap_ci(diffs)
        a_mean = statistics.fmean(a_rates)
        c_mean = statistics.fmean(c_rates)
        diff_mean = statistics.fmean(diffs)
        # cross-check against stored A' summary if present
        sum_chk = "n/a"
        summary_path = RESULTS / a_dir / "summary.json"
        if summary_path.exists():
            stored = json.loads(summary_path.read_text(encoding="utf-8"))["summary"]
            stored_mean = stored.get("mean_damage_events_per_hundred")
            if stored_mean is not None:
                sum_chk = "OK" if abs(stored_mean - a_mean) < 1e-6 else f"DRIFT({stored_mean:.4f})"
        report["conditions"][cond] = {
            "n": len(seeds),
            "a_mean_damage_per_hundred": a_mean,
            "ctr_mean_damage_per_hundred": c_mean,
            "paired_diff_mean": diff_mean,
            "paired_diff_ci95": [low, high],
            "state": three_state(low, high),
            "a_total_damage_events": a_damage,
            "ctr_total_damage_events": c_damage,
            "summary_cross_check": sum_chk,
        }
        print(f"{cond:20s} {len(seeds):4d} {a_mean:7.4f} {c_mean:7.4f} {diff_mean:7.4f} "
              f"[{low:7.4f},{high:7.4f}] {three_state(low, high):>14s} {sum_chk:>8s}")

    out = RESULTS / "h1v2gen_aprime_damage_recompute.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
