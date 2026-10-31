"""docs/56 H1-v2 formal-evaluation comparisons (mechanical; no judgment calls).

Inputs (all registered or formal-run; nothing here re-runs an evaluation):

* ``--ctr-dir``      the C-TR formal eval directory (neval_h1v2_ctr):
                     v0.5 checkpoint + constraint + table_reflex proposals,
                     tau 150, trip-gate 2.0, registered band (seed-offset 0);
* ``--a-frozen``     the frozen A' summary
                     (results/phase1_perturbations_v2_frozen/summary.json);
                     the per-life A' numbers are
                     ``raw[<condition>]['reflex']['steps']`` — A' is cited,
                     never re-run (docs/32 §2.4, docs/56 §1);
* ``--a-logs``       the frozen A' episode-log root for the first/last-seed
                     spot replay that pins the ascending-seed-order assumption
                     (same assertion as the registered analyze_h1_retest.py);
* ``--b1-dir``       reused B1 ensemble eval (neval_h1retest_B1, docs/32 §1.3-2);
* ``--liquid-dir``   reused liquid-v0.5 eval (neval_h1retest_liquid);
* ``--c-neural-dir`` reused C-neural-reflex eval (neval_h1retest_C) — the arm
                     that isolates the fast-layer calibration gain;
* ``--out``          where the full report JSON is written
                     (results/h1v2_comparisons.json).

Mechanical pre-pairing assertions (any failure exits non-zero and writes
nothing — engineering-failure semantics, docs/32 §3.4 pattern):

1. C-TR protocol: seed_offset 0, n 80, horizon 300, policy constraint,
   proposal_source table_reflex, memory.tau 150, memory.trip_gate 2.0,
   model_signature recorded at start AND end and equal, and equal to the
   C-neural arm's signature (both arms load the same checkpoint file);
   seven conditions × 80 episode logs, every log passing hash-chain
   verification + replay (100%); per-condition recomputed log means equal
   the summary's mean_steps and recomputed survival (last step's
   observation.alive) equals the summary's survived.
2. A' cited numbers: length 80 per condition; full-precision means within
   ±0.05 of the docs/19 A' column (constants imported from
   scripts.analyze_h1_retest — never re-typed); first/last-seed reflex-log
   spot replay rebuilt == the list value at that position; the frozen
   summary's protocol.seed_bands equal
   viability_agi.perturbations.SEED_BANDS — this is the pairing's seed
   mapping (clean = 0-79, six families = the registered bands), taken
   verbatim from analyze_h1_retest.py's logic.
3. Reused arms (B1 / liquid / C-neural): seed_offset 0, n 80, horizon 300,
   policy constraint or b1 (diagnostic modes never enter conclusions,
   docs/32 §6-5), signature start==end, seven conditions, recomputed log
   means == summary means, recomputed survival == summary survived.

Comparisons (docs/56 §3): per-seed paired differences, diff = first − second
(same seed = same world across arms; positive favors first). Three states on
the 95% CI of the mean diff: pass = CI entirely > 0, confirmed_failure = CI
entirely < 0, indeterminate = CI contains 0.

* ctr_vs_a_prime       — seven conditions; the ONLY adjudicated block:
                         H1-v2 behavioral hit ⇔ all seven CI lower bounds > 0
                         (docs/56 §3-1 strongest reading);
* ctr_vs_b1            — seven conditions (architecture discrimination, §3-2);
* ctr_vs_c_neural_reflex — seven conditions (fast-layer gain, §3-3);
* liquid_vs_ctr        — descriptive (§3-4).

paired_bootstrap_ci is imported from scripts.episodic_action_probe
(registered RNG 20261030, 20000 resamples, percentile method) — never
copied. Multiplicity: 7 conditions × 3 paired comparisons are reported
together and disclosed as such; the adjudicated criterion is §3-1 only.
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
# discipline; docs/56 §3 keeps the same implementation for every cell).
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.perturbations import SEED_BANDS  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

# Registered constants imported, never re-typed: the docs/19 A' column and
# the ±0.05 rounding tolerance used by the registered H1-retest flow.
from scripts.analyze_h1_retest import (  # noqa: E402
    A_PRIME_TOLERANCE,
    DOCS19_A_PRIME_MEANS,
)

SIX_FAMILIES = ("p_resource_layout", "p_dynamics", "p_vision", "p_hazard", "p_body", "p_scarcity")
ALL_CONDITIONS = ("clean",) + SIX_FAMILIES
N_PER_CONDITION = 80
REGISTERED_HORIZON = 300
REGISTERED_MEMORY_TAU = 150.0
REGISTERED_TRIP_GATE = 2.0


def condition_seeds(condition: str) -> list[int]:
    """docs/32 §2.3 / SEED_BANDS seed mapping, verbatim: clean = 0-79,
    six families = their registered bands."""
    return list(range(0, N_PER_CONDITION)) if condition == "clean" else list(SEED_BANDS[condition])


# -- loading + assertions -----------------------------------------------------


def per_seed_steps(summary_dir: Path) -> dict[str, dict[int, dict]]:
    """Per-(condition, seed) mechanical recomputation from the episode logs:
    steps = number of step events; survived = last step's
    payload['observation']['alive'] (episode.py: survived is the final
    observation's alive flag)."""
    out: dict[str, dict[int, dict]] = {}
    for condition in ALL_CONDITIONS:
        lives: dict[int, dict] = {}
        for seed in condition_seeds(condition):
            log_path = summary_dir / f"{condition}_{seed}.jsonl"
            if not log_path.exists():
                lives[seed] = {"error": f"missing log {log_path.name}"}
                continue
            steps = 0
            last_alive = None
            with log_path.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    record = json.loads(line)
                    if record.get("event_type") != "step":
                        continue
                    steps += 1
                    last_alive = record["payload"]["observation"]["alive"]
            lives[seed] = {"steps": steps, "survived": bool(last_alive)}
        out[condition] = lives
    return out


def assert_arm(
    summary_dir: Path,
    *,
    label: str,
    allowed_policies: tuple[str, ...],
    expected_proposal_source: str | None = None,
    expected_memory: dict | None = None,
    cross_signature: str | None = None,
) -> tuple[dict, dict, dict, list[str]]:
    """Protocol + log assertions for one eval directory. Returns
    (completion_table, per_seed_steps, summary, failures); per_seed_steps
    maps condition -> {seed: steps} for the pairing."""
    summary_dir = Path(summary_dir)
    failures: list[str] = []
    summary = json.loads((summary_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = summary.get("protocol", {})

    if protocol.get("seed_offset") != 0:
        failures.append(f"{label}: seed_offset {protocol.get('seed_offset')!r} != 0")
    if protocol.get("n_per_condition") != N_PER_CONDITION:
        failures.append(f"{label}: n_per_condition {protocol.get('n_per_condition')!r} != {N_PER_CONDITION}")
    if protocol.get("horizon") != REGISTERED_HORIZON:
        failures.append(f"{label}: horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
    policy = protocol.get("policy")
    if policy not in allowed_policies:
        failures.append(f"{label}: policy {policy!r} not in registered modes {allowed_policies}")
    if expected_proposal_source is not None and protocol.get("proposal_source") != expected_proposal_source:
        failures.append(
            f"{label}: proposal_source {protocol.get('proposal_source')!r} != {expected_proposal_source!r}"
        )
    if expected_memory is not None:
        memory = protocol.get("memory", {})
        for key, expected in expected_memory.items():
            if memory.get(key) != expected:
                failures.append(f"{label}: memory.{key} {memory.get(key)!r} != {expected!r}")

    signature_start = summary.get("model_signature")
    signature_end = summary.get("model_signature_end")
    if not signature_start or not signature_end:
        failures.append(f"{label}: model_signature must be recorded at start AND end")
    elif signature_start != signature_end:
        failures.append(f"{label}: signature changed during evaluation ({signature_start} -> {signature_end})")
    if cross_signature is not None and signature_start != cross_signature:
        failures.append(f"{label}: signature {signature_start} != expected cross-arm signature {cross_signature}")

    summary_conditions = [record["condition"] for record in summary.get("conditions", [])]
    if sorted(summary_conditions) != sorted(ALL_CONDITIONS):
        failures.append(f"{label}: summary conditions {summary_conditions} != the seven registered conditions")

    recomputed = per_seed_steps(summary_dir)
    table: dict[str, dict] = {}
    for record in summary.get("conditions", []):
        condition = record["condition"]
        lives = recomputed.get(condition, {})
        bad = [seed for seed, value in lives.items() if "error" in value]
        if bad:
            failures.append(f"{label}: {condition} missing logs for seeds {bad[:5]}{'…' if len(bad) > 5 else ''}")
            continue
        seeds = condition_seeds(condition)
        steps_list = [lives[seed]["steps"] for seed in seeds]
        mean_full = statistics.fmean(steps_list)
        recomputed_survived = sum(1 for value in lives.values() if value["survived"])
        if round(mean_full, 3) != record.get("mean_steps"):
            failures.append(
                f"{label}: {condition} recomputed mean {round(mean_full, 3)} != summary mean_steps {record.get('mean_steps')!r}"
            )
        if recomputed_survived != record.get("survived"):
            failures.append(
                f"{label}: {condition} recomputed survived {recomputed_survived} != summary {record.get('survived')!r}"
            )
        if record.get("episodes") != N_PER_CONDITION:
            failures.append(f"{label}: {condition} episodes {record.get('episodes')!r} != {N_PER_CONDITION}")
        table[condition] = {
            "mean_full_precision": mean_full,
            "median_full_precision": float(statistics.median(steps_list)),
            "sd_full_precision": statistics.stdev(steps_list) if len(steps_list) > 1 else 0.0,
            "min": min(steps_list),
            "max": max(steps_list),
            "survived": recomputed_survived,
            "survived_summary": record.get("survived"),
        }
    steps_by_seed = {
        condition: {
            seed: lives["steps"]
            for seed, lives in recomputed[condition].items()
            if "error" not in lives
        }
        for condition in ALL_CONDITIONS
    }
    return table, steps_by_seed, summary, failures


def assert_ctr_logs(summary_dir: Path) -> tuple[dict, list[str]]:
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
    if len(logs) != 7 * N_PER_CONDITION:
        failures.append(f"C-TR: expected {7 * N_PER_CONDITION} episode logs, found {len(logs)}")
    return report, failures


def load_a_prime(frozen_summary_path: Path) -> tuple[dict[str, list[float]], list[str]]:
    """The cited A' per-life reflex steps + the seed-band equality assertion
    (frozen protocol vs SEED_BANDS — the two registered sources of the
    pairing's seed mapping must agree verbatim)."""
    data = json.loads(Path(frozen_summary_path).read_text(encoding="utf-8"))
    failures: list[str] = []
    raw = data["raw"]
    a_prime = {
        condition: [float(value) for value in raw[condition]["reflex"]["steps"]]
        for condition in ALL_CONDITIONS
    }
    frozen_bands = data.get("protocol", {}).get("seed_bands", {})
    for condition in ALL_CONDITIONS:
        band = frozen_bands.get(condition)
        expected = condition_seeds(condition)
        # The frozen protocol stores bands either as [start, end] pairs or as
        # full seed lists; both encodings must denote the same registered band.
        if isinstance(band, list) and len(band) == 2:
            matches = band == [expected[0], expected[-1]]
        else:
            matches = band == expected
        if not matches:
            failures.append(f"A' protocol seed_bands[{condition}] = {band} != registered band")
    return a_prime, failures


def assert_a_prime(a_prime: dict[str, list[float]]) -> tuple[dict, list[str]]:
    """Length 80 per condition; full-precision means within ±0.05 of the
    docs/19 A' column (imported constants)."""
    failures: list[str] = []
    report: dict[str, dict] = {}
    for condition in ALL_CONDITIONS:
        steps = a_prime[condition]
        mean = statistics.fmean(steps)
        reference = DOCS19_A_PRIME_MEANS[condition]
        deviation = abs(mean - reference)
        ok = len(steps) == N_PER_CONDITION and deviation <= A_PRIME_TOLERANCE + 1e-9
        report[condition] = {
            "length": len(steps),
            "mean_full_precision": mean,
            "docs19_reference": reference,
            "deviation": deviation,
            "ok": ok,
        }
        if len(steps) != N_PER_CONDITION:
            failures.append(f"A' {condition}: length {len(steps)} != {N_PER_CONDITION}")
        if deviation > A_PRIME_TOLERANCE + 1e-9:
            failures.append(f"A' {condition}: mean {mean!r} deviates from docs/19 {reference} by {deviation!r}")
    return report, failures


def spot_replay_a_prime(a_prime: dict[str, list[float]], logs_dir: Path) -> tuple[dict, list[str]]:
    """First/last-seed reflex-log spot replay per condition: the rebuilt steps
    must equal the list value at that position — pinning the ascending-seed
    order the pairing relies on (registered analyze_h1_retest.py assertion)."""
    failures: list[str] = []
    report: dict[str, dict] = {}
    for condition in ALL_CONDITIONS:
        seeds = condition_seeds(condition)
        steps = a_prime[condition]
        spots: dict[str, dict] = {}
        for position, seed in ((0, seeds[0]), (len(steps) - 1, seeds[-1])):
            log_path = Path(logs_dir) / condition / f"reflex-seed{seed}.jsonl"
            if not log_path.exists():
                failures.append(f"A' spot replay: missing log {log_path}")
                spots[str(seed)] = {"present": False}
                continue
            log_report = replay(log_path)
            rebuilt = int(log_report["steps"])
            expected = int(steps[position])
            ok = bool(
                log_report["chain_verified"] and log_report["replayed"] and rebuilt == expected
            )
            spots[str(seed)] = {
                "list_position": position,
                "rebuilt_steps": rebuilt,
                "list_value": expected,
                "ok": ok,
            }
            if not ok:
                failures.append(
                    f"A' spot replay {condition} seed {seed}: rebuilt {rebuilt} != list {expected}"
                )
        report[condition] = {"first_seed": seeds[0], "last_seed": seeds[-1], "spots": spots}
    return report, failures


# -- paired statistics (imported implementation only) -------------------------


def paired_cell(first: dict[int, int], second: dict[int, int], seeds: list[int]) -> dict:
    """One condition's paired diff (first − second) with the registered CI."""
    missing = [seed for seed in seeds if seed not in first or seed not in second]
    if missing:
        return {"error": f"missing paired lives for seeds {missing[:5]}{'…' if len(missing) > 5 else ''}"}
    diffs = [float(first[seed] - second[seed]) for seed in seeds]
    low, high = paired_bootstrap_ci(diffs)
    if low > 0.0:
        state = "pass"
    elif high < 0.0:
        state = "confirmed_failure"
    else:
        state = "indeterminate"
    return {
        "n_pairs": len(diffs),
        "mean_diff": statistics.fmean(diffs),
        "sd_diff": statistics.stdev(diffs) if len(diffs) > 1 else 0.0,
        "ci95_low": low,
        "ci95_high": high,
        "three_state": state,
        "three_state_label": {"pass": "通过", "confirmed_failure": "确证失败", "indeterminate": "不可判定"}[state],
        "mean_first": statistics.fmean([float(first[s]) for s in seeds]),
        "mean_second": statistics.fmean([float(second[s]) for s in seeds]),
    }


def run_comparison(
    name: str,
    first_steps: dict[str, dict[int, int]],
    second_steps: dict[str, dict[int, int]],
) -> dict:
    cells: dict[str, dict] = {}
    for condition in ALL_CONDITIONS:
        cells[condition] = paired_cell(
            first_steps[condition], second_steps[condition], condition_seeds(condition)
        )
    adjudicable = all("error" not in cells[c] for c in ALL_CONDITIONS)
    result: dict = {"cells": cells}
    if name == "ctr_vs_a_prime" and adjudicable:
        states = [cells[c]["three_state"] for c in ALL_CONDITIONS]
        if all(state == "pass" for state in states):
            verdict = "hit"
        elif any(state == "confirmed_failure" for state in states):
            verdict = "miss"
        elif all(cells[c]["mean_diff"] > 0.0 for c in ALL_CONDITIONS):
            verdict = "touch"
        else:
            verdict = "no_named_outcome"
        result["h1v2_behavioral_verdict"] = {
            "rule": (
                "docs/56 §3-1: H1-v2 行为命中 ⇔ 七条件全部配对 CI 下界 > 0（最强口径）；"
                "触及 = 点估计全正但含不可判定；任一确证失败 = 未命中"
            ),
            "verdict": verdict,
            "min_ci_low_condition": min(ALL_CONDITIONS, key=lambda c: cells[c]["ci95_low"]),
            "min_ci_low": min(cells[c]["ci95_low"] for c in ALL_CONDITIONS),
        }
    return result


# -- main ---------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ctr-dir", required=True)
    parser.add_argument("--a-frozen", required=True)
    parser.add_argument("--a-logs", default=None, help="frozen A' logs root (default: logs/ beside --a-frozen)")
    parser.add_argument("--b1-dir", required=True)
    parser.add_argument("--liquid-dir", required=True)
    parser.add_argument("--c-neural-dir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    report: dict = {
        "what": (
            "docs/56 H1-v2 formal-evaluation comparisons: C-TR (table_reflex, tau 150, gate 2.0) "
            "vs A' (cited) / B1 / C-neural-reflex, liquid vs C-TR descriptive; per-seed paired "
            "steps recomputed from the episode logs"
        ),
        "date": time.strftime("%Y-%m-%d"),
        "diff_convention": (
            "every 'X_vs_Y' cell is the per-seed paired diff X − Y (same seed = same world "
            "across arms); positive favors X. three_state on the 95% CI of the mean diff: "
            "pass = CI entirely > 0, confirmed_failure = CI entirely < 0, indeterminate = CI "
            "contains 0. paired_bootstrap_ci imported from scripts.episodic_action_probe "
            "(registered RNG 20261030, 20000 resamples, percentile) — never copied. "
            "Multiplicity: 7×3 paired comparisons reported together and disclosed; the only "
            "adjudicated criterion is docs/56 §3-1"
        ),
        "seed_mapping": (
            "clean = 0-79, six families = SEED_BANDS (viability_agi.perturbations), asserted "
            "equal to the frozen A' summary's protocol.seed_bands — verbatim from "
            "scripts/analyze_h1_retest.py"
        ),
        "assertions": {},
        "c_tr_completion": {},
        "comparisons": {},
        "h1v2_adjudication": None,
    }

    failures: list[str] = []

    # 1. C-TR formal arm ------------------------------------------------------
    ctr_table, ctr_steps, ctr_summary, arm_failures = assert_arm(
        Path(args.ctr_dir),
        label="C-TR",
        allowed_policies=("constraint",),
        expected_proposal_source="table_reflex",
        expected_memory={"tau": REGISTERED_MEMORY_TAU, "trip_gate": REGISTERED_TRIP_GATE},
    )
    failures.extend(arm_failures)
    print("== C-TR protocol assertion ==")
    for failure in arm_failures:
        print(f"  FAIL {failure}")
    print(f"  proposal_source={ctr_summary['protocol'].get('proposal_source')!r} "
          f"memory.tau={ctr_summary['protocol'].get('memory', {}).get('tau')!r} "
          f"memory.trip_gate={ctr_summary['protocol'].get('memory', {}).get('trip_gate')!r}")

    # 2. reused C-neural arm: signature cross-check against C-TR --------------
    cneural_table, cneural_steps, cneural_summary, cneural_failures = assert_arm(
        Path(args.c_neural_dir), label="C-neural", allowed_policies=("constraint",)
    )
    failures.extend(cneural_failures)
    ctr_signature = ctr_summary.get("model_signature")
    if ctr_signature and cneural_summary.get("model_signature") != ctr_signature:
        failures.append(
            f"C-TR signature {ctr_signature} != C-neural signature {cneural_summary.get('model_signature')} "
            "(both arms load results/neural_train_mlp_v5/life.json)"
        )

    # 3. C-TR log chain verification + replay (100%) ---------------------------
    print("== C-TR per-episode chain verification + replay (560 logs) ==")
    chain_report, chain_failures = assert_ctr_logs(Path(args.ctr_dir))
    print(
        f"  logs={chain_report['log_count']} chain_ok={chain_report['chain_ok']} "
        f"replayed_ok={chain_report['replayed_ok']} all_pass={chain_report['all_pass']}"
    )
    failures.extend(chain_failures)

    # 4. A' cited numbers ------------------------------------------------------
    a_prime, band_failures = load_a_prime(Path(args.a_frozen))
    failures.extend(band_failures)
    a_prime_report, a_prime_failures = assert_a_prime(a_prime)
    failures.extend(a_prime_failures)
    print("== A' registration assertion (imported docs/19 constants) ==")
    for condition in ALL_CONDITIONS:
        entry = a_prime_report[condition]
        print(
            f"  {condition}: n={entry['length']} mean={entry['mean_full_precision']!r} "
            f"docs/19={entry['docs19_reference']} |dev|={entry['deviation']!r} "
            f"{'ok' if entry['ok'] else 'FAIL'}"
        )
    a_logs_dir = Path(args.a_logs) if args.a_logs else Path(args.a_frozen).resolve().parent / "logs"
    spot_report, spot_failures = spot_replay_a_prime(a_prime, a_logs_dir)
    failures.extend(spot_failures)
    print("== A' first/last-seed spot replay ==")
    for condition, entry in spot_report.items():
        for seed, spot in entry["spots"].items():
            print(f"  {condition} seed {seed}: {spot}")

    # 5. reused arms ------------------------------------------------------------
    b1_table, b1_steps, _, b1_failures = assert_arm(Path(args.b1_dir), label="B1", allowed_policies=("b1", "constraint"))
    failures.extend(b1_failures)
    liquid_table, liquid_steps, _, liquid_failures = assert_arm(Path(args.liquid_dir), label="liquid", allowed_policies=("constraint",))
    failures.extend(liquid_failures)

    report["assertions"] = {
        "c_tr_protocol": {condition: ctr_table[condition] for condition in ALL_CONDITIONS},
        "c_tr_logs": chain_report,
        "a_prime_registration": a_prime_report,
        "a_prime_spot_replay": spot_report,
        "c_tr_signature": ctr_signature,
    }
    report["c_tr_completion"] = ctr_table

    if failures:
        print("\nPRE-PAIRING ASSERTIONS FAILED — nothing is written (docs/32 §3.4 pattern):")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    # 6. paired comparisons (all numbers collected before any verdict) --------
    a_prime_steps: dict[str, dict[int, int]] = {}
    for condition in ALL_CONDITIONS:
        a_prime_steps[condition] = dict(
            zip(condition_seeds(condition), (int(value) for value in a_prime[condition]))
        )

    report["comparisons"]["ctr_vs_a_prime"] = run_comparison("ctr_vs_a_prime", ctr_steps, a_prime_steps)
    report["comparisons"]["ctr_vs_b1"] = run_comparison("ctr_vs_b1", ctr_steps, b1_steps)
    report["comparisons"]["ctr_vs_c_neural_reflex"] = run_comparison(
        "ctr_vs_c_neural_reflex", ctr_steps, cneural_steps
    )
    report["comparisons"]["liquid_vs_ctr"] = run_comparison("liquid_vs_ctr", liquid_steps, ctr_steps)
    report["h1v2_adjudication"] = report["comparisons"]["ctr_vs_a_prime"].get("h1v2_behavioral_verdict")

    # 7. print the verdict tables ----------------------------------------------
    titles = {
        "ctr_vs_a_prime": "C-TR vs A' (docs/56 §3-1, adjudicated)",
        "ctr_vs_b1": "C-TR vs B1 (docs/56 §3-2)",
        "ctr_vs_c_neural_reflex": "C-TR vs C-neural-reflex (docs/56 §3-3, fast-layer gain)",
        "liquid_vs_ctr": "liquid vs C-TR (docs/56 §3-4, descriptive)",
    }
    for name, title in titles.items():
        print(f"\n== {title} ==")
        for condition in ALL_CONDITIONS:
            cell = report["comparisons"][name]["cells"][condition]
            if "error" in cell:
                print(f"  {condition}: {cell['error']}")
                continue
            print(
                f"  {condition}: mean_diff={cell['mean_diff']:.3f} sd={cell['sd_diff']:.3f} "
                f"CI95=[{cell['ci95_low']:.3f}, {cell['ci95_high']:.3f}] "
                f"means({cell['mean_first']:.2f} vs {cell['mean_second']:.2f}) → {cell['three_state']}"
            )
    if report["h1v2_adjudication"]:
        print(
            f"\nH1-v2 behavioral verdict (docs/56 §3-1): {report['h1v2_adjudication']['verdict']} "
            f"(min CI low {report['h1v2_adjudication']['min_ci_low']:.3f} at "
            f"{report['h1v2_adjudication']['min_ci_low_condition']})"
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
