"""H1 retest analysis: the mechanical criterion-1 adjudication (docs/32 §3).

Inputs (registered, docs/32 §7 step 7 — run only after replay 100% and the
§3.1 assertions pass in the formal flow; this script re-runs those assertions
itself and stops the whole flow on any failure, docs/32 §3.4):

* ``--c-summary``    the C-arm eval directory (neural_eval.py output: a
  summary.json plus one episode log per (condition, seed));
* ``--a-frozen``     the frozen A' summary
  (results/phase1_perturbations_v2_frozen/summary.json); the per-life A'
  numbers are ``raw[<condition>]['reflex']['steps']`` — A' is cited, never
  re-run (docs/32 §2.4);
* ``--a-logs``       the frozen A' episode-log root (default: ``logs/`` next to
  the frozen summary) for the first/last-seed replay spot check;
* ``--b1-summary`` / ``--liquid-summary`` optional B1 / liquid eval directories
  for the registered secondary comparisons (docs/32 §3.5-1/2).

What it produces (all mechanical, no judgment calls):

1. the §3.1 paired pre-assertions: A' list lengths and full-precision means
   against the docs/19 A' column (±0.05 against the rounded display values);
   first/last-seed replay spot checks of the frozen reflex logs; the C arm's
   protocol sanity (registered band, horizon, constraint mode, zero offset),
   hash chain + replay 100% over its episode logs, and start/end
   ``model_signature`` equality;
2. six-family paired differences and 95% CIs through the ONE registered
   statistical implementation (``scripts/episodic_action_probe.py::
   paired_bootstrap_ci``, imported — never copied; docs/09 §6 discipline);
3. per-family three-state verdicts (pass / confirmed-failure / indeterminate,
   docs/14 §7) and the criterion-1 adjudication (hit iff all six CI lower
   bounds > 0; clean reported but not adjudicated, docs/32 §8.1 D1);
4. the criterion-2 closure citation (docs/26 §9 pilot verdict via docs/32
   §3.2) and the H1 conjunction verdict it forces (docs/32 §3.3);
5. the secondary blocks: C vs B1 and MLP vs liquid paired CIs, the dual-caliber
   table (docs/09 §8), and the required-n back-solve for non-pass families.

Engineering-failure semantics (docs/32 §3.4): any assertion failure exits
non-zero and the analysis is not produced — no partial verdicts, no "fixing"
data.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))  # script-mode imports of scripts.*
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# The registered statistical implementation, imported (docs/32 §3.1: exactly
# one implementation; analysis scripts import it and never re-implement it).
from scripts.episodic_action_probe import paired_bootstrap_ci, required_worlds  # noqa: E402
from viability_agi.perturbations import SEED_BANDS  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

SIX_FAMILIES = ("p_resource_layout", "p_dynamics", "p_vision", "p_hazard", "p_body", "p_scarcity")
ALL_CONDITIONS = ("clean",) + SIX_FAMILIES
N_PER_CONDITION = 80
REGISTERED_HORIZON = 300
# docs/32 §2.4: the A' column of docs/19, as rounded display values. The
# assertion compares the frozen raw means at FULL precision against these,
# within the ±0.05 rounding band, and prints the full-precision means.
DOCS19_A_PRIME_MEANS = {
    "clean": 180.1,
    "p_resource_layout": 164.8,
    "p_dynamics": 154.0,
    "p_vision": 85.4,
    "p_hazard": 107.0,
    "p_body": 101.2,
    "p_scarcity": 46.5,
}
A_PRIME_TOLERANCE = 0.05
# required_worlds caps its answer at ``maximum``; the analysis wants the honest
# back-solved required n for an underpowered family, so the cap is set far
# above any conceivable registered sample size.
REQUIRED_N_CAP = 1_000_000

CRITERION_2_CLOSURE = {
    "leg": "criterion 2: C−B3 post-switch probe Δ_online 95%CI lower bound > 0 (docs/25 §3, verbatim)",
    "formal_experiment": "Step B' (docs/26 §7–§9), same origin checkpoint results/neural_train_mlp_v5/life.json (neural-v75)",
    "status": "not_established",
    "source": "docs/26 §9 registered pilot verdict, cited by docs/32 §3.2 — not re-run, not expanded",
    "pilot_paired_differences": [-3.5, -3.5, -8.0, 1.5, -4.0, -2.5],
    "mean": -3.33,
    "sd": 3.04,
    "ci95_approx": [-6.5, -0.1],
    "rule_applied": (
        "docs/26 §9: CI upper −0.1 < 20% effect (10.3) → online-update benefit not established; "
        "the CI also excludes zero (C mildly worse on the point estimate; 42 proposals, 9 accepted)"
    ),
    "expansion_branch": (
        "docs/28 §3.2 --pairs expansion hangs only on the 'CI low > 0 and effect ≥ 20%' branch; "
        "the measured verdict sits on the 'CI upper < 20%' branch, so no expansion is registered "
        "(docs/32 §3.2-3) and no new pair seeds are proposed"
    ),
    "boundary": (
        "docs/32 §3.2-4: longer budgets / post-switch-weighted verification / realignment of the "
        "acceptance criterion are NEW experiments needing their own preregistration; they cannot "
        "backfill or overturn this verdict"
    ),
}


# -- loading ------------------------------------------------------------------


def load_a_prime(frozen_summary_path: Path) -> dict[str, list[float]]:
    """The frozen A' per-life survival steps (docs/32 §2.4): CITED, not re-run."""
    data = json.loads(Path(frozen_summary_path).read_text(encoding="utf-8"))
    raw = data["raw"]
    return {
        condition: [float(value) for value in raw[condition]["reflex"]["steps"]]
        for condition in ALL_CONDITIONS
    }


