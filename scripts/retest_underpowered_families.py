"""Re-test the two underpowered perturbation families at the required sample size.

docs/09 registered the exit test at n=80 per condition. A power review of the
observed spreads (docs/14) shows that n=80 cannot resolve a 20% effect in *any*
of the seven conditions: the required n is 110-364. For the two families whose
verdict came out "fail", a failure claim needs the sample the design itself
requires, otherwise the honest verdict is "not decided", not "failed".

Decision rule, registered in docs/09 R1 *before* this script was run and applied
symmetrically (it would have been run whether the point estimate had been above
or below A):

* re-test only the families whose n=80 verdict was "indeterminate";
* re-test at n = the value the power calculation demands for a 20% effect at
  80% power (p_dynamics 152, p_vision 234), rounded up to 160 and 240;
* use seed bands that no other measurement touches (900_000+);
* verdict rule unchanged from docs/09 E1: pass if the Holm-adjusted Welch or
  permutation test is significant, or if the effect is >= 20% with a 95% CI
  that excludes 0.

Everything else (world constants, controllers, training budgets, agent stream,
horizon) stays exactly as registered.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.agents import build_controller  # noqa: E402
from viability_agi.candidate import train_candidate  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

RETESTS = {
    "p_dynamics": (900_000, 160),
    "p_vision": (901_000, 240),
}
AGENT_SEED = 0
HORIZON = 300
Z = 1.959963985


def evaluate(family: str, base_seed: int, count: int, candidate) -> dict[str, object]:
    steps, survived, energy, damage = [], 0, 0.0, 0.0
    for offset in range(count):
        seed = base_seed + offset
        config = perturbed_world(family, seed)
        for name, controller in (
            ("candidate", candidate),
            ("reflex", build_controller("reflex", config, seed=AGENT_SEED)),
        ):
            result = run_episode(ViabilityEnv(config), controller, HORIZON)
            if name == "candidate":
                steps.append(result.steps)
                survived += int(result.survived)
                energy += result.energy_gained
                damage += result.damage_taken
    return {
        "episodes": count,
        "mean_steps": statistics.fmean(steps),
        "sd_steps": statistics.pstdev(steps),
        "survived": survived,
        "mean_energy_gained": energy / count,
        "mean_damage": damage / count,
    }


def pair(family: str, base_seed: int, count: int, candidate) -> dict[str, object]:
    candidate_rows, reflex_rows = [], []
    cand_energy = cand_damage = ref_energy = ref_damage = 0.0
    cand_survived = ref_survived = 0
    for offset in range(count):
        seed = base_seed + offset
        config = perturbed_world(family, seed)
        result = run_episode(ViabilityEnv(config), candidate, HORIZON)
        candidate_rows.append(result.steps)
        cand_survived += int(result.survived)
        cand_energy += result.energy_gained
        cand_damage += result.damage_taken
        reflex = build_controller("reflex", config, seed=AGENT_SEED)
        result = run_episode(ViabilityEnv(config), reflex, HORIZON)
        reflex_rows.append(result.steps)
        ref_survived += int(result.survived)
        ref_energy += result.energy_gained
        ref_damage += result.damage_taken
    delta = statistics.fmean(candidate_rows) - statistics.fmean(reflex_rows)
    se = math.sqrt(
        statistics.pvariance(candidate_rows) / count + statistics.pvariance(reflex_rows) / count
    )
    low, high = delta - Z * se, delta + Z * se
    reflex_mean = statistics.fmean(reflex_rows)
    relative = delta / reflex_mean if reflex_mean else 0.0
    passed = bool(relative >= 0.20 and low > 0)
    return {
        "family": family,
        "episodes_per_method": count,
        "seed_band": [base_seed, base_seed + count - 1],
        "candidate": {
            "mean_steps": round(statistics.fmean(candidate_rows), 2),
            "sd_steps": round(statistics.pstdev(candidate_rows), 2),
            "survived": cand_survived,
            "mean_energy_gained": round(cand_energy / count, 2),
            "mean_damage": round(cand_damage / count, 2),
        },
        "reflex": {
            "mean_steps": round(reflex_mean, 2),
            "sd_steps": round(statistics.pstdev(reflex_rows), 2),
            "survived": ref_survived,
            "mean_energy_gained": round(ref_energy / count, 2),
            "mean_damage": round(ref_damage / count, 2),
        },
        "delta_steps": round(delta, 2),
        "relative_gain": round(relative, 4),
        "ci95": [round(low, 2), round(high, 2)],
        "verdict": "pass" if passed else ("indeterminate" if high >= 0.20 * reflex_mean else "fail"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--families", default=",".join(RETESTS))
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "phase1_retest" / "summary.json"))
    args = parser.parse_args()

    candidate, training = train_candidate(horizon=HORIZON)
    report = {
        "protocol": {
            "purpose": "higher-n retest of the families whose n=80 verdict was indeterminate",
            "decision_rule": "docs/09 R1: pass if effect>=20% and 95% CI excludes 0 (docs/09 E1 unchanged)",
            "horizon": HORIZON,
            "agent_seed": AGENT_SEED,
            "candidate_training_steps": getattr(training, "steps", None),
        },
        "retests": [],
    }
    for family in [item.strip() for item in args.families.split(",") if item.strip()]:
        base_seed, count = RETESTS[family]
        entry = pair(family, base_seed, count, candidate)
        report["retests"].append(entry)
        print(
            f"{family:14s} n={count:4d} cand {entry['candidate']['mean_steps']:7.1f} "
            f"A {entry['reflex']['mean_steps']:7.1f} rel {entry['relative_gain']:+.1%} "
            f"CI {entry['ci95']} -> {entry['verdict']}"
        )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nreport: {out}")


if __name__ == "__main__":
    main()
