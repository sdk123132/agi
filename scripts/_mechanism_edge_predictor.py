"""Mechanism-edge predictor: uses environment equations directly, no learning.

This script builds a simple predictor that uses the known mechanism equations
for FORAGE, MOVE, and REST actions. It does NOT learn from data — it just
applies the equations.

Purpose: verify that mechanism equations can serve as a practical predictor,
independent of the chain's interval-based approach.

Compares:
1. Mechanism predictor accuracy
2. Chain v0.3 accuracy
3. Oracle accuracy (upper bound)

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
    """Predict energy delta for MOVE."""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = max(0.0, energy_after_passive - MOVE_ENERGY_COST)
    return final_energy - pre_energy


def predict_rest(pre_energy: float) -> float:
    """Predict energy delta for REST."""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = min(MAX_ENERGY, energy_after_passive + REST_ENERGY_GAIN)
    return final_energy - pre_energy


def predict_forage(pre_energy: float, visible_resources: list[dict],
                   agent_pos: tuple[float, float]) -> float | None:
    """Predict energy delta for FORAGE.
    
    Returns None if no candidate resource in range.
    """
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    
    candidates = [
        r for r in visible_resources
        if r["remaining_energy"] > 0
        and distance(agent_pos, (r["x"], r["y"])) <= INTERACTION_RADIUS
    ]
    
    if not candidates:
        return None
    
    nearest = min(candidates, key=lambda r: distance(agent_pos, (r["x"], r["y"])))
    gained = min(FORAGE_GAIN_CAP, nearest["remaining_energy"],
                 MAX_ENERGY - energy_after_passive)
    gained = max(0.0, gained)
    
    return gained - PASSIVE_ENERGY_COST


def main():
    artifact = "chain_certify_2190000_v030_full_20261112.json"
    payload = json.loads((ROOT / "results" / artifact).read_text(encoding="utf-8"))
    chain, refusal = chain_from(payload, tolerant=True)
    
    # Collect all validation transitions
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
    mech_correct = 0
    mech_abstain = 0
    mech_wrong = 0
    
    chain_correct = 0
    chain_abstain = 0
    chain_wrong = 0
    
    for tr in transitions:
        observed = tr["observed_delta"]
        action_kind = tr["action_kind"]
        
        # Mechanism predictor
        if action_kind == "move":
            mech_pred = predict_move(tr["pre_energy"])
        elif action_kind == "rest":
            mech_pred = predict_rest(tr["pre_energy"])
        elif action_kind == "forage":
            mech_pred = predict_forage(
                tr["pre_energy"],
                tr["visible_resources"],
                tr["agent_pos"]
            )
        else:
            mech_pred = None
        
        if mech_pred is None:
            mech_abstain += 1
        elif abs(mech_pred - observed) < 1e-6:
            mech_correct += 1
        else:
            mech_wrong += 1
        
        # Chain predictor
        obs = Observation(
            position=(0, 0),  # dummy
            energy=tr["pre_energy"],
            integrity=0.0,  # dummy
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
    total_answered_mech = total - mech_abstain
    total_answered_chain = total - chain_abstain
    
    report = {
        "artifact": artifact,
        "device": payload.get("device"),
        "total_transitions": total,
        "mechanism_predictor": {
            "correct": mech_correct,
            "wrong": mech_wrong,
            "abstain": mech_abstain,
            "answered": total_answered_mech,
            "accuracy": round(mech_correct / total_answered_mech, 4) if total_answered_mech else None,
            "coverage": round(total_answered_mech / total, 4) if total else None,
        },
        "chain_predictor": {
            "correct": chain_correct,
            "wrong": chain_wrong,
            "abstain": chain_abstain,
            "answered": total_answered_chain,
            "accuracy": round(chain_correct / total_answered_chain, 4) if total_answered_chain else None,
            "coverage": round(total_answered_chain / total, 4) if total else None,
        },
    }
    
    print(f"=== {artifact}  [{payload.get('device')}]")
    print(f"\n总转移数: {total}")
    
    print(f"\n机制方程预测器:")
    print(f"  答对: {mech_correct}")
    print(f"  答错: {mech_wrong}")
    print(f"  弃权: {mech_abstain}")
    print(f"  回答率: {report['mechanism_predictor']['coverage']}")
    print(f"  准确率: {report['mechanism_predictor']['accuracy']}")
    
    print(f"\n链预测器 (v0.3):")
    print(f"  答对: {chain_correct}")
    print(f"  答错: {chain_wrong}")
    print(f"  弃权: {chain_abstain}")
    print(f"  回答率: {report['chain_predictor']['coverage']}")
    print(f"  准确率: {report['chain_predictor']['accuracy']}")
    
    # Per-action breakdown
    print(f"\n按动作分类:")
    for action_kind in ["move", "rest", "forage"]:
        action_transitions = [tr for tr in transitions if tr["action_kind"] == action_kind]
        action_total = len(action_transitions)
        
        # Mechanism
        action_mech_correct = 0
        action_mech_abstain = 0
        for tr in action_transitions:
            if action_kind == "move":
                pred = predict_move(tr["pre_energy"])
            elif action_kind == "rest":
                pred = predict_rest(tr["pre_energy"])
            else:
                pred = predict_forage(tr["pre_energy"], tr["visible_resources"], tr["agent_pos"])
            
            if pred is not None and abs(pred - tr["observed_delta"]) < 1e-6:
                action_mech_correct += 1
            elif pred is None:
                action_mech_abstain += 1
        
        # Chain
        action_chain_correct = 0
        action_chain_abstain = 0
        for tr in action_transitions:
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
            action_type = action_type_map[action_kind]
            chain_pred = chain.predict(obs, action_type)
            if chain_pred is None:
                action_chain_abstain += 1
            elif chain_pred.effect.holds(tr["observed_delta"], 0.0):
                action_chain_correct += 1
        
        print(f"  {action_kind:8s}: 总{action_total:5d} | "
              f"机制答对{action_mech_correct:5d} 弃权{action_mech_abstain:5d} | "
              f"链答对{action_chain_correct:5d} 弃权{action_chain_abstain:5d}")
    
    dest = ROOT / "results" / "mechanism_vs_chain_predictor_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nout: {dest.name}")


if __name__ == "__main__":
    main()