def assert_a_prime_registration(a_prime: dict[str, list[float]]) -> tuple[dict, list[str]]:
    """§3.1 assertion 1: list length 80 per condition and full-precision means
    within ±0.05 of the docs/19 A' column."""
    failures: list[str] = []
    report: dict[str, dict] = {}
    for condition in ALL_CONDITIONS:
        steps = a_prime[condition]
        mean = statistics.fmean(steps)
        reference = DOCS19_A_PRIME_MEANS[condition]
        deviation = abs(mean - reference)
        entry = {
            "length": len(steps),
            "mean_full_precision": mean,
            "docs19_reference": reference,
            "deviation": deviation,
            "length_ok": len(steps) == N_PER_CONDITION,
            "mean_ok": deviation <= A_PRIME_TOLERANCE + 1e-9,
        }
        report[condition] = entry
        if not entry["length_ok"]:
            failures.append(
                f"A' {condition}: steps list length {len(steps)} != {N_PER_CONDITION}"
            )
        if not entry["mean_ok"]:
            failures.append(
                f"A' {condition}: mean {mean!r} deviates from docs/19 {reference} by {deviation!r} (> {A_PRIME_TOLERANCE})"
            )
    return report, failures


def spot_replay_a_prime(a_prime: dict[str, list[float]], logs_dir: Path) -> tuple[dict, list[str]]:
    """§3.1 assertion 2: replay each condition's first- and last-seed reflex
    episode logs and check the rebuilt survival steps equal the list values at
    the corresponding positions — pinning the ascending-seed-order assumption."""
    failures: list[str] = []
    report: dict[str, dict] = {}
    for condition in ALL_CONDITIONS:
        band = SEED_BANDS[condition]
        steps = a_prime[condition]
        spots: dict[str, dict] = {}
        for position, seed in ((0, band[0]), (len(steps) - 1, band[-1])):
            log_path = Path(logs_dir) / condition / f"reflex-seed{seed}.jsonl"
            if not log_path.exists():
                failures.append(f"A' spot replay: missing log {log_path}")
                spots[str(seed)] = {"log": str(log_path), "present": False}
                continue
            log_report = replay(log_path)
            rebuilt = int(log_report["steps"])
            expected = int(steps[position])
            entry = {
                "log": str(log_path),
                "list_position": position,
                "rebuilt_steps": rebuilt,
                "list_value": expected,
                "chain_verified": bool(log_report["chain_verified"]),
                "replayed": bool(log_report["replayed"]),
                "ok": bool(
                    log_report["chain_verified"]
                    and log_report["replayed"]
                    and rebuilt == expected
                ),
            }
            spots[str(seed)] = entry
            if not entry["ok"]:
                failures.append(
                    f"A' spot replay {condition} seed {seed} (list position {position}): "
                    f"rebuilt {rebuilt} != list {expected} "
                    f"(chain={entry['chain_verified']}, replay={entry['replayed']})"
                )
        report[condition] = {"first_seed": SEED_BANDS[condition][0], "last_seed": SEED_BANDS[condition][-1], "spots": spots}
    return report, failures


