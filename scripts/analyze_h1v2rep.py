"""docs/61 T−A' p_hazard replication comparisons (mechanical; no judgment calls).

Inputs (both arms formal-run for this registration; nothing here re-runs an
evaluation):

* ``--ctr-dir``  the C-TR replication eval directory (neval_h1v2rep_ctr):
                 v0.5 checkpoint (results/neural_train_mlp_v5/life.json) +
                 constraint + table_reflex proposals, tau 150, trip-gate 2.0,
                 seed-offset 210000, n 2250, horizon 300;
* ``--a-dir``    the A' replication directory (areflect_p2250): the
                 zero-learning ReflexController on the SAME worlds, merged by
                 scripts/areflect_cross_world_eval.py --merge (100% chain
                 verification + replay hard-gated there);
* ``--out``      where the full report JSON is written
                 (results/h1v2rep_comparisons.json).

Seed plan (docs/61 §2, imported constants never re-derived): offset 210000 +
``SEED_BANDS['p_hazard'].start`` (800) → seeds 210800-213049, n = 2250, each
arm covers each seed exactly once.

Mechanical pre-pairing assertions (any failure exits non-zero and writes
nothing — engineering-failure semantics, docs/32 §3.4 pattern):

1. C-TR protocol: seed_offset 210000, n_per_condition 2250, horizon 300,
   policy constraint, proposal_source table_reflex, memory.tau 150,
   memory.trip_gate 2.0, veto enabled, no world-family / wander-memory /
   semantic-memory / bucket-gate / margin-override / walk-cost overrides,
   model_signature recorded at start AND end, equal, and equal to the
   registered v0.5 signature of the docs/56 formal run (the same checkpoint
   file). Exactly the one registered condition. 2250 episode logs named
   p_hazard_<seed>.jsonl covering the seed plan exactly once, every log
   passing hash-chain verification + replay (100%); per-seed recomputed log
   means equal the summary's mean_steps and recomputed survival equals the
   summary's survived.
2. A' merged summary: arm areflect, preregistration docs/61, target seed
   range [210800, 213049], n 2250, horizon 300, online_learning False,
   geometric_hazard_veto False, all chains verified + all replayed (the merge
   hard gate), per_seed covering the seed plan exactly once; first/last-seed
   episode-log spot replay rebuilt == the per-seed value (pins ascending
   seed order, same pattern as the registered analyze_h1v2.py).

Comparisons (docs/61 §3): per-seed paired differences, diff = first − second
(same seed = same world across arms; positive favors first). Three states on
the 95% CI of the mean diff: pass = CI entirely > 0, confirmed_failure = CI
entirely < 0, indeterminate = CI contains 0.

* primary   — survival steps, C-TR − A' (n = 2250): the ONLY adjudicated
              endpoint of this registration (docs/61 §3).
* secondary — damage rate (per-life damage_events_per_hundred, docs/55
              口径, frozen helpers), C-TR − A'; the mirrored A' − C-TR cell
              is derived exactly (same resample indices ⇒ the negated CI),
              both directions reported as-is (docs/61 §3 两方向如实同报).

paired_bootstrap_ci is imported from scripts.episodic_action_probe
(registered RNG 20261030, 20000 resamples, percentile method) — never
copied. This replication makes NO seven-condition claim (docs/61 §1).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))  # script-mode imports of scripts.*
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# The ONE registered statistical implementation, imported (docs/32 §3.1
# discipline; docs/61 §3 keeps the docs/56 implementation for every cell).
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
# docs/55 damage 口径: the frozen helpers the A' numbers were computed with.
from scripts.episodic_action_engagement_probe import damage_event_count  # noqa: E402
from scripts.episodic_action_probe import damage_events_per_hundred  # noqa: E402
from viability_agi.perturbations import SEED_BANDS  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

CONDITION = "p_hazard"
REGISTERED_OFFSET = 210_000  # docs/61 §2
REGISTERED_N = 2250  # docs/61 §2
REGISTERED_HORIZON = 300
REGISTERED_MEMORY_TAU = 150.0
REGISTERED_TRIP_GATE = 2.0
# v0.5 checkpoint signature as registered by the docs/56 formal run
# (results/h1v2_comparisons.json, assertions.c_tr_signature) — the C-TR arm
# loads the same checkpoint file, so the signature must match.
REGISTERED_V05_SIGNATURE = "90339023be989650be408c2e726c1849b03525b22b0044e91fedf40376503e55"


def expected_seeds() -> list[int]:
    """docs/61 §2 seed plan: offset + the p_hazard registered band start,
    ascending, no repeats."""
    start = REGISTERED_OFFSET + SEED_BANDS[CONDITION].start
    return list(range(start, start + REGISTERED_N))


def three_state(low: float, high: float) -> str:
    if low > 0.0:
        return "pass"
    if high < 0.0:
        return "confirmed_failure"
    return "indeterminate"


# -- loading + assertions -----------------------------------------------------


def per_seed_from_logs(summary_dir: Path, seeds: list[int]) -> dict[int, dict]:
    """Per-seed mechanical recomputation from the episode logs: steps = number
    of step events; survived = last step's payload['observation']['alive']
    (episode.py: survived is the final observation's alive flag); damage
    events and damage_events_per_hundred via the frozen docs/55 helpers on the
    full record list (the exact call pattern of
    scripts/areflect_cross_world_eval.py::run_aprime_life)."""
    lives: dict[int, dict] = {}
    for seed in seeds:
        log_path = summary_dir / f"{CONDITION}_{seed}.jsonl"
        if not log_path.exists():
            lives[seed] = {"error": f"missing log {log_path.name}"}
            continue
        records = []
        with log_path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        steps = 0
        last_alive = None
        for record in records:
            if record.get("event_type") != "step":
                continue
            steps += 1
            last_alive = record["payload"]["observation"]["alive"]
        lives[seed] = {
            "steps": steps,
            "survived": bool(last_alive),
            "damage_events": damage_event_count(records),
            "damage_events_per_hundred": damage_events_per_hundred(records),
        }
    return lives


def assert_ctr(summary_dir: Path) -> tuple[dict, dict[int, dict], dict, list[str]]:
    """Protocol + log assertions for the C-TR replication arm. Returns
    (completion_table, lives, summary, failures)."""
    summary_dir = Path(summary_dir)
    failures: list[str] = []
    summary = json.loads((summary_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = summary.get("protocol", {})

    if protocol.get("seed_offset") != REGISTERED_OFFSET:
        failures.append(
            f"C-TR: seed_offset {protocol.get('seed_offset')!r} != {REGISTERED_OFFSET}"
        )
    if protocol.get("n_per_condition") != REGISTERED_N:
        failures.append(
            f"C-TR: n_per_condition {protocol.get('n_per_condition')!r} != {REGISTERED_N}"
        )
    if protocol.get("horizon") != REGISTERED_HORIZON:
        failures.append(f"C-TR: horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
    if protocol.get("policy") != "constraint":
        failures.append(f"C-TR: policy {protocol.get('policy')!r} != 'constraint'")
    if protocol.get("proposal_source") != "table_reflex":
        failures.append(
            f"C-TR: proposal_source {protocol.get('proposal_source')!r} != 'table_reflex'"
        )
    if protocol.get("veto_enabled") is not True:
        failures.append(f"C-TR: veto_enabled {protocol.get('veto_enabled')!r} is not True")
    memory = protocol.get("memory", {})
    if memory.get("tau") != REGISTERED_MEMORY_TAU:
        failures.append(f"C-TR: memory.tau {memory.get('tau')!r} != {REGISTERED_MEMORY_TAU!r}")
    if memory.get("trip_gate") != REGISTERED_TRIP_GATE:
        failures.append(
            f"C-TR: memory.trip_gate {memory.get('trip_gate')!r} != {REGISTERED_TRIP_GATE!r}"
        )
    for absent_key in (
        "world_family",
        "wander_memory",
        "semantic_memory",
        "bucket_gate_ratio",
        "trip_margin_override",
        "walk_cost_per_unit_override",
    ):
        if absent_key in protocol:
            failures.append(f"C-TR: protocol carries unregistered override {absent_key}")
    if protocol.get("conditions") != [CONDITION]:
        failures.append(
            f"C-TR: protocol conditions {protocol.get('conditions')!r} != ['{CONDITION}']"
        )

    signature_start = summary.get("model_signature")
    signature_end = summary.get("model_signature_end")
    if not signature_start or not signature_end:
        failures.append("C-TR: model_signature must be recorded at start AND end")
    elif signature_start != signature_end:
        failures.append(
            f"C-TR: signature changed during evaluation ({signature_start} -> {signature_end})"
        )
    elif signature_start != REGISTERED_V05_SIGNATURE:
        failures.append(
            f"C-TR: signature {signature_start} != registered docs/56 v0.5 signature "
            f"{REGISTERED_V05_SIGNATURE} (the same checkpoint file)"
        )

    seeds = expected_seeds()
    lives = per_seed_from_logs(summary_dir, seeds)
    bad = [seed for seed, value in lives.items() if "error" in value]
    if bad:
        failures.append(f"C-TR: missing logs for seeds {bad[:5]}{'…' if len(bad) > 5 else ''}")
        return {}, lives, summary, failures

    record = (summary.get("conditions") or [{}])[0]
    steps_list = [lives[seed]["steps"] for seed in seeds]
    mean_full = statistics.fmean(steps_list)
    recomputed_survived = sum(1 for value in lives.values() if value["survived"])
    if record.get("condition") != CONDITION:
        failures.append(f"C-TR: summary condition {record.get('condition')!r} != {CONDITION!r}")
    if round(mean_full, 3) != record.get("mean_steps"):
        failures.append(
            f"C-TR: recomputed mean {round(mean_full, 3)} != summary mean_steps {record.get('mean_steps')!r}"
        )
    if recomputed_survived != record.get("survived"):
        failures.append(
            f"C-TR: recomputed survived {recomputed_survived} != summary {record.get('survived')!r}"
        )
    if record.get("episodes") != REGISTERED_N:
        failures.append(f"C-TR: episodes {record.get('episodes')!r} != {REGISTERED_N}")

    table = {
        "mean_full_precision": mean_full,
        "median_full_precision": float(statistics.median(steps_list)),
        "sd_full_precision": statistics.stdev(steps_list) if len(steps_list) > 1 else 0.0,
        "min": min(steps_list),
        "max": max(steps_list),
        "survived": recomputed_survived,
        "survived_summary": record.get("survived"),
        "mean_damage_events_per_hundred": statistics.fmean(
            lives[seed]["damage_events_per_hundred"] for seed in seeds
        ),
        "median_damage_events_per_hundred": statistics.median(
            [lives[seed]["damage_events_per_hundred"] for seed in seeds]
        ),
        "lives_with_damage": sum(
            1 for seed in seeds if lives[seed]["damage_events"] > 0
        ),
    }
    return table, lives, summary, failures


def replay_ctr_logs(summary_dir: Path) -> tuple[dict, list[str]]:
    """Every C-TR episode log passes hash-chain verification + replay (100%)."""
    failures: list[str] = []
    logs = sorted(Path(summary_dir).glob("*.jsonl"))
    report = {"log_count": len(logs), "chain_ok": 0, "replayed_ok": 0, "failures": []}
    for log_path in logs:
        log_report = replay(log_path)
        chain_ok = bool(log_report["chain_verified"])
        replayed = bool(log_report["replayed"])
        report["chain_ok"] += int(chain_ok)
        report["replayed_ok"] += int(replayed)
        if not (chain_ok and replayed):
            detail = {"log": log_path.name, "chain_verified": chain_ok, "replayed": replayed}
            if log_report.get("mismatches"):
                detail["mismatches"] = log_report["mismatches"][:3]
            report["failures"].append(detail)
            failures.append(f"C-TR: log {log_path.name} failed chain/replay")
    report["all_pass"] = not report["failures"]
    if len(logs) != REGISTERED_N:
        failures.append(f"C-TR: expected {REGISTERED_N} episode logs, found {len(logs)}")
    return report, failures


def load_a_prime(summary_path: Path) -> tuple[dict, dict[int, dict], dict, list[str]]:
    """The merged A' replication summary: protocol + per-seed coverage
    assertions. Returns (completion_table, lives, protocol, failures)."""
    failures: list[str] = []
    data = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    protocol = data.get("protocol", {})
    per_seed = data.get("per_seed", [])
    summary = data.get("summary", {})

    if protocol.get("arm") != "areflect":
        failures.append(f"A': arm {protocol.get('arm')!r} != 'areflect'")
    if "docs/61" not in str(protocol.get("preregistration", "")):
        failures.append(
            f"A': preregistration {protocol.get('preregistration')!r} is not a docs/61 registration"
        )
    if protocol.get("target_seed_range") != [expected_seeds()[0], expected_seeds()[-1]]:
        failures.append(
            f"A': target_seed_range {protocol.get('target_seed_range')!r} != "
            f"[{expected_seeds()[0]}, {expected_seeds()[-1]}]"
        )
    if protocol.get("seeds") != REGISTERED_N or protocol.get("episodes") != REGISTERED_N:
        failures.append(
            f"A': seeds/episodes {protocol.get('seeds')!r}/{protocol.get('episodes')!r} != {REGISTERED_N}"
        )
    if protocol.get("horizon") != REGISTERED_HORIZON:
        failures.append(f"A': horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
    if protocol.get("online_learning") is not False:
        failures.append(f"A': online_learning {protocol.get('online_learning')!r} is not False")
    if protocol.get("geometric_hazard_veto") is not False:
        failures.append(
            f"A': geometric_hazard_veto {protocol.get('geometric_hazard_veto')!r} is not False"
        )
    if protocol.get("world_construction") != (
        "ViabilityEnv(perturbed_world('p_hazard', target_seed)) -- verbatim mirror of "
        "scripts/episodic_cross_world_v4_ablation.py::run_life_ablated target call"
    ):
        failures.append("A': world_construction is not the registered mirror construction")
    if summary.get("all_episode_chains_verified") is not True:
        failures.append("A': summary all_episode_chains_verified is not True (merge gate)")
    if summary.get("all_replayed") is not True:
        failures.append("A': summary all_replayed is not True (merge gate)")

    lives: dict[int, dict] = {}
    duplicates: list[int] = []
    for entry in per_seed:
        seed = int(entry["seed"])
        if seed in lives:
            duplicates.append(seed)
        lives[seed] = {
            "steps": int(entry["steps"]),
            "survived": bool(entry["survived"]),
            "damage_events": int(entry["damage_events"]),
            "damage_events_per_hundred": float(entry["damage_events_per_hundred"]),
        }
    if duplicates:
        failures.append(f"A': duplicate per-seed records {sorted(duplicates)[:5]}")
    seeds = expected_seeds()
    missing = [seed for seed in seeds if seed not in lives]
    extra = sorted(set(lives) - set(seeds))
    if missing:
        failures.append(f"A': missing seeds {missing[:5]}{'…' if len(missing) > 5 else ''}")
    if extra:
        failures.append(f"A': unexpected seeds {extra[:5]}")
    if failures and (missing or extra or duplicates):
        return {}, lives, protocol, failures

    steps_list = [lives[seed]["steps"] for seed in seeds]
    table = {
        "mean_full_precision": statistics.fmean(steps_list),
        "median_full_precision": float(statistics.median(steps_list)),
        "sd_full_precision": statistics.stdev(steps_list) if len(steps_list) > 1 else 0.0,
        "min": min(steps_list),
        "max": max(steps_list),
        "survived": sum(1 for seed in seeds if lives[seed]["survived"]),
        "survived_summary": summary.get("survived"),
        "mean_damage_events_per_hundred": statistics.fmean(
            lives[seed]["damage_events_per_hundred"] for seed in seeds
        ),
        "median_damage_events_per_hundred": statistics.median(
            [lives[seed]["damage_events_per_hundred"] for seed in seeds]
        ),
        "lives_with_damage": sum(1 for seed in seeds if lives[seed]["damage_events"] > 0),
    }
    if round(table["mean_full_precision"], 9) != round(float(summary.get("mean_steps")), 9):
        failures.append("A': per-seed mean disagrees with the merged summary mean")
    if table["survived"] != summary.get("survived"):
        failures.append("A': per-seed survived disagrees with the merged summary survived")
    return table, lives, protocol, failures


def spot_replay_a_prime(out_dir: Path, lives: dict[int, dict]) -> tuple[dict, list[str]]:
    """First/last-seed A' episode-log spot replay: the rebuilt steps must equal
    the per-seed value — pins the ascending-seed order the pairing relies on
    (same pattern as the registered analyze_h1v2.py)."""
    failures: list[str] = []
    seeds = expected_seeds()
    spots: dict[str, dict] = {}
    for label, seed in (("first", seeds[0]), ("last", seeds[-1])):
        if seed not in lives:
            failures.append(f"A' spot replay: no per-seed record for seed {seed}")
            spots[label] = {"seed": seed, "present": False}
            continue
        log_path = Path(out_dir) / f"target-{seed}.jsonl"
        if not log_path.exists():
            failures.append(f"A' spot replay: missing log {log_path}")
            spots[label] = {"seed": seed, "present": False}
            continue
        log_report = replay(log_path)
        rebuilt = int(log_report["steps"])
        expected = int(lives[seed]["steps"])
        ok = bool(
            log_report["chain_verified"] and log_report["replayed"] and rebuilt == expected
        )
        spots[label] = {"seed": seed, "rebuilt_steps": rebuilt, "record_value": expected, "ok": ok}
        if not ok:
            failures.append(
                f"A' spot replay {label} seed {seed}: rebuilt {rebuilt} != record {expected}"
            )
    return spots, failures


# -- paired statistics (imported implementation only) -------------------------


def paired_cell(first: dict[int, dict], second: dict[int, dict], seeds: list[int], field: str) -> dict:
    """One paired endpoint (first − second per seed) with the registered CI."""
    missing = [seed for seed in seeds if seed not in first or seed not in second]
    if missing:
        return {"error": f"missing paired lives for seeds {missing[:5]}{'…' if len(missing) > 5 else ''}"}
    diffs = [float(first[seed][field] - second[seed][field]) for seed in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "endpoint": field,
        "n_pairs": len(diffs),
        "mean_diff": statistics.fmean(diffs),
        "sd_diff": statistics.stdev(diffs) if len(diffs) > 1 else 0.0,
        "ci95_low": low,
        "ci95_high": high,
        "three_state": three_state(low, high),
        "three_state_label": {
            "pass": "通过",
            "confirmed_failure": "确证失败",
            "indeterminate": "不可判定",
        }[three_state(low, high)],
        "mean_first": statistics.fmean([float(first[s][field]) for s in seeds]),
        "mean_second": statistics.fmean([float(second[s][field]) for s in seeds]),
    }


def mirrored_cell(cell: dict) -> dict:
    """The exact reverse-direction cell (second − first): the same resample
    indices applied to the negated diffs give the negated percentile CI, so
    the mirror is derived, not re-sampled."""
    if "error" in cell:
        return {"error": cell["error"]}
    low, high = -cell["ci95_high"], -cell["ci95_low"]
    return {
        "endpoint": cell["endpoint"],
        "n_pairs": cell["n_pairs"],
        "mean_diff": -cell["mean_diff"],
        "sd_diff": cell["sd_diff"],
        "ci95_low": low,
        "ci95_high": high,
        "three_state": three_state(low, high),
        "three_state_label": {
            "pass": "通过",
            "confirmed_failure": "确证失败",
            "indeterminate": "不可判定",
        }[three_state(low, high)],
        "mean_first": cell["mean_second"],
        "mean_second": cell["mean_first"],
        "derived": "exact mirror of the C-TR − A' cell (same registered resample indices)",
    }


def seed_coverage(lives: dict[int, dict], label: str) -> dict:
    seeds = expected_seeds()
    present = [seed for seed in seeds if seed in lives and "error" not in lives[seed]]
    extra = sorted(set(lives) - set(seeds))
    return {
        "arm": label,
        "expected_n": REGISTERED_N,
        "found": len(present),
        "unique_found": len(set(present)),
        "expected_range": [seeds[0], seeds[-1]],
        "missing": [seed for seed in seeds if seed not in present][:10],
        "extra": extra[:10],
        "exact_coverage": len(present) == REGISTERED_N
        and len(set(present)) == REGISTERED_N
        and not extra,
    }


# -- main ---------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ctr-dir", required=True)
    parser.add_argument("--a-dir", required=True, help="areflect_p2250 directory (merged)")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    seeds = expected_seeds()
    report: dict = {
        "what": (
            "docs/61 T−A' p_hazard independent replication: C-TR (v0.5 checkpoint, "
            "table_reflex, tau 150, gate 2.0, offset 210000) vs A' (zero-learning "
            "ReflexController, same worlds), per-seed paired differences recomputed "
            "from the episode logs / merged per-seed records"
        ),
        "date": time.strftime("%Y-%m-%d"),
        "registration": "docs/61_H1v2超越七条件正式复现预注册.md (修订版, 已登记)",
        "diff_convention": (
            "every 'X_vs_Y' cell is the per-seed paired diff X − Y (same seed = same "
            "world across arms); positive favors X. three_state on the 95% CI of the "
            "mean diff: pass = CI entirely > 0, confirmed_failure = CI entirely < 0, "
            "indeterminate = CI contains 0. paired_bootstrap_ci imported from "
            "scripts.episodic_action_probe (registered RNG 20261030, 20000 resamples, "
            "percentile) — never copied"
        ),
        "seed_mapping": (
            "docs/61 §2: offset 210000 + SEED_BANDS['p_hazard'].start (800) -> seeds "
            "210800-213049, n 2250, each arm exactly once — no overlap with any "
            "consumed/registered segment or the future seven-condition offset 200000"
        ),
        "scope_note": (
            "docs/61 §1/§4: single-condition replication only — pass registers 'T "
            "relative to A' survival benefit replicates on new seeds', NEVER an "
            "H1-v2 seven-condition claim; indeterminate is not no-difference and "
            "not parity (docs/56 §6 口径)"
        ),
        "assertions": {},
        "seed_coverage": {},
        "c_tr_completion": {},
        "a_prime_completion": {},
        "comparisons": {},
    }

    failures: list[str] = []

    # 1. C-TR replication arm -------------------------------------------------
    print("== C-TR protocol assertion ==", flush=True)
    ctr_table, ctr_lives, ctr_summary, arm_failures = assert_ctr(Path(args.ctr_dir))
    failures.extend(arm_failures)
    for failure in arm_failures:
        print(f"  FAIL {failure}", flush=True)

    print("== C-TR per-episode chain verification + replay (2250 logs) ==", flush=True)
    chain_report, chain_failures = replay_ctr_logs(Path(args.ctr_dir))
    print(
        f"  logs={chain_report['log_count']} chain_ok={chain_report['chain_ok']} "
        f"replayed_ok={chain_report['replayed_ok']} all_pass={chain_report['all_pass']}",
        flush=True,
    )
    failures.extend(chain_failures)

    # 2. A' replication arm ----------------------------------------------------
    print("== A' merged-summary assertion ==", flush=True)
    a_table, a_lives, a_protocol, a_failures = load_a_prime(Path(args.a_dir) / "summary.json")
    failures.extend(a_failures)
    for failure in a_failures:
        print(f"  FAIL {failure}", flush=True)
    print("== A' first/last-seed spot replay ==", flush=True)
    spot_report, spot_failures = spot_replay_a_prime(Path(args.a_dir), a_lives)
    failures.extend(spot_failures)
    print(f"  {json.dumps(spot_report, ensure_ascii=False)}", flush=True)

    report["assertions"] = {
        "c_tr_protocol": {
            "seed_offset": ctr_summary.get("protocol", {}).get("seed_offset"),
            "n_per_condition": ctr_summary.get("protocol", {}).get("n_per_condition"),
            "horizon": ctr_summary.get("protocol", {}).get("horizon"),
            "policy": ctr_summary.get("protocol", {}).get("policy"),
            "proposal_source": ctr_summary.get("protocol", {}).get("proposal_source"),
            "memory": ctr_summary.get("protocol", {}).get("memory"),
            "veto_enabled": ctr_summary.get("protocol", {}).get("veto_enabled"),
            "checkpoint": ctr_summary.get("protocol", {}).get("checkpoint"),
            "model_signature": ctr_summary.get("model_signature"),
            "model_signature_end": ctr_summary.get("model_signature_end"),
            "registered_v05_signature": REGISTERED_V05_SIGNATURE,
        },
        "c_tr_logs": chain_report,
        "a_prime_protocol": {
            key: a_protocol.get(key)
            for key in (
                "arm",
                "preregistration",
                "condition",
                "world_construction",
                "controller_construction",
                "target_seed_start",
                "target_seed_range",
                "seeds",
                "horizon",
                "episodes",
                "online_learning",
                "geometric_hazard_veto",
                "agents_sha256",
            )
        },
        "a_prime_spot_replay": spot_report,
    }
    report["seed_coverage"] = {
        "c_tr": seed_coverage(ctr_lives, "c_tr"),
        "a_prime": seed_coverage(a_lives, "a_prime"),
    }
    report["c_tr_completion"] = ctr_table
    report["a_prime_completion"] = a_table

    if failures:
        print(
            "\nPRE-PAIRING ASSERTIONS FAILED — nothing is written (docs/32 §3.4 pattern):",
            flush=True,
        )
        for failure in failures:
            print(f"  - {failure}", flush=True)
        return 1

    # 3. paired comparisons (all numbers collected before any state) ----------
    print("== paired comparisons (n=2250, registered bootstrap) ==", flush=True)
    primary = paired_cell(ctr_lives, a_lives, seeds, "steps")
    report["comparisons"]["primary_ctr_vs_a_prime_steps"] = primary
    secondary = paired_cell(ctr_lives, a_lives, seeds, "damage_events_per_hundred")
    report["comparisons"]["secondary_damage_rate"] = {
        "direction_note": (
            "docs/61 §3 次终点: damage-rate paired diff, BOTH directions reported "
            "as-is (docs/55 口径: per-life damage_events_per_hundred via the frozen "
            "helpers); lower damage favors whichever arm sits below zero"
        ),
        "ctr_minus_a_prime": secondary,
        "a_prime_minus_ctr": mirrored_cell(secondary),
    }
    for label, cell in (
        ("primary steps C-TR − A'", primary),
        ("secondary damage C-TR − A'", secondary),
    ):
        if "error" in cell:
            print(f"  {label}: {cell['error']}", flush=True)
        else:
            print(
                f"  {label}: mean_diff={cell['mean_diff']:.6f} sd={cell['sd_diff']:.6f} "
                f"CI95=[{cell['ci95_low']:.6f}, {cell['ci95_high']:.6f}] "
                f"means({cell['mean_first']:.4f} vs {cell['mean_second']:.4f}) "
                f"→ {cell['three_state']}",
                flush=True,
            )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
