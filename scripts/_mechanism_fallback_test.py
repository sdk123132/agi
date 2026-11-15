"""Test: can we improve mechanism coverage by handling abstentions?

The mechanism predictor abstains on FORAGE when no resource is in range.
But we know what happens in that case: the agent just pays the passive cost.

This script tests a "mechanism + fallback" predictor:
1. If mechanism can predict, use it (99.4% accuracy)
2. If mechanism abstains (no candidate), predict "forage failure" (delta = -1.0)

Compares:
- Mechanism only
- Mechanism + fallback
- Chain v0.3

Read-only on results/ and logs/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from _chain_loo_recompute import chain_from  # noqa: E402
from viability_agi.chain.types import ActionType  # noqa: E402
from viability_agi.environment import Observation, ObservedEntity  # noqa: E402

MAX_ENERGY = 100.0
PASSIVE_ENERGY_COST = 1.0
MOVE_ENERGY_COST = 1.5
REST_ENERGY_GAIN = 0.0
FORAGE_GAIN_CAP = 25.0
INTERACTION_RADIUS = 1.0


def distance(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5


def predict_move(pre_energy: float) -> float:
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = max(0.0, energy_after_passive - MOVE_ENERGY_COST)
    return final_energy - pre_energy


def predict_rest(pre_energy: float) -> float:
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = min(MAX_ENERGY, energy_after_passive + REST_ENERGY_GAIN)
    return final_energy - pre_energy


def predict_forage(pre_energy: float, visible_resources: list[dict],
                   agent_pos: tuple[float, float]) -> tuple[float | None, bool]:
    """Predict FORAGE delta.
    
    Returns (prediction, is_fallback).
    If no candidate in range, returns (-PASSIVE_ENERGY_COST, True).
    """
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    
    candidates = [
        r for r in visible_resources
        if r["remaining_energy"] > 0
        and distance(agent_pos, (r["x"], r["y"])) <= INTERACTION_RADIUS
    ]
    
    if not candidates:
        # Fallback: forage failure, just pay passive cost
        return -PASSIVE_ENERGY_COST, True
    
    nearest = min(candidates, key=lambda r: distance(agent_pos, (r["x"], r["y"])))
    gained = min(FORAGE_GAIN_CAP, nearest["remaining_energy"],
                 MAX_ENERGY - energy_after_passive)
    gained = max(0.0, gained)
    
    return gained - PASSIVE_ENERGY_COST, False


def main():
    artifact = "chain_certify_2190000_v030_full_20261112.json"
    payload = json.loads((ROOT / "results" / artifact).read_text(encoding="utf-8"))
    chain, refusal = chain_from(payload, tolerant=True)
    
    transitions = []
    for life in payload["lives"]:
        if life["role"] != "validation":
            continue
        log = ROOT / life["log"]
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        
        for prev, rec in zip(records, records[1:]):
            if rec["event_type"] != "step":
                continue
            
            action = rec["payload"]["action"]
            pre_obs = prev["payload"]["observation"]
            post_obs = rec["payload"]["observation"]
            delta_energy = post_obs["energy"] - pre_obs["energy"]
            
            transitions.append({
                "action_kind": action["kind"],
                "agent_pos": tuple(pre_obs["position"]),
                "pre_energy": pre_obs["energy"],
                "visible_resources": pre_obs["visible_resources"],
                "observed_delta": delta_energy,
            })
    
    # Test three predictors
    mech_only_correct = 0
    mech_only_abstain = 0
    mech_only_wrong = 0
    
    mech_fallback_correct = 0
    mech_fallback_abstain = 0
    mech_fallback_wrong = 0
    mech_fallback_used = 0
    
    chain_correct = 0
    chain_abstain = 0
    chain_wrong = 0
    
    for tr in transitions:
        observed = tr["observed_delta"]
        action_kind = tr["action_kind"]
        
        # Mechanism only (no fallback)
        if action_kind == "move":
            mech_pred = predict_move(tr["pre_energy"])
        elif action_kind == "rest":
            mech_pred = predict_rest(tr["pre_energy"])
        elif action_kind == "forage":
            energy_after_passive = max(0.0, tr["pre_energy"] - PASSIVE_ENERGY_COST)
            candidates = [
                r for r in tr["visible_resources"]
                if r["remaining_energy"] > 0
                and distance(tr["agent_pos"], (r["x"], r["y"])) <= INTERACTION_RADIUS
            ]
            if not candidates:
                mech_pred = None
            else:
                nearest = min(candidates, key=lambda r: distance(tr["agent_pos"], (r["x"], r["y"])))
                gained = min(FORAGE_GAIN_CAP, nearest["remaining_energy"],
                            MAX_ENERGY - energy_after_passive)
                gained = max(0.0, gained)
                mech_pred = gained - PASSIVE_ENERGY_COST
        else:
            mech_pred = None
        
        if mech_pred is None:
            mech_only_abstain += 1
        elif abs(mech_pred - observed) < 1e-6:
            mech_only_correct += 1
        else:
            mech_only_wrong += 1
        
        # Mechanism + fallback
        if action_kind == "move":
            mech_fb_pred = predict_move(tr["pre_energy"])
            is_fallback = False
        elif action_kind == "rest":
            mech_fb_pred = predict_rest(tr["pre_energy"])
            is_fallback = False
        elif action_kind == "forage":
            mech_fb_pred, is_fallback = predict_forage(
                tr["pre_energy"],
                tr["visible_resources"],
                tr["agent_pos"]
            )
        else:
            mech_fb_pred = None
            is_fallback = False
        
        if is_fallback:
            mech_fallback_used += 1
        
        if mech_fb_pred is None:
            mech_fallback_abstain += 1
        elif abs(mech_fb_pred - observed) < 1e-6:
            mech_fallback_correct += 1
        else:
            mech_fallback_wrong += 1
        
        # Chain
        obs = Observation(
            position=(0, 0),
            energy=tr["pre_energy"],
            integrity=0.0,
            step=0,
            alive=True,
            visible_resources=tuple(
                ObservedEntity(r["entity_id"], r["kind"], r["x"], r["y"], r["remaining_energy"])
                for r in tr["visible_resources"]
            ),
            visible_hazards=(),
        )
        
        action_type_map = {
            "move": ActionType.MOVE,
            "rest": ActionType.REST,
            "forage": ActionType.FORAGE,
        }
        action_type = action_type_map.get(action_kind)
        
        if action_type is None:
            chain_abstain += 1
        else:
            chain_pred = chain.predict(obs, action_type)
            if chain_pred is None:
                chain_abstain += 1
            elif chain_pred.effect.holds(observed, 0.0):
                chain_correct += 1
            else:
                chain_wrong += 1
    
    total = len(transitions)
    
    report = {
        "artifact": artifact,
        "device": payload.get("device"),
        "total_transitions": total,
        "mechanism_only": {
            "correct": mech_only_correct,
            "wrong": mech_only_wrong,
            "abstain": mech_only_abstain,
            "accuracy": round(mech_only_correct / (total - mech_only_abstain), 4) 
                       if (total - mech_only_abstain) else None,
            "coverage": round((total - mech_only_abstain) / total, 4) if total else None,
        },
        "mechanism_with_fallback": {
            "correct": mech_fallback_correct,
            "wrong": mech_fallback_wrong,
            "abstain": mech_fallback_abstain,
            "fallback_used": mech_fallback_used,
            "accuracy": round(mech_fallback_correct / (total - mech_fallback_abstain), 4)
                       if (total - mech_fallback_abstain) else None,
            "coverage": round((total - mech_fallback_abstain) / total, 4) if total else None,
        },
        "chain_v03": {
            "correct": chain_correct,
            "wrong": chain_wrong,
            "abstain": chain_abstain,
            "accuracy": round(chain_correct / (total - chain_abstain), 4)
                       if (total - chain_abstain) else None,
            "commanded": round((total - chain_abstain) / total, 4) if total else None,
        },
    }
    
    print(f"=== {artifact}  [{payload.get('device')}]")
    print(f"\n总转移数: {total}")
    
    print(f"\n机制预测器（无回退）:")
    print(f"  答对: {mech_only_correct} ({mech_only_correct/total*100:.1f}%)")
    print(f"  答错: {mech_only_wrong} ({mech_only_wrong/total*100:.1f}%)")
    print(f"  弃权: {mech_only_abstain} ({mech_only_abstain/total*100:.1f}%)")
    print(f"  准确率: {report['mechanism_only']['accuracy']}")
    print(f"  覆盖率: {report['mechanism_only']['coverage']}")
    
    print(f"\n机制预测器（带回退）:")
    print(f"  答对: {mech_fallback_correct} ({mech_fallback_correct/total*100:.1f}%)")
    print(f"  答错: {mech_fallback_wrong} ({mech_fallback_wrong/total*100:.1f}%)")
    print(f"  弃权: {mech_fallback_abstain} ({mech_fallback_abstain/total*100:.1f}%)")
    print(f"  回退使用: {mech_fallback_used} 次")
    print(f"  准确率: {report['mechanism_with_fallback']['accuracy']}")
    print(f"  覆盖率: {report['mechanism_with_fallback']['coverage']}")
    
    print(f"\n链预测器 (v0.3):")
    print(f"  答对: {chain_correct} ({chain_correct/total*100:.1f}%)")
    print(f"  答错: {chain_wrong} ({chain_wrong/total*100:.1f}%)")
    print(f"  弃权: {chain_abstain} ({chain_abstain/total*100:.1f}%)")
    print(f"  准确率: {report['chain_v03']['accuracy']}")
    print(f"  覆盖率: {report['chain_v03']['commanded']}")
    
    dest = ROOT / "results" / "mechanism_fallback_vs_chain_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nout: {dest.name}")


if __name__ == "__main__":
    main()
