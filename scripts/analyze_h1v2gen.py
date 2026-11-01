"""docs/62 H1-v2 seven-condition generalization comparisons (mechanical; no
judgment calls). Mirrors the registered scripts/analyze_h1v2rep.py
(docs/61) per condition; adds the early20 protection quartet (docs/62 §4,
docs/55 two-endpoint口径; window definitions frozen in
scripts/analyze_wander_mem_pilot.py).

Inputs (both arms formal-run for this registration; nothing here re-runs an
evaluation):

* ``--ctr-base``    per condition ``<base>/h1v2gen_ctr_<condition>/``: the
                    C-TR eval directory (neural_eval: v0.5 checkpoint
                    results/neural_train_mlp_v5/life.json + constraint +
                    table_reflex proposals, tau 150, trip-gate 2.0, n 1100,
                    horizon 300, per-condition --seed-offset);
* ``--a-base``      per condition ``<base>/h1v2gen_aprime_<condition>/``: the
                    merged A' directory (areflect_h1v2gen_eval.py --merge,
                    100% chain verification + replay hard-gated there,
                    --mode formal);
* ``--out``         results/h1v2gen_comparisons.json.

Seed plan (docs/62 §2, SEGMENT COLUMN AUTHORITATIVE -- see
results/h1v2gen_seed_check.json): the seven consumed segments are the
registered segment column; the C-TR implementation offsets are
segment_start - SEED_BANDS base, which equals the docs/62 offset column for
six conditions and is 320500 for p_scarcity (the table's offset cell 370000
is a recorded arithmetic slip; the offset-column segment 420000-421099 stays
unconsumed). Expected seeds per condition: seg_start .. seg_start + 1099.

Mechanical pre-pairing assertions per condition (any failure exits non-zero
and writes NOTHING -- docs/32 §3.4 pattern):

1. C-TR: seed_offset == implemented offset, n_per_condition 1100, horizon
   300, policy constraint, proposal_source table_reflex, memory.tau 150,
   memory.trip_gate 2.0, veto enabled, no world-family / wander-memory /
   semantic-memory / bucket-gate / margin-override / walk-cost overrides,
   exactly the one registered condition, model_signature recorded at start
   AND end, equal, equal to the registered v0.5 signature; 1100 episode logs
   named <condition>_<seed>.jsonl covering the seed plan exactly once, every
   log passing hash-chain verification + replay (100%); per-seed recomputed
   steps mean == summary mean_steps and recomputed survived == summary
   survived.
2. A': mode == "formal" (docs/61 §6-2 lesson), arm areflect, preregistration
   docs/62, condition label, target seed range == segment column, n 1100,
   horizon 300, online_learning False, geometric_hazard_veto False, the
   registered world-construction string, all chains verified + all replayed
   (merge gate), per_seed covering the seed plan exactly once, per-seed
   mean/survived agreeing with the merged summary; first/last-seed episode-log
   spot replay rebuilt == per-seed value.

Comparisons (docs/62 §4): per-condition, per-seed paired differences,
diff = C-TR − A' (same seed = same world across arms; positive favors C-TR).
Three states on the 95% CI of the mean diff: pass = CI entirely > 0,
confirmed_failure = CI entirely < 0, indeterminate = CI contains 0.

* primary        — survival steps per condition (n = 1100): the ONLY
                   adjudicated endpoint of the generalization judgment.
* protection     — early20 quartet per condition (forage_success,
                   energy_gained, energy_spent, damage_events): every cell
                   reported C-TR − A' as-is; C-TR confirmed HIGHER
                   damage/energy-spend = trade-off cost reported as such.

paired_bootstrap_ci is imported from scripts.episodic_action_probe
(registered RNG 20261030, 20000 resamples, percentile method) — never copied.
NO cross-condition pooling and NO overall "generalization" verdict is
computed here: the seven per-condition three-states ARE the registered
judgment numbers (docs/62 §4 conjunction rule applies to them verbatim).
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
# discipline; docs/61 keeps the docs/56 implementation for every cell).
from scripts.episodic_action_engagement_probe import damage_event_count  # noqa: E402
from scripts.episodic_action_probe import damage_events_per_hundred  # noqa: E402
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

# docs/62 §2 verbatim segment column (start, end) -- SEGMENT COLUMN
# AUTHORITATIVE; see results/h1v2gen_seed_check.json for the p_scarcity
# offset-column slip adjudication.
SEGMENTS = {
    "clean": (300_000, 301_099),
    "p_resource_layout": (310_500, 311_599),
    "p_dynamics": (320_600, 321_699),
    "p_vision": (330_700, 331_799),
    "p_hazard": (340_800, 341_899),
    "p_body": (350_900, 351_999),
    "p_scarcity": (370_500, 371_599),
}
CONDITIONS = tuple(SEGMENTS)
REGISTERED_N = 1100  # docs/62 §1/§2
REGISTERED_HORIZON = 300
REGISTERED_MEMORY_TAU = 150.0
REGISTERED_TRIP_GATE = 2.0
# Band bases (SEED_BANDS starts; clean anchored at 0) -- the C-TR --seed-offset
# actually passed, recorded per condition.
IMPLEMENTED_OFFSETS = {
    "clean": 300_000,
    "p_resource_layout": 310_000,
    "p_dynamics": 320_000,
    "p_vision": 330_000,
    "p_hazard": 340_000,
    "p_body": 350_000,
    "p_scarcity": 320_500,  # = 370500 - 50000 (adjudication; NOT the slip cell 370000)
}
DOCS62_OFFSET_COLUMN = {
    "clean": 300_000,
    "p_resource_layout": 310_000,
    "p_dynamics": 320_000,
    "p_vision": 330_000,
    "p_hazard": 340_000,
    "p_body": 350_000,
    "p_scarcity": 370_000,  # slip cell, recorded, not used
}
EARLY_WINDOW = 20
# early20 quartet (docs/62 §4). "damage_events" is the WINDOW metric, stored
# under the key ``damage_events_early20`` to stay disjoint from the full-life
# damage_events the docs/55 helpers produce.
EARLY_METRICS = ("forage_success", "energy_gained", "energy_spent", "damage_events")
EARLY_FIELD_KEYS = {
    "forage_success": "forage_success",
    "energy_gained": "energy_gained",
    "energy_spent": "energy_spent",
    "damage_events": "damage_events_early20",
}
# v0.5 checkpoint signature as registered by the docs/56 formal run
# (results/h1v2_comparisons.json assertions.c_tr_signature).
REGISTERED_V05_SIGNATURE = "90339023be989650be408c2e726c1849b03525b22b0044e91fedf40376503e55"


def expected_seeds(condition: str) -> list[int]:
    start = SEGMENTS[condition][0]
    return list(range(start, start + REGISTERED_N))


def a_prime_world_construction(condition: str) -> str:
    return (
        f"ViabilityEnv(make_world(target_seed) if condition == 'clean' else "
        f"perturbed_world('{condition}', target_seed)) -- same construction "
        f"as scripts/neural_eval.py run_condition; A'/C-TR field identity "
        f"asserted in results/h1v2gen_seed_check.json"
    )


def condition_label(condition: str) -> str:
    start = SEGMENTS[condition][0]
    return f"h1v2gen_{condition}_seg{start}-{start + REGISTERED_N - 1}"


def three_state(low: float, high: float) -> str:
    if low > 0.0:
        return "pass"
    if high < 0.0:
        return "confirmed_failure"
    return "indeterminate"


# -- per-life metrics from episode logs ---------------------------------------


def life_metrics_from_records(records: list[dict]) -> dict:
    """Full-life steps/survived (analyze_h1v2rep.py 口径) + the early20 window
    quartet (analyze_wander_mem_pilot.py::life_record, frozen definitions:
    first EARLY_WINDOW step events, truncated at death)."""
    steps = 0
    last_alive = None
    prev_energy = None
    prev_integrity = None
    gained: list[float] = []
    spent = 0.0
    early_damage = 0
    for record in records:
        if record.get("event_type") == "reset":
            obs = record["payload"]["observation"]
            prev_energy = float(obs["energy"])
            prev_integrity = float(obs["integrity"])
            continue
        if record.get("event_type") != "step":
            continue
        steps += 1
        payload = record["payload"]
        obs = payload["observation"]
        energy = float(obs["energy"])
        integrity = float(obs["integrity"])
        last_alive = obs["alive"]
        if steps <= EARLY_WINDOW:
            gained.append(float(payload["info"]["energy_gained"]))
            if prev_energy is not None and energy < prev_energy:
                spent += prev_energy - energy
            if prev_integrity is not None and integrity < prev_integrity:
                early_damage += 1
        prev_energy, prev_integrity = energy, integrity
    return {
        "steps": steps,
        "survived": bool(last_alive),
        "forage_success": sum(1 for g in gained if g > 0.0),
        "energy_gained": statistics.fsum(gained) if gained else 0.0,
        "energy_spent": spent,
        "damage_events_early20": early_damage,
    }


def read_log(path: Path) -> list[dict]:
    records = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


# -- C-TR arm (per condition) --------------------------------------------------


def assert_ctr(condition: str, summary_dir: Path) -> tuple[dict, dict[int, dict], dict, list[str]]:
    """Protocol + per-seed log assertions. Returns (completion_table, lives,
    summary, failures). ``lives`` carries per-seed steps/survived/full-life
    damage (docs/55 helpers) + the early20 quartet."""
    failures: list[str] = []
    summary = json.loads((summary_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = summary.get("protocol", {})

    if protocol.get("seed_offset") != IMPLEMENTED_OFFSETS[condition]:
        failures.append(
            f"{condition} C-TR: seed_offset {protocol.get('seed_offset')!r} != "
            f"{IMPLEMENTED_OFFSETS[condition]!r} (implemented; docs/62 offset cell "
            f"{DOCS62_OFFSET_COLUMN[condition]!r} is the slip cell for p_scarcity)"
        )
    if protocol.get("n_per_condition") != REGISTERED_N:
        failures.append(
            f"{condition} C-TR: n_per_condition {protocol.get('n_per_condition')!r} != {REGISTERED_N}"
        )
    if protocol.get("horizon") != REGISTERED_HORIZON:
        failures.append(f"{condition} C-TR: horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
    if protocol.get("policy") != "constraint":
        failures.append(f"{condition} C-TR: policy {protocol.get('policy')!r} != 'constraint'")
    if protocol.get("proposal_source") != "table_reflex":
        failures.append(
            f"{condition} C-TR: proposal_source {protocol.get('proposal_source')!r} != 'table_reflex'"
        )
    if protocol.get("veto_enabled") is not True:
        failures.append(f"{condition} C-TR: veto_enabled {protocol.get('veto_enabled')!r} is not True")
    memory = protocol.get("memory", {})
    if memory.get("tau") != REGISTERED_MEMORY_TAU:
        failures.append(f"{condition} C-TR: memory.tau {memory.get('tau')!r} != {REGISTERED_MEMORY_TAU!r}")
    if memory.get("trip_gate") != REGISTERED_TRIP_GATE:
        failures.append(
            f"{condition} C-TR: memory.trip_gate {memory.get('trip_gate')!r} != {REGISTERED_TRIP_GATE!r}"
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
            failures.append(f"{condition} C-TR: protocol carries unregistered override {absent_key}")
    if protocol.get("conditions") != [condition]:
        failures.append(
            f"{condition} C-TR: protocol conditions {protocol.get('conditions')!r} != ['{condition}']"
        )

    signature_start = summary.get("model_signature")
    signature_end = summary.get("model_signature_end")
    if not signature_start or not signature_end:
        failures.append(f"{condition} C-TR: model_signature must be recorded at start AND end")
    elif signature_start != signature_end:
        failures.append(
            f"{condition} C-TR: signature changed during evaluation "
            f"({signature_start} -> {signature_end})"
        )
    elif signature_start != REGISTERED_V05_SIGNATURE:
        failures.append(
            f"{condition} C-TR: signature {signature_start} != registered docs/56 "
            f"v0.5 signature {REGISTERED_V05_SIGNATURE}"
        )

    seeds = expected_seeds(condition)
    lives: dict[int, dict] = {}
    for seed in seeds:
        log_path = summary_dir / f"{condition}_{seed}.jsonl"
        if not log_path.exists():
            lives[seed] = {"error": f"missing log {log_path.name}"}
            continue
        records = read_log(log_path)
        metrics = life_metrics_from_records(records)
        metrics["damage_events"] = damage_event_count(records)
        metrics["damage_events_per_hundred"] = damage_events_per_hundred(records)
        lives[seed] = metrics
    bad = [seed for seed, value in lives.items() if "error" in value]
    if bad:
        failures.append(
            f"{condition} C-TR: missing logs for seeds {bad[:5]}{'…' if len(bad) > 5 else ''}"
        )
        return {}, lives, summary, failures

    record = (summary.get("conditions") or [{}])[0]
    steps_list = [lives[seed]["steps"] for seed in seeds]
    mean_full = statistics.fmean(steps_list)
    recomputed_survived = sum(1 for value in lives.values() if value["survived"])
    if record.get("condition") != condition:
        failures.append(f"{condition} C-TR: summary condition {record.get('condition')!r} != {condition!r}")
    if round(mean_full, 3) != record.get("mean_steps"):
        failures.append(
            f"{condition} C-TR: recomputed mean {round(mean_full, 3)} != summary "
            f"mean_steps {record.get('mean_steps')!r}"
        )
    if recomputed_survived != record.get("survived"):
        failures.append(
            f"{condition} C-TR: recomputed survived {recomputed_survived} != summary "
            f"{record.get('survived')!r}"
        )
    if record.get("episodes") != REGISTERED_N:
        failures.append(f"{condition} C-TR: episodes {record.get('episodes')!r} != {REGISTERED_N}")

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
        "lives_with_damage": sum(1 for seed in seeds if lives[seed]["damage_events"] > 0),
    }
    return table, lives, summary, failures


def replay_ctr_logs(condition: str, summary_dir: Path) -> tuple[dict, list[str]]:
    failures: list[str] = []
    seeds = expected_seeds(condition)
    report = {"log_count": len(seeds), "chain_ok": 0, "replayed_ok": 0, "failures": []}
    for seed in seeds:
        log_path = summary_dir / f"{condition}_{seed}.jsonl"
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
            failures.append(f"{condition} C-TR: log {log_path.name} failed chain/replay")
    report["all_pass"] = not report["failures"]
    return report, failures


# -- A' arm (per condition) ----------------------------------------------------


def load_a_prime(condition: str, a_dir: Path) -> tuple[dict, dict[int, dict], dict, list[str]]:
    failures: list[str] = []
    data = json.loads((a_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = data.get("protocol", {})
    per_seed = data.get("per_seed", [])
    summary = data.get("summary", {})
    seeds = expected_seeds(condition)

    if protocol.get("mode") != "formal":
        failures.append(
            f"{condition} A': protocol mode {protocol.get('mode')!r} != 'formal' "
            f"(docs/61 §6-2 lesson)"
        )
    if protocol.get("arm") != "areflect":
        failures.append(f"{condition} A': arm {protocol.get('arm')!r} != 'areflect'")
    if "docs/62" not in str(protocol.get("preregistration", "")):
        failures.append(
            f"{condition} A': preregistration {protocol.get('preregistration')!r} is "
            f"not a docs/62 registration"
        )
    if protocol.get("condition") != condition_label(condition):
        failures.append(
            f"{condition} A': condition label {protocol.get('condition')!r} != "
            f"{condition_label(condition)!r}"
        )
    if protocol.get("eval_condition") != condition:
        failures.append(
            f"{condition} A': eval_condition {protocol.get('eval_condition')!r} != {condition!r}"
        )
    if protocol.get("world_construction") != a_prime_world_construction(condition):
        failures.append(f"{condition} A': world_construction is not the registered mirror string")
    if protocol.get("target_seed_range") != [seeds[0], seeds[-1]]:
        failures.append(
            f"{condition} A': target_seed_range {protocol.get('target_seed_range')!r} != "
            f"[{seeds[0]}, {seeds[-1]}]"
        )
    if protocol.get("seeds") != REGISTERED_N or protocol.get("episodes") != REGISTERED_N:
        failures.append(
            f"{condition} A': seeds/episodes {protocol.get('seeds')!r}/{protocol.get('episodes')!r} "
            f"!= {REGISTERED_N}"
        )
    if protocol.get("horizon") != REGISTERED_HORIZON:
        failures.append(f"{condition} A': horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
    if protocol.get("online_learning") is not False:
        failures.append(f"{condition} A': online_learning {protocol.get('online_learning')!r} is not False")
    if protocol.get("geometric_hazard_veto") is not False:
        failures.append(
            f"{condition} A': geometric_hazard_veto {protocol.get('geometric_hazard_veto')!r} is not False"
        )
    if summary.get("all_episode_chains_verified") is not True:
        failures.append(f"{condition} A': summary all_episode_chains_verified is not True (merge gate)")
    if summary.get("all_replayed") is not True:
        failures.append(f"{condition} A': summary all_replayed is not True (merge gate)")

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
        failures.append(f"{condition} A': duplicate per-seed records {sorted(duplicates)[:5]}")
    missing = [seed for seed in seeds if seed not in lives]
    extra = sorted(set(lives) - set(seeds))
    if missing:
        failures.append(f"{condition} A': missing seeds {missing[:5]}{'…' if len(missing) > 5 else ''}")
    if extra:
        failures.append(f"{condition} A': unexpected seeds {extra[:5]}")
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
        failures.append(f"{condition} A': per-seed mean disagrees with the merged summary mean")
    if table["survived"] != summary.get("survived"):
        failures.append(f"{condition} A': per-seed survived disagrees with the merged summary survived")
    return table, lives, protocol, failures


def spot_replay_a_prime(condition: str, a_dir: Path, lives: dict[int, dict]) -> tuple[dict, list[str]]:
    failures: list[str] = []
    seeds = expected_seeds(condition)
    spots: dict[str, dict] = {}
    for label, seed in (("first", seeds[0]), ("last", seeds[-1])):
        if seed not in lives:
            failures.append(f"{condition} A' spot replay: no per-seed record for seed {seed}")
            spots[label] = {"seed": seed, "present": False}
            continue
        log_path = Path(a_dir) / f"target-{seed}.jsonl"
        if not log_path.exists():
            failures.append(f"{condition} A' spot replay: missing log {log_path}")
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
                f"{condition} A' spot replay {label} seed {seed}: rebuilt {rebuilt} != record {expected}"
            )
    return spots, failures


def a_prime_early20(condition: str, a_dir: Path) -> dict[int, dict]:
    """A' early20 quartet from the episode logs (the merged per_seed lacks
    window metrics)."""
    lives: dict[int, dict] = {}
    for seed in expected_seeds(condition):
        records = read_log(Path(a_dir) / f"target-{seed}.jsonl")
        lives[seed] = life_metrics_from_records(records)
    return lives


# -- paired statistics (imported implementation only) --------------------------


def paired_cell(
    first: dict[int, dict],
    second: dict[int, dict],
    seeds: list[int],
    field: str,
    first_key: str | None = None,
    second_key: str | None = None,
) -> dict:
    missing = [seed for seed in seeds if seed not in first or seed not in second]
    if missing:
        return {"error": f"missing paired lives for seeds {missing[:5]}"}
    key_first = first_key or field
    key_second = second_key or field
    diffs = [float(first[seed][key_first] - second[seed][key_second]) for seed in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "endpoint": field,
        "n_pairs": len(diffs),
        "mean_diff": statistics.fmean(diffs),
        "sd_diff": statistics.stdev(diffs) if len(diffs) > 1 else 0.0,
        "ci95_low": low,
        "ci95_high": high,
        "three_state": three_state(low, high),
        "mean_first": statistics.fmean([float(first[s][key_first]) for s in seeds]),
        "mean_second": statistics.fmean([float(second[s][key_second]) for s in seeds]),
    }


def seed_coverage(lives: dict[int, dict], condition: str, label: str) -> dict:
    seeds = expected_seeds(condition)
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
        "exact_coverage": len(present) == REGISTERED_N and not extra,
    }


# -- main ----------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ctr-base", default="results", help="prefix; per condition <prefix>/h1v2gen_ctr_<condition>")
    parser.add_argument("--a-base", default="results", help="prefix; per condition <prefix>/h1v2gen_aprime_<condition>")
    parser.add_argument("--out", default="results/h1v2gen_comparisons.json")
    args = parser.parse_args()

    report: dict = {
        "what": (
            "docs/62 H1-v2 seven-condition generalization: C-TR (v0.5 checkpoint, "
            "table_reflex, tau 150, gate 2.0, per-condition implemented offsets) "
            "vs A' (zero-learning ReflexController, same worlds), per-seed paired "
            "differences recomputed from the episode logs / merged per-seed "
            "records, n=1100 pairs per condition"
        ),
        "date": time.strftime("%Y-%m-%d"),
        "registration": "docs/62_H1v2超越七条件推广预注册.md (已登记)",
        "diff_convention": (
            "every cell is the per-seed paired diff C-TR − A' (same seed = same "
            "world across arms); positive favors C-TR. three_state on the 95% CI "
            "of the mean diff: pass = CI entirely > 0, confirmed_failure = CI "
            "entirely < 0, indeterminate = CI contains 0. paired_bootstrap_ci "
            "imported from scripts.episodic_action_probe (registered RNG 20261030, "
            "20000 resamples, percentile) — never copied"
        ),
        "seed_mapping": (
            "docs/62 §2 SEGMENT COLUMN AUTHORITATIVE (see "
            "results/h1v2gen_seed_check.json): consumed segments = the registered "
            "segment column; C-TR implementation offsets = segment_start − "
            "SEED_BANDS base, equal to the docs/62 offset column for six "
            "conditions and 320500 for p_scarcity (the table's 370000 cell is a "
            "recorded arithmetic slip; the offset-column segment 420000-421099 "
            "stays unconsumed)"
        ),
        "scope_note": (
            "docs/62 §4: the seven per-condition three-states ARE the registered "
            "judgment numbers (all seven pass = 超越推广成立; any confirmed_failure "
            "negates that condition; mixed = partial). No pooling, no overall "
            "verdict computed here; indeterminate ≠ no-difference ≠ parity "
            "(docs/56 §6 口径); 不外推 AGI"
        ),
        "early20_definitions": {
            "window": "first 20 step events of each life, truncated when the life died earlier",
            "forage_success": "count of window steps with a realized energy gain (info.energy_gained > 0; the frozen analyze_wander_mem_pilot.py implementation counts gains, not consumptions)",
            "energy_gained": "math.fsum of info.energy_gained over the window",
            "energy_spent": "sum(max(0, E[t-1] - E[t])) from the reset state through the window's last step (realized passive + move costs)",
            "damage_events": "count of window steps whose observation.integrity is below the previous step's (stored per-seed under damage_events_early20, disjoint from full-life damage_events)",
            "directions": "every cell reported C-TR − A' as-is; C-TR confirmed higher damage/energy-spend = trade-off cost reported as such (docs/55 两终点口径)",
        },
        "assertions": {},
        "seed_coverage": {},
        "c_tr_completion": {},
        "a_prime_completion": {},
        "comparisons": {},
    }
    failures: list[str] = []
    ctr_lives_all: dict[str, dict[int, dict]] = {}

    for condition in CONDITIONS:
        print(f"== [{condition}] C-TR protocol assertion ==", flush=True)
        ctr_dir = Path(args.ctr_base) / f"h1v2gen_ctr_{condition}"
        ctr_table, ctr_lives, ctr_summary, arm_failures = assert_ctr(condition, ctr_dir)
        failures.extend(arm_failures)
        for failure in arm_failures:
            print(f"  FAIL {failure}", flush=True)
        ctr_lives_all[condition] = ctr_lives

        print(f"== [{condition}] C-TR per-episode chain verification + replay (1100 logs) ==", flush=True)
        chain_report, chain_failures = replay_ctr_logs(condition, ctr_dir)
        print(
            f"  logs={chain_report['log_count']} chain_ok={chain_report['chain_ok']} "
            f"replayed_ok={chain_report['replayed_ok']} all_pass={chain_report['all_pass']}",
            flush=True,
        )
        failures.extend(chain_failures)

        print(f"== [{condition}] A' merged-summary assertion ==", flush=True)
        a_dir = Path(args.a_base) / f"h1v2gen_aprime_{condition}"
        a_table, a_lives, a_protocol, a_failures = load_a_prime(condition, a_dir)
        failures.extend(a_failures)
        for failure in a_failures:
            print(f"  FAIL {failure}", flush=True)
        print(f"== [{condition}] A' first/last-seed spot replay ==", flush=True)
        spot_report, spot_failures = spot_replay_a_prime(condition, a_dir, a_lives)
        failures.extend(spot_failures)
        print(f"  {json.dumps(spot_report)}", flush=True)

        report["assertions"][condition] = {
            "segment": list(SEGMENTS[condition]),
            "implemented_offset": IMPLEMENTED_OFFSETS[condition],
            "docs62_offset_column": DOCS62_OFFSET_COLUMN[condition],
            "c_tr_protocol": {
                key: ctr_summary.get("protocol", {}).get(key)
                for key in (
                    "seed_offset",
                    "n_per_condition",
                    "horizon",
                    "policy",
                    "proposal_source",
                    "memory",
                    "veto_enabled",
                    "checkpoint",
                    "conditions",
                )
            },
            "c_tr_signature": {
                "start": ctr_summary.get("model_signature"),
                "end": ctr_summary.get("model_signature_end"),
                "registered_v05": REGISTERED_V05_SIGNATURE,
            },
            "c_tr_logs": chain_report,
            "a_prime_protocol": {
                key: a_protocol.get(key)
                for key in (
                    "mode",
                    "arm",
                    "preregistration",
                    "condition",
                    "world_construction",
                    "target_seed_range",
                    "seeds",
                    "episodes",
                    "horizon",
                    "online_learning",
                    "geometric_hazard_veto",
                    "agents_sha256",
                    "paired_against",
                )
            },
            "a_prime_spot_replay": spot_report,
        }
        report["c_tr_completion"][condition] = ctr_table
        report["a_prime_completion"][condition] = a_table
        report["seed_coverage"][condition] = {
            "c_tr": seed_coverage(ctr_lives, condition, "c_tr"),
            "a_prime": seed_coverage(a_lives, condition, "a_prime"),
        }
        report["comparisons"][condition] = {"pending": True}

    if failures:
        print(
            "\nPRE-PAIRING ASSERTIONS FAILED — nothing is written (docs/32 §3.4 pattern):",
            flush=True,
        )
        for failure in failures:
            print(f"  - {failure}", flush=True)
        return 1

    # paired comparisons per condition (lives cached from the assertion pass;
    # A' early20 metrics read from the episode logs once here)
    for condition in CONDITIONS:
        print(f"== [{condition}] paired comparisons (n=1100, registered bootstrap) ==", flush=True)
        seeds = expected_seeds(condition)
        ctr_lives = ctr_lives_all[condition]
        a_dir = Path(args.a_base) / f"h1v2gen_aprime_{condition}"
        a_lives = a_prime_early20(condition, a_dir)
        # merge the full-life fields from the merged per_seed onto the same lives
        a_summary = json.loads((a_dir / "summary.json").read_text(encoding="utf-8"))
        for entry in a_summary["per_seed"]:
            a_lives[int(entry["seed"])]["damage_events"] = int(entry["damage_events"])
            a_lives[int(entry["seed"])]["damage_events_per_hundred"] = float(
                entry["damage_events_per_hundred"]
            )

        cells: dict = {}
        primary = paired_cell(ctr_lives, a_lives, seeds, "steps")
        cells["primary_ctr_minus_a_prime_steps"] = primary
        for metric in EARLY_METRICS:
            cells[f"early20_{metric}_ctr_minus_a_prime"] = paired_cell(
                ctr_lives,
                a_lives,
                seeds,
                metric,
                first_key=EARLY_FIELD_KEYS[metric],
                second_key=EARLY_FIELD_KEYS[metric],
            )
        report["comparisons"][condition] = cells
        print(
            f"  primary steps: mean_diff={primary['mean_diff']:.4f} sd={primary['sd_diff']:.4f} "
            f"CI95=[{primary['ci95_low']:.4f}, {primary['ci95_high']:.4f}] "
            f"means({primary['mean_first']:.3f} vs {primary['mean_second']:.3f}) "
            f"→ {primary['three_state']}",
            flush=True,
        )
        for metric in EARLY_METRICS:
            cell = cells[f"early20_{metric}_ctr_minus_a_prime"]
            print(
                f"  early20 {metric}: mean_diff={cell['mean_diff']:.4f} "
                f"CI95=[{cell['ci95_low']:.4f}, {cell['ci95_high']:.4f}] → {cell['three_state']}",
                flush=True,
            )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
