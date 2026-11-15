"""Does G1 (no fixed point, no short cycle) pass for the WRONG reasons?

docs/112 established that the inertial predictor always converges to a fixed
point, so G1 failed. The obvious repair is a predictor with historical depth
that emits something NEW each step. But a predictor like "emit the k-th
candidate, k = step count" passes G1 literally while being nothing but a
counter — it would be a false positive.

This probe therefore measures, for each predictor:

  1. G1 literally  : fixed point? short cycle (<= 8)? (64 iterations, 3 starts)
  2. G1 with a guard: can a SHORTER description predict the prediction
     sequence? The guard is the G4 idea applied to the predictor itself — if a
     positional/counter model nails the sequence, the "novelty" is bookkeeping
     and G1's pass is an artefact.

Predictors under test:
  inertial : extend the previous branch, retarget to the nearest entity
             (docs/111) — depth 1
  counter  : emit the k-th candidate in a fixed order, k = iteration count
             — unbounded novelty, but pure bookkeeping
  strided  : like counter but never repeats a target (monotone novelty)

Run: .venv\\Scripts\\python.exe scripts\\l1_predictor_probe.py
"""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.l1_phase_a_probe import make_predictor  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

_PLAN[0] = True

ITERATIONS = 64
FIXED_RUN = 4
MAX_CYCLE = 8
COND_BANDS = {"clean": 2_200_000, "p_body": 2_202_000, "p_vision": 2_204_000}
PER_COND = 4


def _candidates(agent):
    pos = agent.prev_pos or (0.0, 0.0)
    items = []
    for eid, m in agent.ents.items():
        if eid in agent.depleted or m["rem"] <= 0:
            continue
        d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
        items.append((round(d, 3), eid))
    items.sort()
    return [eid for _, eid in items]


def make_counter_predictor(unique: bool = False):
    """k-th candidate, k = number of entries in the focus history."""
    def predictor(agent):
        cands = _candidates(agent)
        if not cands:
            return {"branch": "rest", "target_id": None}
        k = len(agent.focus_hist)
        if unique:
            used = {f.get("target_id") for f in agent.focus_hist}
            pool = [c for c in cands if c not in used] or cands
        else:
            pool = cands
        return {"branch": "target_chain", "target_id": pool[k % len(pool)]}
    return predictor


def iterate(agent, predictor, start_branch):
    probe = copy.deepcopy(agent)
    probe.focus_hist = [{"branch": start_branch, "target_id": None}]
    seq = []
    for _ in range(ITERATIONS):
        prediction = predictor(probe)
        probe.focus_hist.append(dict(prediction))
        seq.append((prediction.get("branch"), prediction.get("target_id")))
    return seq


def fixed_point(seq) -> bool:
    return any(len(set(seq[i:i + FIXED_RUN])) == 1
               for i in range(len(seq) - FIXED_RUN + 1))


def short_cycle(seq) -> bool:
    for period in range(1, MAX_CYCLE + 1):
        if len(seq) > 2 * period and seq[-period:] == seq[-2 * period:-period]:
            return True
    return False


def positional_accuracy(seq) -> float:
    """Can a SHORTER description predict the sequence? The positional model
    knows the fixed ordering and the step index; if it nails the sequence, the
    novelty is bookkeeping."""
    hits = 0
    total = 0
    order = []
    for i in range(len(seq) - 1):
        candidate = seq[i][1]
        if candidate not in order:
            order.append(candidate)
        total += 1
        # the positional model predicts "the next one in the fixed order"
        predicted = order[(order.index(candidate) + 1) % len(order)]
        hits += int(predicted == seq[i + 1][1])
    return hits / max(1, total)


def repeat_rate(seq) -> float:
    return 1.0 - len(set(seq)) / max(1, len(seq))


def main() -> None:
    predictors = {
        "inertial": make_predictor(),
        "counter": make_counter_predictor(unique=False),
        "strided": make_counter_predictor(unique=True),
    }
    starts = ("rest", "target_chain", "target_frontier")
    report = {}
    for name, predictor in predictors.items():
        cases = []
        for cond, base in COND_BANDS.items():
            for k in range(PER_COND):
                seed = base + k
                cfg = perturbed_world(cond, seed)
                env = ViabilityEnv(cfg)
                agent = CuriosityAgent(cfg, plan=True)
                agent.reset()
                observation = env.reset()
                for _ in range(60):
                    if not observation.alive:
                        break
                    action = agent.act(observation)
                    result = env.step(action)
                    agent.learn_step(action, result.info, result.observation)
                    observation = result.observation
                for start in starts:
                    seq = iterate(agent, predictor, start)
                    cases.append({
                        "cond": cond, "seed": seed, "start": start,
                        "fixed_point": fixed_point(seq),
                        "short_cycle": short_cycle(seq),
                        "distinct": len(set(seq)),
                        "repeat_rate": round(repeat_rate(seq), 4),
                        "positional_accuracy": round(positional_accuracy(seq), 4),
                    })
        g1_pass = [c for c in cases
                   if not c["fixed_point"] and not c["short_cycle"]]
        guarded = [c for c in g1_pass if c["positional_accuracy"] < 0.80]
        report[name] = {
            "cases": len(cases),
            "g1_literal_pass": len(g1_pass),
            "g1_pass_after_guard": len(guarded),
            "mean_distinct": round(sum(c["distinct"] for c in cases) / len(cases), 2),
            "mean_positional_accuracy":
                round(sum(c["positional_accuracy"] for c in cases) / len(cases), 4),
            "examples": cases[:3],
        }
        print(f"{name:10s} cases={len(cases):3d}  G1 literal pass={len(g1_pass):3d}"
              f"  after guard={len(guarded):3d}  "
              f"mean distinct={report[name]['mean_distinct']:6.2f}  "
              f"positional accuracy={report[name]['mean_positional_accuracy']:.4f}")

    print("\nReading: a predictor that passes G1 but is predicted almost perfectly")
    print("by a shorter description has produced bookkeeping novelty, not")
    print("generation. G1 therefore needs G4's idea as a guard, not on its own.")
    out = ROOT / "results" / "l1_predictor_probe.json"
    out.write_text(json.dumps({
        "version": "g1-false-positive-probe",
        "iterations": ITERATIONS, "max_cycle": MAX_CYCLE,
        "guard_threshold_positional_accuracy": 0.80,
        "predictors": report,
    }, indent=2))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
