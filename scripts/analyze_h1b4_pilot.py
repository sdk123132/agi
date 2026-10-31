"""docs/48 §3 pilot interpretation numbers (diagnostic): paired CIs from the
ALREADY-COLLECTED three-arm eval logs — no new eval runs, no existing file is
modified. Cells per checkpoint (mlp_v5 / pdyn_l1): C vs A, C vs B, A vs B on
per-seed steps (the survival paired-difference endpoint), plus the early20
mechanism quartet (forage_success, energy_gained, energy_spent,
damage_events) paired per seed. Writes results/h1b4_pilot_comparisons.json.

diff convention: every "X_vs_Y" cell is paired diff X - Y per seed (same seed
= same world across arms); positive favors X. three_state labels follow
analyze_h1b_step1.py: pass = CI entirely > 0, confirmed_failure = CI entirely
< 0, indeterminate = CI contains 0. paired_bootstrap_ci is imported (registered
RNG 20261030, 20000 resamples), not copied. Pilot numbers do not enter
conclusions (docs/48 §4).
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402

ARMS = ("A", "B", "C")
COMPARISONS = ("C_vs_A", "C_vs_B", "A_vs_B")
CHECKPOINTS = {"mlp_v5": "neval_h1b4_mlp_v5", "pdyn_l1": "neval_h1b4_pdyn_l1"}
EARLY_WINDOW = 20
METRICS = ("forage_success", "energy_gained", "energy_spent", "damage_events")


def life_record(path: Path) -> dict:
    """One life's step count + first-20-step mechanism quartet from the event
    log.

    early20 口径 (recorded verbatim in the JSON):
    - window: the first EARLY_WINDOW step events of the life (truncated when
      the life died earlier);
    - forage_success: window steps with info.consumed_resource_id != null;
    - energy_gained: fsum of info.energy_gained — the env sets it only on a
      forage that actually moved energy (realized post-cap gain); rest gains
      are NOT recorded in that field;
    - energy_spent: realized observation.energy drops, sum(max(0, E[t-1] -
      E[t])) over consecutive observations from the reset state through the
      window's last step (passive + move costs as realized; increases never
      enter — forage gains are energy_gained, rest gains appear in neither);
    - damage_events: window steps whose observation.integrity is below the
      previous step's (binary per step, the ledger damage convention).
    """
    steps = 0
    prev_energy: float | None = None
    prev_integrity: float | None = None
    gained: list[float] = []
    spent = 0.0
    damage = 0
    for record in JsonlEventLog(path).read():
        payload = record["payload"]
        if record["event_type"] == "reset":
            obs = payload["observation"]
            prev_energy = float(obs["energy"])
            prev_integrity = float(obs["integrity"])
            continue
        if record["event_type"] != "step":
            continue
        steps += 1
        obs = payload["observation"]
        energy = float(obs["energy"])
        integrity = float(obs["integrity"])
        if steps <= EARLY_WINDOW:
            gained.append(float(payload["info"]["energy_gained"]))
            if prev_energy is not None and energy < prev_energy:
                spent += prev_energy - energy
            if prev_integrity is not None and integrity < prev_integrity:
                damage += 1
        prev_energy, prev_integrity = energy, integrity
    return {
        "steps": steps,
        "forage_success": sum(1 for g in gained if g > 0.0),
        "energy_gained": math.fsum(gained),
        "energy_spent": spent,
        "damage_events": damage,
    }


def per_seed_metrics(logs_dir: Path) -> dict[int, dict]:
    out = {}
    for path in sorted(Path(logs_dir).glob("p_dynamics_*.jsonl")):
        out[int(path.stem.split("_")[-1])] = life_record(path)
    if not out:
        raise SystemExit(f"no p_dynamics_*.jsonl in {logs_dir}")
    return out


def paired_series(a: dict[int, float], b: dict[int, float]) -> dict:
    seeds = sorted(set(a) & set(b))
    diffs = [a[s] - b[s] for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "n": len(seeds),
        "mean_diff": round(statistics.fmean(diffs), 4),
        "ci95": [round(low, 4), round(high, 4)],
        "sd": round(statistics.stdev(diffs), 4) if len(seeds) > 1 else 0.0,
        "three_state": (
            "pass" if low > 0 else "confirmed_failure" if high < 0 else "indeterminate"
        ),
    }


def survived_from_summary(path: Path) -> int:
    summary = json.loads(Path(path).read_text(encoding="utf-8"))
    return int(summary["conditions"][0]["survived"])


def main() -> int:
    res = ROOT / "results"

    checkpoint_out: dict = {}
    early20_out: dict = {}
    for short, dirname in CHECKPOINTS.items():
        per_dir = {
            arm: per_seed_metrics(res / f"{dirname}_{arm}") for arm in ARMS
        }

        steps = {arm: {s: v["steps"] for s, v in per_dir[arm].items()} for arm in ARMS}
        cells: dict = {}
        for comp in COMPARISONS:
            first, second = comp.split("_vs_")
            cell = paired_series(steps[first], steps[second])
            cell["mean_steps"] = {
                first: round(statistics.fmean(steps[first].values()), 3),
                second: round(statistics.fmean(steps[second].values()), 3),
            }
            cells[comp] = cell
        checkpoint_out[short] = {
            "survived_counts": {
                arm: survived_from_summary(res / f"{dirname}_{arm}" / "summary.json")
                for arm in ARMS
            },
            **cells,
        }

        per_arm_means = {}
        for arm in ARMS:
            lives = per_dir[arm]
            per_arm_means[arm] = {
                "n_lives": len(lives),
                "lives_under_20": sum(
                    1 for v in lives.values() if v["steps"] < EARLY_WINDOW
                ),
                **{
                    metric: round(
                        statistics.fmean(v[metric] for v in lives.values()), 4
                    )
                    for metric in METRICS
                },
            }
        comp_out: dict = {}
        for comp in COMPARISONS:
            first, second = comp.split("_vs_")
            comp_out[comp] = {
                metric: paired_series(
                    {s: v[metric] for s, v in per_dir[first].items()},
                    {s: v[metric] for s, v in per_dir[second].items()},
                )
                for metric in METRICS
            }
        early20_out[short] = {"per_arm_means": per_arm_means, **comp_out}

    result = {
        "what": (
            "docs/48 §3 three-arm pilot interpretation numbers, recomputed from "
            "stored eval logs (no new evals); diagnostic-level — pilot numbers "
            "do not enter conclusions (docs/48 §4)"
        ),
        "date": "2026-10-31",
        "diff_convention": (
            "every 'X_vs_Y' cell is the per-seed paired diff X - Y (same seed = "
            "same world across arms); positive favors X. three_state on the 95% "
            "CI of the mean diff: pass = CI entirely > 0, confirmed_failure = CI "
            "entirely < 0, indeterminate = CI contains 0"
        ),
        "early20_definitions": {
            "window": "first 20 step events of each life, truncated when the life died earlier",
            "forage_success": "count of window steps with info.consumed_resource_id != null",
            "energy_gained": (
                "math.fsum of info.energy_gained over the window; the env sets "
                "that field only on a forage that actually moved energy "
                "(realized post-cap gain) — rest gains are not recorded there"
            ),
            "energy_spent": (
                "sum(max(0, E[t-1] - E[t])) over consecutive observation.energy "
                "from the reset state through the window's last step — realized "
                "passive + move costs; increases excluded (forage gains are "
                "energy_gained; rest gains appear in neither field)"
            ),
            "damage_events": (
                "count of window steps whose observation.integrity is below the "
                "previous step's (binary per step, the ledger damage convention)"
            ),
            "pairing": (
                "per-seed paired differences across arms; paired_bootstrap_ci "
                "imported from scripts.episodic_action_probe (RNG 20261030, "
                "20000 resamples), not copied"
            ),
        },
        "checkpoint": checkpoint_out,
        "early20": early20_out,
    }
    out = res / "h1b4_pilot_comparisons.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print("== steps cells (diff = first - second) ==")
    for short in CHECKPOINTS:
        for comp in COMPARISONS:
            cell = checkpoint_out[short][comp]
            print(
                f"{short} {comp}: mean_diff {cell['mean_diff']} "
                f"ci95 {cell['ci95']} -> {cell['three_state']} "
                f"(mean {cell['mean_steps']}, survived {checkpoint_out[short]['survived_counts']})"
            )
    print("== early20 per-arm means ==")
    for short in CHECKPOINTS:
        for arm in ARMS:
            print(short, arm, json.dumps(early20_out[short]["per_arm_means"][arm]))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
