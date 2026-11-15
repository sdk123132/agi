"""Mechanism probe for MOVE and REST actions.

Tests whether the mechanism equations for move and rest predict validation transitions exactly.

MOVE mechanism:
  energy_after_passive = max(0, pre_energy - passive_cost)
  final_energy = max(0, energy_after_passive - move_cost)
  observed_delta = final_energy - pre_energy

REST mechanism:
  energy_after_passive = max(0, pre_energy - passive_cost)
  final_energy = min(max_energy, energy_after_passive + rest_gain)
  observed_delta = final_energy - pre_energy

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

MAX_ENERGY = 100.0
PASSIVE_ENERGY_COST = 1.0
MOVE_ENERGY_COST = 1.5
REST_ENERGY_GAIN = 0.0
TOL = 1e-6


def predict_move_delta(pre_energy: float) -> float:
    """Predict energy delta for MOVE action."""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = max(0.0, energy_after_passive - MOVE_ENERGY_COST)
    return final_energy - pre_energy


def predict_rest_delta(pre_energy: float) -> float:
    """Predict energy delta for REST action."""
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    final_energy = min(MAX_ENERGY, energy_after_passive + REST_ENERGY_GAIN)
    return final_energy - pre_energy


def main():
    artifact = "chain_certify_2190000_v030_full_20261112.json"
    payload = json.loads((ROOT / "results" / artifact).read_text(encoding="utf-8"))

    move_transitions = []
    rest_transitions = []
    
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
            
            tr = {
                "pre_energy": pre_obs["energy"],
                "observed_delta": delta_energy,
            }
            
            if action["kind"] == "move":
                move_transitions.append(tr)
            elif action["kind"] == "rest":
                rest_transitions.append(tr)
    
    # Test MOVE mechanism
    move_exact = 0
    move_wrong = 0
    move_wrong_examples = []
    
    for tr in move_transitions:
        predicted = predict_move_delta(tr["pre_energy"])
        if abs(predicted - tr["observed_delta"]) < TOL:
            move_exact += 1
        else:
            move_wrong += 1
            if len(move_wrong_examples) < 5:
                move_wrong_examples.append({
                    "pre_energy": tr["pre_energy"],
                    "observed": tr["observed_delta"],
                    "predicted": predicted,
                })
    
    # Test REST mechanism
    rest_exact = 0
    rest_wrong = 0
    rest_wrong_examples = []
    
    for tr in rest_transitions:
        predicted = predict_rest_delta(tr["pre_energy"])
        if abs(predicted - tr["observed_delta"]) < TOL:
            rest_exact += 1
        else:
            rest_wrong += 1
            if len(rest_wrong_examples) < 5:
                rest_wrong_examples.append({
                    "pre_energy": tr["pre_energy"],
                    "observed": tr["observed_delta"],
                    "predicted": predicted,
                })
    
    total_move = len(move_transitions)
    total_rest = len(rest_transitions)
    
    report = {
        "artifact": artifact,
        "device": payload.get("device"),
        "move_transitions": total_move,
        "move_exact_match": move_exact,
        "move_wrong": move_wrong,
        "move_rate": round(move_exact / total_move, 4) if total_move else None,
        "rest_transitions": total_rest,
        "rest_exact_match": rest_exact,
        "rest_wrong": rest_wrong,
        "rest_rate": round(rest_exact / total_rest, 4) if total_rest else None,
    }
    
    print(f"=== {artifact}  [{payload.get('device')}]")
    print(f"\nMOVE 动作:")
    print(f"  转移总数: {total_move}")
    print(f"  机制精确匹配: {move_exact} ({report['move_rate']})")
    print(f"  机制预测错: {move_wrong}")
    if move_wrong_examples:
        print(f"  错误示例（前 {len(move_wrong_examples)} 个）:")
        for ex in move_wrong_examples:
            print(f"    pre_energy={ex['pre_energy']:.1f} 观测={ex['observed']:.3f} 预测={ex['predicted']:.3f}")
    
    print(f"\nREST 动作:")
    print(f"  转移总数: {total_rest}")
    print(f"  机制精确匹配: {rest_exact} ({report['rest_rate']})")
    print(f"  机制预测错: {rest_wrong}")
    if rest_wrong_examples:
        print(f"  错误示例（前 {len(rest_wrong_examples)} 个）:")
        for ex in rest_wrong_examples:
            print(f"    pre_energy={ex['pre_energy']:.1f} 观测={ex['observed']:.3f} 预测={ex['predicted']:.3f}")
    
    dest = ROOT / "results" / "chain_mechanism_move_rest_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nout: {dest.name}")


if __name__ == "__main__":
    main()
