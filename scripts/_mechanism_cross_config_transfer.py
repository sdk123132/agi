"""Cross-configuration transfer test: make_world → sparse_short6.

Tests whether mechanism parameters learned from make_world (band 2193000) can
predict transitions in sparse_short6 worlds (different sensor radius and resource
density) without re-learning.

This is a stronger test than docs/950 (which tested same-config transfer between
bands 2193000 and 2194000). If parameters transfer across configurations, it proves
they capture world-structure knowledge, not just overfit to one configuration.

Usage:
  .venv/Scripts/python.exe scripts/_mechanism_cross_config_transfer.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import (
    ChainLearner, ChainObserver, ChainAgent, MechLearner, Transition,
    transitions_from_log,
)
from viability_agi.chain.mechanism import evaluate, holds, width
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import run_episode
from viability_agi.event_log import JsonlEventLog
from viability_agi.perturbations import transfer_world

TOL = 1e-9


def run_sparse_short6_world(seed: int, learner: ChainLearner, log_dir: Path,
                            horizon: int = 300):
    """Run one sparse_short6 world and collect transitions."""
    config = transfer_world("sparse_short6", seed)
    env = ViabilityEnv(config)
    
    log_path = log_dir / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    agent = ChainAgent(learner, mode="probe", seed=seed)
    observer = ChainObserver(learner, log_path, role="validation")
    
    result = run_episode(env, agent, horizon=horizon, log=log,
                        transition_observer=observer)
    
    transitions = list(transitions_from_log(log_path))
    return transitions, result


def mech_score(learner: MechLearner, transitions: list[Transition]) -> dict:
    """Score mechanism predictions on transitions."""
    errors, coverage, total_width, points = 0, 0, 0.0, 0
    per_action = {}
    
    for t in transitions:
        b = learner.predict(t.pre, t.action)
        if b is None:
            continue
        coverage += 1
        w = width(b)
        total_width += w
        points += (w <= TOL)
        ok = holds(b, t.post)
        errors += (not ok)
        
        d = per_action.setdefault(t.action.kind.value, {"n": 0, "wrong": 0})
        d["n"] += 1
        d["wrong"] += (not ok)
    
    return {
        "coverage": coverage,
        "correct": coverage - errors,
        "errors": errors,
        "width": total_width,
        "mean_width": total_width / max(1, coverage),
        "point_fraction": points / max(1, coverage),
        "per_action": per_action,
    }


def main():
    print("=" * 70)
    print("Cross-configuration transfer test: make_world → sparse_short6")
    print("=" * 70)
    
    # Load learned MechLearner from band 2193000
    main_band_result = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
    if not main_band_result.exists():
        print(f"ERROR: {main_band_result} not found")
        print("Please run chain_mech_certify.py first to generate band 2193000 results")
        sys.exit(1)
    
    print(f"\nLoading learner from {main_band_result.name}...")
    with open(main_band_result, encoding="utf-8") as f:
        data = json.load(f)
    carried_learner = MechLearner.from_dict(data["learner"])
    print(f"Loaded learner with {len(carried_learner.mechanisms())} mechanisms")
    
    # Run sparse_short6 worlds using ChainLearner (v0.3) to generate trajectories
    n_worlds = 20  # Small probe, not full certification
    seeds = list(range(2200000, 2200000 + n_worlds))
    
    log_dir = ROOT / "logs" / "cross_config_test"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\nRunning {n_worlds} sparse_short6 worlds (seeds {seeds[0]}-{seeds[-1]})...")
    print("Using ChainLearner (v0.3) to generate trajectories...")
    
    base_learner = ChainLearner(vocabulary="full")
    all_transitions = []
    
    for i, seed in enumerate(seeds):
        transitions, result = run_sparse_short6_world(seed, base_learner, log_dir)
        all_transitions.extend(transitions)
        if (i + 1) % 5 == 0:
            print(f"  [{i+1}/{n_worlds}] seed {seed}: {len(transitions)} transitions, "
                  f"survived={result.survived}, steps={result.steps}")
    
    print(f"\nTotal transitions collected: {len(all_transitions)}")
    
    # Score carried parameters (no re-learning)
    print("\nScoring carried parameters (no re-learning on sparse_short6)...")
    carried_score = mech_score(carried_learner, all_transitions)
    print(f"  Coverage: {carried_score['coverage']}")
    print(f"  Correct: {carried_score['correct']}/{carried_score['coverage']} "
          f"({100*carried_score['correct']/max(1,carried_score['coverage']):.1f}%)")
    print(f"  Errors: {carried_score['errors']}")
    print(f"  Point fraction: {carried_score['point_fraction']:.3f}")
    print(f"  Mean width: {carried_score['mean_width']:.3f}")
    
    # Now create a fresh MechLearner and re-learn on sparse_short6 transitions
    print("\nRe-learning on sparse_short6 transitions (fresh arm)...")
    fresh_learner = MechLearner()
    for t in all_transitions:
        fresh_learner.observe_fit(t)
    fresh_learner.revise()
    
    fresh_score = mech_score(fresh_learner, all_transitions)
    print(f"  Coverage: {fresh_score['coverage']}")
    print(f"  Correct: {fresh_score['correct']}/{fresh_score['coverage']} "
          f"({100*fresh_score['correct']/max(1,fresh_score['coverage']):.1f}%)")
    print(f"  Errors: {fresh_score['errors']}")
    print(f"  Point fraction: {fresh_score['point_fraction']:.3f}")
    print(f"  Mean width: {fresh_score['mean_width']:.3f}")
    
    # Calculate transfer ratio
    transfer_ratio = carried_score['correct'] / max(1, fresh_score['correct'])
    print(f"\n{'='*70}")
    print(f"Transfer ratio: {transfer_ratio:.4f} ({transfer_ratio*100:.2f}%)")
    print(f"  Carried: {carried_score['correct']}/{carried_score['coverage']}")
    print(f"  Fresh:   {fresh_score['correct']}/{fresh_score['coverage']}")
    print(f"  Difference: {fresh_score['correct'] - carried_score['correct']} errors")
    
    # Per-action breakdown
    print(f"\nPer-action breakdown:")
    for action in ["forage", "move", "rest", "sense"]:
        c = carried_score['per_action'].get(action, {"n": 0, "wrong": 0})
        f = fresh_score['per_action'].get(action, {"n": 0, "wrong": 0})
        print(f"  {action:8s}: carried {c['n']-c['wrong']}/{c['n']}, "
              f"fresh {f['n']-f['wrong']}/{f['n']}")
    
    # Save result
    result = {
        "probe": "cross_configuration_transfer",
        "source_config": "make_world (band 2193000)",
        "target_config": "sparse_short6",
        "n_worlds": n_worlds,
        "n_transitions": len(all_transitions),
        "carried": carried_score,
        "fresh": fresh_score,
        "transfer_ratio": transfer_ratio,
        "verdict": "cross_config_transfer_success" if transfer_ratio >= 0.95 else
                   "cross_config_transfer_partial" if transfer_ratio >= 0.80 else
                   "cross_config_transfer_failed",
    }
    
    out_path = ROOT / "results/chain_mech_cross_config_transfer_20261112.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    
    print(f"\nResult saved to {out_path}")
    print(f"Verdict: {result['verdict']}")
    
    return result


if __name__ == "__main__":
    main()
