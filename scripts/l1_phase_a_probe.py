"""Phase A of docs/109: instrument calibration for the G0-G4 battery.

Phase A is a NEGATIVE control (docs/109 §5.1). Three arms, all run on the
frozen v0.11:

  arm 0  baseline      : no internal predictor at all
  arm A  negative ctrl : predictor P runs and is recorded, but the decision
                         does NOT read it  -> focus must be IDENTICAL to arm 0
  arm B  positive ctrl : predictor P runs AND the decision reads it (the one
                         line switch `follow_self_pred`) -> focus must DIFFER

Arm A proves the D statistic has no false positives (a bug that corrupted the
agent state would show up as spurious disagreement). Arm B proves the
instrument is powered (D == 0 everywhere would also be consistent with a
broken measurement). Without arm B, arm A's D == 0 means nothing.

The three arms are compared on the same world, the same seed and therefore the
same random stream. Nothing here changes the baseline: the default branch of
CuriosityAgent still reproduces v0.11 (verified separately).

Also exercised: the event-log schema (docs/109 §2.2) and the new focus_replay
checker, on a real episode log.

Run: .venv\\Scripts\\python.exe scripts\\l1_phase_a_probe.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.focus_replay import (  # noqa: E402
    episode_log_payloads, focus_replay, reset_payload,
)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True

# Calibration scale (NOT the registered 240-pair judgement scale, which is
# reserved for phase B). docs/109 §5.1 fixes the criteria, not this count.
CONDS = ("clean", "p_body", "p_vision")
SEEDS_PER_COND = 8
LOG_LIVES = 3


def make_predictor(window: int = 8):
    """The internal predictor P (docs/109 §2.1).

    Reads only the agent's own history: the last W focus entries and the
    currently known entities. It is a pure function of the agent state, draws
    no external randomness, and its parameters are fixed.
    """
    def predictor(agent):
        history = agent.focus_hist[-window:]
        if not history:
            return {"branch": "rest", "target_id": None}
        previous = history[-1]
        branch = previous["branch"]
        target = previous["target_id"]
        position = agent.prev_pos or (0.0, 0.0)
        if branch == "target_chain":
            memory = agent.ents.get(target) if target else None
            if memory is None or target in agent.depleted or memory["rem"] <= 0:
                best = None
                for eid, ent in agent.ents.items():
                    if eid in agent.depleted or ent["rem"] <= 0:
                        continue
                    d = math.hypot(ent["x"] - position[0], ent["y"] - position[1])
                    if best is None or d < best[0]:
                        best = (d, eid)
                target = best[1] if best else None
        else:
            target = None
        return {"branch": branch, "target_id": target}
    return predictor


def run_life(cond: str, seed: int, hook=None, follow: bool = False,
             log: JsonlEventLog | None = None):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, self_predict_hook=hook,
                            follow_self_pred=follow)
    agent.reset()
    observation = env.reset()
    if log is not None:
        log.append("reset", 0,
                   reset_payload(seed, observation, agent.name, cond,
                                 getattr(agent, "version", "unknown")))
    focus_trail = []
    for step in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        focus = agent.last_focus or {}
        focus_trail.append((focus.get("branch"), focus.get("target_id")))
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        if log is not None:
            log.append("step", step + 1,
                       episode_log_payloads(env, observation, action, result,
                                            agent, step))
        observation = result.observation
    return focus_trail, agent


def disagreement(left, right) -> float:
    """D: per-step disagreement rate. The tail (one arm dying earlier) counts
    as disagreement; the denominator is the LONGER trail (docs/110 records
    this implementation detail; the registered threshold is unchanged)."""
    n = min(len(left), len(right))
    differing = sum(1 for i in range(n) if left[i] != right[i])
    tail = abs(len(left) - len(right))
    return (differing + tail) / max(len(left), len(right), 1)


def main() -> None:
    predictor = make_predictor()
    rows = []
    d_neg = []
    d_pos = []
    logs = []
    for cond in CONDS:
        band = list(SEED_BANDS[cond])[:SEEDS_PER_COND]
        for seed in band:
            base, _ = run_life(cond, seed)
            neg, _ = run_life(cond, seed, hook=predictor, follow=False)
            pos, _ = run_life(cond, seed, hook=predictor, follow=True)
            d_n = disagreement(neg, base)
            d_p = disagreement(pos, base)
            d_neg.append(d_n)
            d_pos.append(d_p)
            rows.append({"cond": cond, "seed": seed,
                         "steps_base": len(base), "steps_neg": len(neg),
                         "steps_pos": len(pos),
                         "D_negative_control": round(d_n, 6),
                         "D_positive_control": round(d_p, 6)})
            if len(logs) < LOG_LIVES:
                path = ROOT / "results" / "l1_phase_a_logs" / f"{cond}_{seed}.jsonl"
                path.parent.mkdir(parents=True, exist_ok=True)
                log = JsonlEventLog(path)
                run_life(cond, seed, hook=predictor, follow=False, log=log)
                logs.append(path)

    neg_all_zero = all(d == 0.0 for d in d_neg)
    pos_all_positive = all(d > 0.0 for d in d_pos)

    print(f"lives: {len(rows)}  (3 conditions x {SEEDS_PER_COND} seeds)")
    print(f"NEGATIVE control  D == 0 for every life : {neg_all_zero}"
          f"   (max D = {max(d_neg):.6f})")
    print(f"POSITIVE control  D >  0 for every life : {pos_all_positive}"
          f"   (min D = {min(d_pos):.6f}, mean = "
          f"{sum(d_pos)/len(d_pos):.4f})")

    print("\n--- event log + focus_replay (docs/109 §2.2) ---")
    replays = []
    for path in logs:
        recorded = [r["payload"].get("self_prediction")
                    for r in JsonlEventLog(path).read()[1:]
                    if r["event_type"] == "step"]

        def factory(cfg, preds, _p=recorded):
            def hook(_agent):
                index = len(getattr(factory, "_used", []))
                factory._used = getattr(factory, "_used", []) + [1]
                return preds[index] if index < len(preds) else None
            return CuriosityAgent(cfg, plan=True, self_predict_hook=hook,
                                  follow_self_pred=False)

        report = focus_replay(path, factory)
        replays.append(report)
        print(f"  {path.name}: chain={report['chain_verified']} "
              f"steps={report['steps']} focus_checked={report['focus_checked']} "
              f"reproduced={report['reproduced']}"
              + (f"  mismatches={report['mismatches'][:2]}"
                 if report["mismatches"] else ""))

    out = ROOT / "results" / "l1_phase_a_probe.json"
    out.write_text(json.dumps({
        "version": "phase-A-instrument-calibration",
        "note": "calibration scale, not the registered 240-pair judgement",
        "conditions": list(CONDS), "seeds_per_condition": SEEDS_PER_COND,
        "negative_control_all_zero": neg_all_zero,
        "positive_control_all_positive": pos_all_positive,
        "D_negative_max": round(max(d_neg), 6),
        "D_positive_min": round(min(d_pos), 6),
        "D_positive_mean": round(sum(d_pos) / len(d_pos), 6),
        "replays": replays,
        "rows": rows,
    }, indent=2))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
