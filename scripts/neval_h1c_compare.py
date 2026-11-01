"""docs/60 §3 mechanical paired comparisons over the H1c chain results.

Reads the four arm directories (``h1c_chain_t``, ``h1c_chain_tw``,
``h1c_chain_twf/train`` + ``h1c_chain_twf/target``, ``h1c_chain_aprime``),
re-verifies every target-life event-log hash chain, extracts the early-20
mechanism quartet per life from the logs (cached per arm), and computes the
registered comparisons:

* primary: per-seed steps paired differences (TW−T, TWF−TW, TWF−A′, n=900)
  with the ``paired_bootstrap_ci`` 95% CI three-state verdict;
* protection endpoints: the early20 four-piece (forage_success, energy_gained,
  energy_spent, damage_events) per comparison — any confirmed early-window
  deterioration is reported as measured (docs/60 §3);
* FEMA activity statistics for TWF−TW: total vetoes across the 900 target
  lives; below the registered 10-veto activity floor the comparison is
  labelled 未检验 (untested) — never "no effect" (docs/60 §3);
* per-arm full-precision descriptive statistics (mean/median/min/max steps,
  survival, damage, energy, resources, vetoes) and the TWF training-life
  description.

All verdicts are mechanical (imported frozen machinery, fixed RNG); this
script reports numbers and three-state labels only — no interpretation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.analyze_h1b4_pilot import EARLY_WINDOW, life_record  # noqa: E402
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402

COMPARISONS = (
    ("tw_minus_t", "h1c_chain_tw", "h1c_chain_t"),
    ("twf_minus_tw", "h1c_chain_twf/target", "h1c_chain_tw"),
    ("twf_minus_aprime", "h1c_chain_twf/target", "h1c_chain_aprime"),
)
# COMPARISONS carry the registered directory names for the report; the arms
# dict is keyed by the short arm keys below.
ARM_KEY_OF_DIR = {
    "h1c_chain_t": "t",
    "h1c_chain_tw": "tw",
    "h1c_chain_twf/target": "twf_target",
    "h1c_chain_aprime": "aprime",
}
EARLY_METRICS = ("forage_success", "energy_gained", "energy_spent", "damage_events")
FEMA_ACTIVITY_FLOOR = 10  # docs/60 §2: <10 total vetoes / 900 lives -> 未检验


def three_state(low: float, high: float) -> str:
    return "pass" if low > 0 else "confirmed_failure" if high < 0 else "indeterminate"


def paired_block(first: dict[int, float], second: dict[int, float]) -> dict:
    seeds = sorted(set(first) & set(second))
    if not seeds:
        raise SystemExit("paired block: no overlapping seeds")
    diffs = [first[s] - second[s] for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "n": len(seeds),
        "mean_diff": sum(diffs) / len(diffs),
        "ci95": [low, high],
        "three_state": three_state(low, high),
        "diff_positive_seeds": sum(1 for d in diffs if d > 0),
        "diff_zero_seeds": sum(1 for d in diffs if d == 0),
        "diff_negative_seeds": sum(1 for d in diffs if d < 0),
    }


def load_lines(arm_dir: Path) -> dict[int, dict]:
    lines = {}
    for line in (arm_dir / "summary_lines.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        if int(payload["seed"]) in lines:
            raise SystemExit(f"duplicate summary line for seed {payload['seed']} in {arm_dir}")
        lines[int(payload["seed"])] = payload
    if not lines:
        raise SystemExit(f"no summary lines in {arm_dir}")
    return lines


def verify_and_parse_logs(arm_dir: Path, seeds: list[int], refresh: bool) -> dict[int, dict]:
    """Hash-chain verify + early20 quartet per life, cached in the arm dir.

    One cache holds both the chain-verification result and the early20
    quartet (life_record convention, scripts/analyze_h1b4_pilot.py), so a
    re-run never re-reads the logs unless --refresh is passed."""
    cache_path = arm_dir / "early20_lines.jsonl"
    cached: dict[int, dict] = {}
    if cache_path.exists() and not refresh:
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                payload = json.loads(line)
                cached[int(payload["seed"])] = payload
    missing = [seed for seed in seeds if seed not in cached]
    if not missing:
        return cached
    for index, seed in enumerate(missing):
        path = arm_dir / f"p_hazard_{seed}.jsonl"
        if not path.exists():
            raise SystemExit(f"missing episode log: {path}")
        record = life_record(path)
        record["seed"] = seed
        record["chain_verified"] = bool(JsonlEventLog(path).verify())
        cached[seed] = record
        if (index + 1) % 100 == 0:
            print(f"  parsed {index + 1}/{len(missing)} logs in {arm_dir.name}", flush=True)
    with cache_path.open("w", encoding="utf-8") as handle:
        for seed in seeds:
            if seed in cached:
                handle.write(json.dumps(cached[seed], ensure_ascii=False, sort_keys=True) + "\n")
    return cached


def arm_descriptive(arm_dir: Path, lines: dict[int, dict], early: dict[int, dict]) -> dict:
    steps = [lines[s]["steps"] for s in sorted(lines)]
    survived = [bool(lines[s]["survived"]) for s in sorted(lines)]
    vetoes = sum(int(lines[s].get("veto_count", 0)) for s in lines)
    unverified = [s for s in sorted(early) if not early[s]["chain_verified"]]
    if unverified:
        raise SystemExit(f"chain verification failed for {len(unverified)} lives in {arm_dir}, e.g. {unverified[:5]}")
    return {
        "dir": str(arm_dir),
        "n": len(lines),
        "steps_mean": statistics.fmean(steps),
        "steps_median": statistics.median(steps),
        "steps_min": min(steps),
        "steps_max": max(steps),
        "survived": sum(survived),
        "survival_rate": sum(survived) / len(survived),
        "damage_taken_mean": statistics.fmean([float(lines[s].get("damage_taken", 0.0)) for s in lines]),
        "energy_mean": statistics.fmean([float(lines[s].get("energy", 0.0)) for s in lines]),
        "resources_consumed_mean": statistics.fmean(
            [float(lines[s].get("resources_consumed", 0)) for s in lines]
        ),
        "veto_total": vetoes,
        "early20_damage_events_total": sum(int(early[s]["damage_events"]) for s in early),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", default=str(PROJECT_ROOT / "results"))
    parser.add_argument("--out", default=None)
    parser.add_argument("--refresh", action="store_true", help="re-parse logs ignoring caches")
    args = parser.parse_args()
    root = Path(args.results_root)
    out = Path(args.out) if args.out else root / "h1c_chain_comparisons.json"

    arm_dirs = {
        "t": root / "h1c_chain_t",
        "tw": root / "h1c_chain_tw",
        "twf_target": root / "h1c_chain_twf" / "target",
        "aprime": root / "h1c_chain_aprime",
    }
    twf_train_dir = root / "h1c_chain_twf" / "train"
    for name, arm_dir in arm_dirs.items():
        if not (arm_dir / "summary_lines.jsonl").exists():
            raise SystemExit(f"missing {name} summary: {arm_dir / 'summary_lines.jsonl'}")

    arms: dict[str, dict[int, dict]] = {name: load_lines(arm_dir) for name, arm_dir in arm_dirs.items()}
    seed_sets = {name: sorted(lines) for name, lines in arms.items()}
    reference = seed_sets["t"]
    for name, seeds in seed_sets.items():
        if seeds != reference:
            raise SystemExit(f"seed set mismatch for {name}: {seeds[:3]}... vs t {reference[:3]}...")
    print(f"loaded {len(reference)} paired target seeds per arm; parsing logs", flush=True)

    early = {}
    for name, arm_dir in arm_dirs.items():
        print(f"verify+parse {name}", flush=True)
        early[name] = verify_and_parse_logs(arm_dir, reference, args.refresh)

    arms_out = {}
    for name, arm_dir in arm_dirs.items():
        arms_out[name] = arm_descriptive(arm_dir, arms[name], early[name])
        arms_out[name]["seed_range"] = [reference[0], reference[-1]]

    comparisons = {}
    for comp_name, first_dir, second_dir in COMPARISONS:
        first, second = ARM_KEY_OF_DIR[first_dir], ARM_KEY_OF_DIR[second_dir]
        block = {
            "first": first_dir,
            "second": second_dir,
            "primary_steps": paired_block(
                {s: float(arms[first][s]["steps"]) for s in reference},
                {s: float(arms[second][s]["steps"]) for s in reference},
            ),
            "survived_binary_secondary": paired_block(
                {s: float(bool(arms[first][s]["survived"])) for s in reference},
                {s: float(bool(arms[second][s]["survived"])) for s in reference},
            ),
            "early20": {
                metric: paired_block(
                    {s: float(early[first][s][metric]) for s in reference},
                    {s: float(early[second][s][metric]) for s in reference},
                )
                for metric in EARLY_METRICS
            },
        }
        comparisons[comp_name] = block

    # FEMA activity statistics (docs/60 §2-§3): total vetoes over the 900
    # TWF target lives; below the floor the TWF-TW comparison is 未检验.
    veto_lines = []
    veto_path = arm_dirs["twf_target"] / "vetoes.jsonl"
    if veto_path.exists():
        for line in veto_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                veto_lines.append(json.loads(line))
    total_vetoes = sum(int(line.get("veto_count", 0)) for line in arms["twf_target"].values())
    veto_events = len(veto_lines)
    if total_vetoes != veto_events:
        raise SystemExit(f"veto bookkeeping mismatch: summary {total_vetoes} vs veto log {veto_events}")
    sufficient = total_vetoes >= FEMA_ACTIVITY_FLOOR
    fema_activity = {
        "arm": "twf_target",
        "total_vetoes": total_vetoes,
        "lives_with_vetoes": sum(1 for line in arms["twf_target"].values() if line.get("veto_count", 0) > 0),
        "lives": len(arms["twf_target"]),
        "activity_floor": FEMA_ACTIVITY_FLOOR,
        "sufficient": sufficient,
        "disposition": (
            "tested (activity floor met)"
            if sufficient
            else "未检验 / untested — docs/60 §3: FEMA 活性不足（否决 <10 次）＝未检验，不得写成无效"
        ),
        "applies_to": "twf_minus_tw",
    }
    if not sufficient:
        comparisons["twf_minus_tw"]["fema_activity_insufficient"] = True

    # TWF training-life description (not part of any paired comparison).
    twf_train = None
    if (twf_train_dir / "summary_lines.jsonl").exists():
        train_lines = load_lines(twf_train_dir)
        steps = [train_lines[s]["steps"] for s in sorted(train_lines)]
        atoms_totals = {
            "n_events": sum(int(train_lines[s].get("atoms", {}).get("n_events", 0)) for s in train_lines),
            "n_damage": sum(int(train_lines[s].get("atoms", {}).get("n_damage", 0)) for s in train_lines),
            "n_safe": sum(int(train_lines[s].get("atoms", {}).get("n_safe", 0)) for s in train_lines),
            "n_move_sectored": sum(
                int(train_lines[s].get("atoms", {}).get("n_move_sectored", 0)) for s in train_lines
            ),
        }
        twf_train = {
            "dir": str(twf_train_dir),
            "n": len(train_lines),
            "seed_range": [min(train_lines), max(train_lines)],
            "steps_mean": statistics.fmean(steps),
            "steps_median": statistics.median(steps),
            "steps_min": min(steps),
            "steps_max": max(steps),
            "survived": sum(bool(train_lines[s]["survived"]) for s in train_lines),
            "atoms_mined": atoms_totals,
        }

    checkpoint_shas = {}
    for name, arm_dir in arm_dirs.items():
        summary_path = arm_dir / "summary.json"
        if summary_path.exists():
            payload = json.loads(summary_path.read_text(encoding="utf-8"))
            sha = payload.get("protocol", {}).get("checkpoint_sha256")
            if sha:
                checkpoint_shas[name] = sha

    payload = {
        "protocol": {
            "registration": "docs/60_H1c增量链T-TW-TWF-Aprime预注册.md (已登记正式比较)",
            "comparisons_registered_order": [c[0] for c in COMPARISONS],
            "primary_metric": "steps survived, per-seed paired differences, "
            "95% CI three-state (paired_bootstrap_ci import)",
            "paired_bootstrap_ci": "scripts.episodic_action_probe.paired_bootstrap_ci "
            "(RNG 20261030, 20000 resamples, percentile)",
            "early20": "EARLY_WINDOW=20 quartet (forage_success, energy_gained, "
            "energy_spent, damage_events) — scripts.analyze_h1b4_pilot.life_record convention",
            "three_state": "pass if ci95 low > 0; confirmed_failure if ci95 high < 0; "
            "else indeterminate (diff = first arm − second arm)",
            "survived_binary_secondary": "0/1 survival paired diffs — disclosed secondary, "
            "ties dominate by construction",
            "seed_bands": {"train": "986000-986899 (TWF train lives only)",
                           "target": "988000-988899 (all arms, paired per seed)"},
            "multiplicity_disclosure": "3 registered main comparisons reported as measured, "
            "no post-hoc correction (docs/60 §3)",
            "masking_disclosure": "TWF−TW is a factor-stacked comparison — the docs/54 §6-2 "
            "F_CE masking lesson applies; reported as measured",
            "checkpoint_sha256_by_arm": checkpoint_shas,
            "fema_activity_floor": FEMA_ACTIVITY_FLOOR,
            "interpretation": "none — mechanical numbers only (docs/60 §5)",
        },
        "arms": arms_out,
        "twf_training_lives": twf_train,
        "fema_activity": fema_activity,
        "comparisons": comparisons,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out}", flush=True)

    for comp_name, _, _ in COMPARISONS:
        block = comparisons[comp_name]
        ci = block["primary_steps"]["ci95"]
        print(
            f"{comp_name}: steps {block['primary_steps']['mean_diff']:+.3f} "
            f"ci95 [{ci[0]:+.3f}, {ci[1]:+.3f}] -> {block['primary_steps']['three_state']} "
            f"(n={block['primary_steps']['n']})",
            flush=True,
        )
    print(
        f"FEMA activity: {total_vetoes} vetoes / {len(arms['twf_target'])} lives "
        f"(floor {FEMA_ACTIVITY_FLOOR}) -> {fema_activity['disposition']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