def load_arm_steps(summary_dir: Path, *, arm_label: str) -> tuple[dict[str, dict[int, int]], dict, list[str]]:
    """Per-seed survival steps for every condition of an eval directory, read
    from the per-(condition, seed) episode logs; the summary's aggregate
    columns are cross-checked against the recomputed means. Also enforces the
    registered-protocol fields (docs/32 §2.2, §6-5): zero seed offset,
    horizon 300, n 80, constraint (or B1) policy."""
    summary_dir = Path(summary_dir)
    failures: list[str] = []
    summary = json.loads((summary_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = summary.get("protocol", {})
    policy = protocol.get("policy")
    if policy not in ("constraint", "b1"):
        failures.append(
            f"{arm_label}: protocol policy {policy!r} is not a registered evaluation mode "
            "(plan/reflex/random are diagnostic-only, docs/32 §1.3-6/§6-5)"
        )
    if protocol.get("seed_offset") != 0:
        failures.append(
            f"{arm_label}: seed_offset {protocol.get('seed_offset')!r} != 0 — non-registered-band "
            "evaluations never enter conclusions (docs/32 §6-5)"
        )
    if protocol.get("horizon") != REGISTERED_HORIZON:
        failures.append(f"{arm_label}: horizon {protocol.get('horizon')!r} != {REGISTERED_HORIZON}")
    n = protocol.get("n_per_condition")
    if n != N_PER_CONDITION:
        failures.append(f"{arm_label}: n_per_condition {n!r} != {N_PER_CONDITION}")
    if not isinstance(n, int) or n <= 0:
        n = N_PER_CONDITION  # keep the loader crash-free; the failure above already stops the flow

    steps: dict[str, dict[int, int]] = {}
    for record in summary.get("conditions", []):
        condition = record["condition"]
        band = range(0, n) if condition == "clean" else SEED_BANDS[condition]
        seeds = list(band)[:n]
        condition_steps: dict[int, int] = {}
        for seed in seeds:
            log_path = summary_dir / f"{condition}_{seed}.jsonl"
            if not log_path.exists():
                failures.append(f"{arm_label}: missing episode log {log_path}")
                continue
            count = 0
            with log_path.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if line and json.loads(line).get("event_type") == "step":
                        count += 1
            condition_steps[seed] = count
        steps[condition] = condition_steps
        if len(condition_steps) == n:
            recomputed = round(statistics.fmean([condition_steps[seed] for seed in seeds]), 3)
            if recomputed != record.get("mean_steps"):
                failures.append(
                    f"{arm_label}: {condition} recomputed mean {recomputed} != summary mean_steps "
                    f"{record.get('mean_steps')!r}"
                )
            if record.get("episodes") != n:
                failures.append(f"{arm_label}: {condition} episodes {record.get('episodes')!r} != {n}")
    return steps, summary, failures


def assert_c_arm(c_dir: Path, summary: dict) -> tuple[dict, list[str]]:
    """§3.1 assertion 3: every C-arm episode log passes hash-chain verification
    and replay (100%), and the model signature is unchanged start-to-end."""
    failures: list[str] = []
    signature_start = summary.get("model_signature")
    signature_end = summary.get("model_signature_end")
    if not signature_start or not signature_end:
        failures.append(
            "C arm: summary must record model_signature at start AND end "
            "(docs/32 §2.1 probe-isolation); end signature missing"
        )
    elif signature_start != signature_end:
        failures.append(
            f"C arm: model_signature changed during evaluation ({signature_start} -> {signature_end})"
        )
    logs = sorted(Path(c_dir).glob("*.jsonl"))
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
            failures.append(
                f"C arm: log {log_path.name} failed chain/replay "
                f"(chain={chain_ok}, replay={replayed}, "
                f"mismatches={log_report.get('mismatches', [])[:3]})"
            )
    report["all_pass"] = not report["failures"]
    if not logs:
        failures.append(f"C arm: no episode logs found under {c_dir}")
    return report, failures


# -- statistics (imported implementation only) --------------------------------


def paired_family_analysis(
    arm_steps: dict[int, int], other_steps: dict[int, int], seeds: list[int], mean_other: float
) -> dict:
    """One condition's paired differences (arm − other) and its registered CI."""
    diffs = [float(arm_steps[seed] - other_steps[seed]) for seed in seeds]
    low, high = paired_bootstrap_ci(diffs)
    if low > 0.0:
        state = "pass"
    elif high < 0.0:
        state = "confirmed_failure"
    else:
        state = "indeterminate"
    sd = statistics.stdev(diffs) if len(diffs) > 1 else 0.0
    # docs/32 §3.1: for any non-pass family, report the measured sd and the
    # required n back-solved by the existing required_worlds (80% power,
    # 20% effect = 0.2 × the comparator's mean, paired-difference sd).
    required_n = None if state == "pass" else required_worlds(sd, 0.2 * mean_other, REQUIRED_N_CAP)
    return {
        "n_pairs": len(diffs),
        "mean_diff": statistics.fmean(diffs),
        "sd_diff": sd,
        "ci_low": low,
        "ci_high": high,
        "state": state,
        "required_n_if_not_pass": required_n,
        "minimum_effect_20pct_of_comparator": 0.2 * mean_other,
    }


def three_state_label(state: str) -> str:
    return {"pass": "通过", "confirmed_failure": "确证失败", "indeterminate": "不可判定"}[state]


def criterion_one(family_results: dict[str, dict], clean_result: dict) -> dict:
    """docs/32 §3.1 adjudication: hit iff all six families' CI lower bounds
    are > 0 (six-family conjunction carries the multiplicity, one-vote veto;
    Holm is descriptive-only per §8.1 D8). clean is reported, not adjudicated."""
    min_family = min(SIX_FAMILIES, key=lambda name: family_results[name]["ci_low"])
    all_pass = all(family_results[name]["state"] == "pass" for name in SIX_FAMILIES)
    return {
        "rule": (
            "docs/32 §3.1: criterion 1 hit ⇔ every one of the six perturbation families has "
            "95%CI lower bound > 0; 'worst family' = smallest lower bound, descriptive label; "
            "clean reported in the same table but not adjudicated (docs/32 §8.1 D1)"
        ),
        "verdict": "hit" if all_pass else "not_hit",
        "min_ci_low_family": min_family,
        "min_ci_low": family_results[min_family]["ci_low"],
        "families": family_results,
        "clean_same_table_not_adjudicated": clean_result,
        "holm_note": (
            "docs/32 §8.1 D8: the six-family conjunction itself carries the multiplicity "
            "(one-vote veto); Holm-corrected per-family judgments are descriptive reference "
            "only. This script does not compute them numerically: the single registered CI "
            "implementation exposes exactly the 2.5%/97.5% percentiles, and re-deriving other "
            "quantiles would mean copying the resampling algorithm, which docs/32 §3.1 forbids."
        ),
    }


def h1_conjunction(criterion_one_result: dict) -> dict:
    """docs/32 §3.3: criterion 2 is registered not-established, so H1 is a miss
    regardless of criterion 1 — the conjunction's verdict is determined at
    registration time, not by this analysis."""
    return {
        "rule": "docs/32 §3.3: H1 hit ⇔ criterion 1 pass AND criterion 2 pass; no partial-hit verdict exists",
        "criterion_1": criterion_one_result["verdict"],
        "criterion_2": "not_established (closed by the registered Step B' pilot verdict, docs/26 §9; docs/32 §3.2)",
        "h1_final_verdict": "miss",
        "registered_value_of_this_retest": (
            "criterion 1's formal three-state adjudication + the four-arm mechanism table; "
            "it does not change the H1 conjunction verdict"
        ),
    }


# -- secondary analyses (descriptive, docs/32 §3.5) ---------------------------


def paired_arm_comparison(
    arm_steps: dict[str, dict[int, int]],
    other_steps: dict[str, dict[int, int]],
    other_means: dict[str, float],
    conditions: tuple[str, ...],
) -> dict:
    results = {}
    for condition in conditions:
        seeds = list(range(0, N_PER_CONDITION)) if condition == "clean" else list(SEED_BANDS[condition])
        if any(seed not in arm_steps[condition] or seed not in other_steps[condition] for seed in seeds):
            results[condition] = {"error": "missing per-seed lives for pairing"}
            continue
        results[condition] = paired_family_analysis(
            arm_steps[condition], other_steps[condition], seeds, other_means[condition]
        )
    return results


def dual_caliber_table(arm_means: dict[str, dict[str, float]]) -> dict:
    """docs/32 §3.5-4: the seven-condition average caliber and the worst-family
    caliber in one table (docs/09 §8: averages never replace the worst family
    for adjudication)."""
    table = {}
    for arm, means in arm_means.items():
        seven = [means[condition] for condition in ALL_CONDITIONS]
        worst_family = min(SIX_FAMILIES, key=lambda name: means[name])
        table[arm] = {
            "per_condition": {condition: means[condition] for condition in ALL_CONDITIONS},
            "seven_condition_average": statistics.fmean(seven),
            "worst_family": worst_family,
            "worst_family_mean": means[worst_family],
        }
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--c-summary", required=True, help="C-arm eval directory (summary.json + episode logs)")
    parser.add_argument("--a-frozen", required=True, help="frozen A' summary.json (phase1_perturbations_v2_frozen)")
    parser.add_argument("--a-logs", default=None, help="frozen A' episode-log root (default: logs/ beside --a-frozen)")
    parser.add_argument("--b1-summary", default=None, help="optional B1-arm eval directory")
    parser.add_argument("--liquid-summary", default=None, help="optional liquid-v0.5 eval directory")
    parser.add_argument("--out", default=None, help="write the full report JSON here")
    args = parser.parse_args()

    report: dict = {
        "protocol": {
            "basis": "docs/32_H1复测预注册.md §3 (registered 2026-10-31)",
            "c_summary": args.c_summary,
            "a_frozen": args.a_frozen,
            "b1_summary": args.b1_summary,
            "liquid_summary": args.liquid_summary,
            "ci_implementation": (
                "scripts/episodic_action_probe.py::paired_bootstrap_ci — imported, seed 20261030, "
                "20000 resamples, percentile method; exactly one statistical implementation (docs/32 §3.1)"
            ),
            "required_worlds_implementation": (
                "scripts/episodic_action_probe.py::required_worlds — imported; 80% power, 20% effect "
                "= 0.2 × comparator mean, paired-difference sd"
            ),
        },
        "assertions": {},
        "criterion_1": None,
        "criterion_2": CRITERION_2_CLOSURE,
        "h1_conjunction": None,
        "secondary": {},
    }

    # -- §3.1 assertions; any failure stops the whole flow (docs/32 §3.4) ----
    a_prime = load_a_prime(Path(args.a_frozen))
    a_prime_report, failures = assert_a_prime_registration(a_prime)
    print("== A' registration assertion (docs/32 §3.1-1) ==")
    for condition in ALL_CONDITIONS:
        entry = a_prime_report[condition]
        print(
            f"  {condition}: n={entry['length']} mean={entry['mean_full_precision']!r} "
            f"docs/19={entry['docs19_reference']} |dev|={entry['deviation']!r} "
            f"{'ok' if entry['length_ok'] and entry['mean_ok'] else 'FAIL'}"
        )
    print("== A' first/last-seed replay spot check (docs/32 §3.1-2) ==")
    a_logs_dir = Path(args.a_logs) if args.a_logs else Path(args.a_frozen).resolve().parent / "logs"
    spot_report, spot_failures = spot_replay_a_prime(a_prime, a_logs_dir)
    for condition, entry in spot_report.items():
        for seed, spot in entry["spots"].items():
            if spot.get("present", True):
                print(
                    f"  {condition} seed {seed}: rebuilt {spot['rebuilt_steps']} vs list {spot['list_value']}"
                    f" chain={spot['chain_verified']} replay={spot['replayed']}"
                    f" {'ok' if spot['ok'] else 'FAIL'}"
                )
            else:
                print(f"  {condition} seed {seed}: log missing FAIL")
    failures.extend(spot_failures)

    c_steps, c_summary, c_load_failures = load_arm_steps(Path(args.c_summary), arm_label="C")
    failures.extend(c_load_failures)
    print("== C-arm log assertion (docs/32 §3.1-3) ==")
    c_report, c_failures = assert_c_arm(Path(args.c_summary), c_summary)
    print(
        f"  logs={c_report['log_count']} chain_ok={c_report['chain_ok']} replayed_ok={c_report['replayed_ok']}"
        f" signature_start==end={c_summary.get('model_signature') == c_summary.get('model_signature_end')}"
    )
    failures.extend(c_failures)
    report["assertions"] = {
        "a_prime_registration": a_prime_report,
        "a_prime_spot_replay": spot_report,
        "c_arm_logs": c_report,
    }

    if failures:
        print("\nPRE-PAIRING ASSERTIONS FAILED — the formal flow stops here (docs/32 §3.4):")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    # -- criterion 1 ---------------------------------------------------------
    a_means = {condition: statistics.fmean(a_prime[condition]) for condition in ALL_CONDITIONS}
    family_results = {}
    for condition in SIX_FAMILIES:
        seeds = list(SEED_BANDS[condition])
        family_results[condition] = paired_family_analysis(
            c_steps[condition], {seed: int(value) for seed, value in zip(seeds, a_prime[condition])},
            seeds, a_means[condition],
        )
    clean_seeds = list(range(0, N_PER_CONDITION))
    clean_result = paired_family_analysis(
        c_steps["clean"],
        {seed: int(value) for seed, value in zip(clean_seeds, a_prime["clean"])},
        clean_seeds,
        a_means["clean"],
    )
    criterion_1 = criterion_one(family_results, clean_result)
    report["criterion_1"] = criterion_1
    report["h1_conjunction"] = h1_conjunction(criterion_1)

    print("\n== Criterion 1: C vs A' paired survival gain (docs/32 §3.1) ==")
    for condition in SIX_FAMILIES:
        result = family_results[condition]
        print(
            f"  {condition}: mean_diff={result['mean_diff']:.3f} sd={result['sd_diff']:.3f} "
            f"CI95=[{result['ci_low']:.3f}, {result['ci_high']:.3f}] "
            f"→ {result['state']} ({three_state_label(result['state'])})"
            + (
                f" required_n≈{result['required_n_if_not_pass']}"
                if result["required_n_if_not_pass"] is not None
                else ""
            )
        )
    print(
        f"  clean (same table, not adjudicated): mean_diff={clean_result['mean_diff']:.3f} "
        f"CI95=[{clean_result['ci_low']:.3f}, {clean_result['ci_high']:.3f}] → {clean_result['state']}"
    )
    print(
        f"  criterion 1 verdict: {criterion_1['verdict']} "
        f"(min CI lower bound {criterion_1['min_ci_low']:.3f} at {criterion_1['min_ci_low_family']})"
    )
    print(f"  H1 conjunction: {report['h1_conjunction']['h1_final_verdict']} (criterion 2 closed as not_established)")

    # -- secondary blocks (descriptive; computed after the verdict) ----------
    c_means = {
        condition: statistics.fmean([c_steps[condition][seed] for seed in c_steps[condition]])
        for condition in ALL_CONDITIONS
    }
    report["secondary"]["dual_caliber"] = dual_caliber_table(
        {"C": c_means, "A'": a_means}
    )
    if args.b1_summary:
        b1_steps, _, b1_failures = load_arm_steps(Path(args.b1_summary), arm_label="B1")
        if b1_failures:
            print("\nB1 secondary block skipped — directory failed the protocol/log checks:")
            for failure in b1_failures:
                print(f"  - {failure}")
        else:
            b1_means = {
                condition: statistics.fmean([b1_steps[condition][seed] for seed in b1_steps[condition]])
                for condition in ALL_CONDITIONS
            }
            report["secondary"]["dual_caliber"]["B1"] = dual_caliber_table({"B1": b1_means})["B1"]
            report["secondary"]["c_vs_b1"] = paired_arm_comparison(c_steps, b1_steps, b1_means, ALL_CONDITIONS)
            print("\n== Secondary: C vs B1 paired CIs (descriptive, docs/32 §3.5-1) ==")
            for condition, result in report["secondary"]["c_vs_b1"].items():
                if "error" in result:
                    print(f"  {condition}: {result['error']}")
                else:
                    print(
                        f"  {condition}: mean_diff={result['mean_diff']:.3f} "
                        f"CI95=[{result['ci_low']:.3f}, {result['ci_high']:.3f}] → {result['state']}"
                    )
    if args.liquid_summary:
        liquid_steps, _, liquid_failures = load_arm_steps(Path(args.liquid_summary), arm_label="liquid")
        if liquid_failures:
            print("\nLiquid secondary block skipped — directory failed the protocol/log checks:")
            for failure in liquid_failures:
                print(f"  - {failure}")
        else:
            liquid_means = {
                condition: statistics.fmean([liquid_steps[condition][seed] for seed in liquid_steps[condition]])
                for condition in ALL_CONDITIONS
            }
            report["secondary"]["dual_caliber"]["liquid_v0.5"] = dual_caliber_table({"liquid_v0.5": liquid_means})["liquid_v0.5"]
            report["secondary"]["mlp_vs_liquid"] = paired_arm_comparison(c_steps, liquid_steps, liquid_means, ALL_CONDITIONS)
            print("\n== Secondary: MLP vs liquid paired CIs (descriptive, docs/32 §3.5-2) ==")
            for condition, result in report["secondary"]["mlp_vs_liquid"].items():
                if "error" in result:
                    print(f"  {condition}: {result['error']}")
                else:
                    print(
                        f"  {condition}: mean_diff={result['mean_diff']:.3f} "
                        f"CI95=[{result['ci_low']:.3f}, {result['ci_high']:.3f}] → {result['state']}"
                    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nfull report written to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
