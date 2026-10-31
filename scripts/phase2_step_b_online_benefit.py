"""docs/20 v1.3 §2 Step B: does the online update earn anything measurable?

The question the tabular era leaves open: accepted updates change the model
tables (52/52, Step A) but nothing observable (0/52 behaviour changes, M003).
Step B asks the only question that matters before the tabular world is sealed:
if a life *continues* and the rules change underneath it (clean -> p_dynamics,
registered switch), does fitting the new experience help survival on external
probes — or not?

Design (pre-registered, docs/20 v1.3 §2):
  * Start      : the formal phase-2 start checkpoint (registered, docs/21 M011).
  * Arms       : A1 full (updates on) vs A2 paused (pause_updates: records the
                 same experience, never refits).
  * Pairing    : same start checkpoint, same world-sequence bands, same agent
                 RNG seed per life; a "pair" is one (A1, A2) life with the same
                 seed. The independent unit is the LIFE.
  * Continuation: 15 000 steps on clean worlds (band 420 000+), then the
                 registered rule switch: 15 000 steps on p_dynamics worlds
                 (band 430 000+). Budget 30 000 learning steps per life.
  * Endpoint   : after the switch, one frozen probe wave on fresh p_dynamics
                 worlds (seeds 410 000-410 079, the band registered in
                 docs/21 M011), aggregated per life by MEDIAN survival steps.
                 Clean-fidelity probes (band 440 000+) are reported alongside
                 and decide nothing (docs/20 §2.7).
  * Power first: the pilot lives estimate sigma of the paired difference; the
                 required number of lives at 80% power for the registered 20%
                 effect is computed BEFORE any more data is gathered. If that
                 number exceeds the registered cap, the honest verdict of this
                 design is UNDETERMINABLE — never "no difference".

No candidate-mechanism change, no acceptance-criterion change, no evaluation of
the formal phase-1 artifacts: this script only continues lives from the
registered checkpoint.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.candidate import load_candidate_checkpoint  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

START_CHECKPOINT = PROJECT_ROOT / "results" / "phase2_checkpoint_v1" / "phase2_start.json"

# Registered seed bands (docs/23 §6 ledger; 410 000-410 079 live via docs/21 M011).
PROBE_SEEDS = tuple(range(410_000, 410_080))
FIDELITY_SEEDS = tuple(range(440_000, 440_080))
CONTINUATION_CLEAN_SEEDS = tuple(range(420_000, 430_000))
CONTINUATION_SWITCH_SEEDS = tuple(range(430_000, 440_000))

HORIZON = 300
SWITCH_STEPS = 15_000  # clean phase before the rule switch
TOTAL_STEPS = 30_000   # registered functional-verification budget per life


def _median_survival(videos: list[int]) -> float:
    return float(statistics.median(videos)) if videos else 0.0


def _model_state(agent) -> tuple:
    """Everything a later continuation could observe about the learned model."""
    model = agent.model
    return (
        model.version,
        model.accepted,
        model.rolled_back,
        model._fit_seen,
        model._validation_seen,
        len(model._fit_buffer),
        len(model._validation_buffer),
        agent._steps,
    )


def _probe_wave(agent, seeds, condition: str, log_dir: Path, tag: str) -> list[int]:
    """Frozen episodes on external probe worlds; returns survival steps each.

    Probes are frozen (``freeze()``), which is the docs/20 §2.6 probe state in
    substance: no refit, no refit-opportunity consumption, no buffer writes, no
    version advance — asserted below by the caller. Spatial memory is per-
    episode (``reset()``), so a probe episode cannot contaminate the life.
    """
    agent.freeze()
    survivals = []
    for seed in seeds:
        log = JsonlEventLog(log_dir / f"{tag}_{condition}_{seed}.jsonl", agent_id=tag)
        env = ViabilityEnv(perturbed_world(condition, seed))
        result = run_episode(env, agent, HORIZON, log, perturbation=condition)
        if not log.verify():
            raise SystemExit(f"probe ledger failed verification: {log_dir}/{tag}_{condition}_{seed}.jsonl")
        survivals.append(int(result.steps))
    return survivals


def run_life(pair_seed: int, arm: str, out: Path) -> dict:
    """One continuation life: clean phase, registered switch, probe waves."""
    agent = load_candidate_checkpoint(START_CHECKPOINT)
    # The formal checkpoint froze at end of phase-1 training. Continuation is
    # the life going on: learning is re-opened, and for A2 immediately paused.
    agent._learning_enabled = True
    if arm == "A2_paused":
        agent.pause_updates()
    ledger = agent.attach_update_log(
        out / f"ledger_{arm}_pair{pair_seed}.jsonl",
        life_id=f"life-1",
        arm_id=arm,
        parent_checkpoint=START_CHECKPOINT,
        mode="new",
    )

    def _worlds(band: tuple[int, ...]):
        for seed in band:
            yield make_world(seed)

    # Phase 1: clean continuation (both arms identical in world sequence).
    steps = 0
    clean_index = 0
    while steps < SWITCH_STEPS:
        config = make_world(CONTINUATION_CLEAN_SEEDS[clean_index % len(CONTINUATION_CLEAN_SEEDS)])
        clean_index += 1
        result = run_episode(ViabilityEnv(config), agent, HORIZON)
        steps += result.steps
    clean_steps = steps

    # Registered rule switch: the world now halves every step's displacement.
    switch_step = steps
    switch_index = 0
    while steps < TOTAL_STEPS:
        config = perturbed_world("p_dynamics", CONTINUATION_SWITCH_SEEDS[switch_index % len(CONTINUATION_SWITCH_SEEDS)])
        switch_index += 1
        result = run_episode(ViabilityEnv(config), agent, HORIZON)
        steps += result.steps
    learned_steps = steps

    # Endpoint probe wave (frozen) + clean-fidelity wave (reported, not judged).
    state_before = _model_state(agent)
    probe = _probe_wave(agent, PROBE_SEEDS, "p_dynamics", out, f"pair{pair_seed}_{arm}")
    fidelity = _probe_wave(agent, FIDELITY_SEEDS, "clean", out, f"pair{pair_seed}_{arm}")
    state_after = _model_state(agent)
    if state_after != state_before:
        raise SystemExit(f"probe isolation violated for pair {pair_seed} arm {arm}: {state_before} -> {state_after}")

    rows = [json.loads(line) for line in ledger.path.read_text(encoding="utf-8").splitlines()]
    updates = [row for row in rows if row["event_type"] == "model_update"]
    decisions = [row["payload"].get("decision") for row in updates]
    return {
        "pair_seed": pair_seed,
        "arm": arm,
        "clean_steps": clean_steps,
        "switch_step": switch_step,
        "total_steps": learned_steps,
        "probe_median_p_dynamics": _median_survival(probe),
        "probe_mean_p_dynamics": statistics.fmean(probe),
        "probe_median_clean": _median_survival(fidelity),
        "probe_survivals_p_dynamics": probe,
        "model_version_end": agent.model.version,
        "model_accepts_end": agent.model.accepted,
        "model_rollbacks_end": agent.model.rolled_back,
        "ledger_events": len(rows),
        "update_decisions": decisions,
        "ledger_verified": ledger.verify(),
    }


def required_lives(sigma: float, delta: float, power: float = 0.8, alpha: float = 0.05) -> int | None:
    """Lives per arm for a paired design (docs/14 §3 method).

    n = (z_{1-alpha/2} + z_power)^2 * sigma^2 / delta^2, rounded up; None when
    sigma is 0 and the point estimate already favours the full arm.
    """
    z_alpha = 1.959963984540054   # two-sided 95%
    z_power = {0.8: 0.8416212335729143, 0.9: 1.2815515655446004}[power]
    if delta <= 0:
        return None
    if sigma == 0.0:
        return 1
    return math.ceil((z_alpha + z_power) ** 2 * sigma * sigma / (delta * delta))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=6, help="lives per arm for the pilot")
    parser.add_argument(
        "--out", default=str(PROJECT_ROOT / "results" / "phase2_step_b_pilot_v1")
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="mechanical validation only: tiny bands and budgets in a smoke-tagged"
        " directory; never aggregated, never cited as evidence",
    )
    args = parser.parse_args()

    global PROBE_SEEDS, FIDELITY_SEEDS, SWITCH_STEPS, TOTAL_STEPS, HORIZON
    if args.smoke:
        if "smoke" not in Path(args.out).name:
            raise SystemExit("--smoke requires a smoke-tagged --out directory")
        PROBE_SEEDS = tuple(range(410_900, 410_903))
        FIDELITY_SEEDS = tuple(range(440_900, 440_903))
        SWITCH_STEPS = 600
        TOTAL_STEPS = 1_200
        HORIZON = 60

    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into non-empty directory {out}")
    out.mkdir(parents=True, exist_ok=True)
    if not START_CHECKPOINT.exists():
        raise SystemExit(f"formal start checkpoint missing: {START_CHECKPOINT}")

    records = []
    for pair_seed in range(args.pairs):
        for arm in ("A1_full", "A2_paused"):
            record = run_life(pair_seed, arm, out)
            records.append(record)
            print(
                f"pair {pair_seed} {arm}: probe_median(p_dynamics)="
                f"{record['probe_median_p_dynamics']:.1f}  clean={record['probe_median_clean']:.1f}"
                f"  version={record['model_version_end']}  updates={record['ledger_events'] - 1}",
                flush=True,
            )

    paired = []
    for pair_seed in range(args.pairs):
        a1 = next(r for r in records if r["pair_seed"] == pair_seed and r["arm"] == "A1_full")
        a2 = next(r for r in records if r["pair_seed"] == pair_seed and r["arm"] == "A2_paused")
        paired.append(a1["probe_median_p_dynamics"] - a2["probe_median_p_dynamics"])

    deltas = [a1["probe_median_p_dynamics"] for a1 in records if a1["arm"] == "A1_full"]
    deltas_a2 = [a2["probe_median_p_dynamics"] for a2 in records if a2["arm"] == "A2_paused"]
    mean_delta = statistics.fmean(paired) if paired else 0.0
    sd_delta = statistics.stdev(paired) if len(paired) > 1 else 0.0

    # Registered 20% effect: 20% of the A2 (no-update) arm's pilot mean.
    a2_mean = statistics.fmean(deltas_a2) if deltas_a2 else 0.0
    effect_target = 0.20 * a2_mean
    n_required = required_lives(sd_delta, effect_target) if effect_target > 0 else None

    summary = {
        "protocol": {
            "start_checkpoint": str(START_CHECKPOINT.relative_to(PROJECT_ROOT)),
            "start_checkpoint_sha256": hashlib.sha256(START_CHECKPOINT.read_bytes()).hexdigest(),
            "arms": ["A1_full", "A2_paused"],
            "clean_band": list(CONTINUATION_CLEAN_SEEDS[:1]) + ["...", CONTINUATION_CLEAN_SEEDS[-1]],
            "switch_band": list(CONTINUATION_SWITCH_SEEDS[:1]) + ["...", CONTINUATION_SWITCH_SEEDS[-1]],
            "probe_seeds": [PROBE_SEEDS[0], PROBE_SEEDS[-1]],
            "fidelity_seeds": [FIDELITY_SEEDS[0], FIDELITY_SEEDS[-1]],
            "horizon": HORIZON,
            "clean_steps": SWITCH_STEPS,
            "total_steps": TOTAL_STEPS,
            "pairs": args.pairs,
            "unit": "life",
            "switch": "clean -> p_dynamics (docs/20 v1.3 §2.3)",
        },
        "lives": records,
        "paired_delta_probe_median": {
            "values": paired,
            "mean": mean_delta,
            "sd": sd_delta,
        },
        "power": {
            "a2_mean_probe_median": a2_mean,
            "registered_effect_20pct": effect_target,
            "sd_paired_delta": sd_delta,
            "required_lives_per_arm_at_80pct": n_required,
            "registered_cap_lives_per_arm": 20,
            "verdict_if_over_cap": "UNDETERMINABLE under this design (docs/20 §2.4)",
        },
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary["paired_delta_probe_median"], ensure_ascii=False, indent=2))
    print(json.dumps(summary["power"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
