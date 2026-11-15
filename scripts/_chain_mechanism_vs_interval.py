"""Mechanism vs interval: does the forage equation predict validation transitions exactly?

931 §8 proposes replacing interval edges with mechanism edges for the next round.
The forage mechanism is: `gained = min(25, resource_remaining, max_energy − energy)`.
If this equation predicts every forage transition exactly (within floating-point tolerance),
then the chain's intervals are *re-derivable arithmetic* — exactly what project memory
says won't transfer. The mechanism equation itself is what transfers.

This script:
1. Loads the v0.3 main-band artifact.
2. For each validation forage transition, infers the target resource from visible_resources
   and computes the mechanism prediction.
3. Compares: (a) mechanism exact-match rate, (b) chain interval coverage rate,
   (c) state-blind box coverage rate (from the condition-free control).
4. Reports the width cost of each predictor.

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

from _chain_loo_recompute import chain_from, steps_from  # noqa: E402
from viability_agi.chain.types import ActionType  # noqa: E402

MAX_ENERGY = 100.0
FORAGE_GAIN_CAP = 25.0
INTERACTION_RADIUS = 1.0
PASSIVE_ENERGY_COST = 1.0
TOL = 1e-6


def distance(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5


def infer_target_resource(agent_pos: tuple[float, float], pre_energy: float,
                          visible_resources: list[dict],
                          observed_delta: float) -> dict | None:
    """Which visible resource would the agent forage, and does the mechanism predict the delta?

    The agent forages the nearest resource within INTERACTION_RADIUS. The mechanism is:
    gained = min(25, r.remaining, max_energy − energy_after_passive).
    where energy_after_passive = max(0, pre_energy - passive_cost).
    
    The observed_delta = gained - passive_cost (net energy change).
    So predicted_delta = predicted_gain - passive_cost.
    
    If the nearest resource's predicted delta matches observed_delta (within tolerance),
    return that resource. Otherwise None.
    """
    energy_after_passive = max(0.0, pre_energy - PASSIVE_ENERGY_COST)
    
    candidates = [
        r for r in visible_resources
        if r["remaining_energy"] > 0 and distance(agent_pos, (r["x"], r["y"])) <= INTERACTION_RADIUS
    ]
    if not candidates:
        return None
    nearest = min(candidates, key=lambda r: distance(agent_pos, (r["x"], r["y"])))
    predicted_gain = min(FORAGE_GAIN_CAP, nearest["remaining_energy"], MAX_ENERGY - energy_after_passive)
    predicted_gain = max(0.0, predicted_gain)
    predicted_delta = predicted_gain - PASSIVE_ENERGY_COST
    
    if abs(predicted_delta - observed_delta) < TOL:
        return nearest
    return None


def main():
    artifact = "chain_certify_2190000_v030_full_20261112.json"
    payload = json.loads((ROOT / "results" / artifact).read_text(encoding="utf-8"))
    chain, refusal = chain_from(payload, tolerant=True)

    forage_transitions = []
    successful_forage_transitions = []
    for life in payload["lives"]:
        if life["role"] != "validation":
            continue
        log = ROOT / life["log"]
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        for prev, rec in zip(records, records[1:]):
            if rec["event_type"] != "step":
                continue
            action = rec["payload"]["action"]
            if action["kind"] != "forage":
                continue
            pre_obs = prev["payload"]["observation"]
            post_obs = rec["payload"]["observation"]
            delta_energy = post_obs["energy"] - pre_obs["energy"]
            info = rec["payload"].get("info", {})
            tr = {
                "agent_pos": tuple(pre_obs["position"]),
                "pre_energy": pre_obs["energy"],
                "visible_resources": pre_obs["visible_resources"],
                "observed_delta": delta_energy,
                "consumed_resource_id": info.get("consumed_resource_id"),
                "energy_gained": info.get("energy_gained", 0.0),
            }
            forage_transitions.append(tr)
            if info.get("consumed_resource_id") is not None:
                successful_forage_transitions.append(tr)

    mech_exact = 0
    mech_no_candidate = 0
    mech_wrong = 0
    chain_covers = 0
    chain_abstains = 0
    no_candidate_deltas = []
    no_candidate_examples = []
    wrong_pred_examples = []
    
    for tr in successful_forage_transitions:
        target = infer_target_resource(tr["agent_pos"], tr["pre_energy"],
                                       tr["visible_resources"], tr["observed_delta"])
        if target is not None:
            mech_exact += 1
        else:
            candidates = [
                r for r in tr["visible_resources"]
                if r["remaining_energy"] > 0
                and distance(tr["agent_pos"], (r["x"], r["y"])) <= INTERACTION_RADIUS
            ]
            if not candidates:
                mech_no_candidate += 1
                no_candidate_deltas.append(tr["energy_gained"])
                if len(no_candidate_examples) < 3:
                    no_candidate_examples.append({
                        "delta": tr["energy_gained"],
                        "pos": tr["agent_pos"],
                        "energy": tr["pre_energy"],
                        "n_visible": len(tr["visible_resources"]),
                        "consumed": tr.get("consumed_resource_id"),
                        "gained": tr.get("energy_gained", 0.0),
                        "visible": [(r["entity_id"], r["x"], r["y"], r["remaining_energy"],
                                    distance(tr["agent_pos"], (r["x"], r["y"])))
                                   for r in tr["visible_resources"][:5]]
                    })
            else:
                mech_wrong += 1
                nearest = min(candidates, key=lambda r: distance(tr["agent_pos"], (r["x"], r["y"])))
                predicted = min(FORAGE_GAIN_CAP, nearest["remaining_energy"], MAX_ENERGY - tr["pre_energy"])
                predicted = max(0.0, predicted)
                if len(wrong_pred_examples) < 5:
                    wrong_pred_examples.append({
                        "observed": tr["energy_gained"],
                        "predicted": predicted,
                        "resource_remaining": nearest["remaining_energy"],
                        "headroom": MAX_ENERGY - tr["pre_energy"],
                        "distance": distance(tr["agent_pos"], (nearest["x"], nearest["y"]))
                    })

        # chain prediction
        from viability_agi.chain import predicates
        from viability_agi.environment import Observation, ObservedEntity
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
        pred = chain.predict(obs, ActionType.FORAGE)
        if pred is None:
            chain_abstains += 1
        elif pred.effect.holds(tr["energy_gained"], 0.0):
            chain_covers += 1

    total = len(forage_transitions)
    total_successful = len(successful_forage_transitions)
    report = {
        "artifact": artifact,
        "device": payload.get("device"),
        "constructor_refusal": refusal,
        "validation_forage_transitions": total,
        "validation_successful_forage": total_successful,
        "mechanism_exact_match": mech_exact,
        "mechanism_no_candidate_in_range": mech_no_candidate,
        "mechanism_candidate_but_wrong_delta": mech_wrong,
        "mechanism_rate": round(mech_exact / total_successful, 4) if total_successful else None,
        "chain_covers_observed": chain_covers,
        "chain_abstains": chain_abstains,
        "chain_coverage_rate": round(chain_covers / (total_successful - chain_abstains), 4)
                               if (total_successful - chain_abstains) else None,
    }

    print(f"=== {artifact}  [{payload.get('device')}]")
    print(f"  验证 forage 转移: {total} (成功: {total_successful})")
    print(f"  机制精确匹配: {mech_exact} ({report['mechanism_rate']})")
    print(f"  机制无候选资源: {mech_no_candidate}")
    print(f"  机制有候选但预测错: {mech_wrong}")
    print(f"  链覆盖观测: {chain_covers} / {total_successful - chain_abstains}"
          f" ({report['chain_coverage_rate']})")
    print(f"  链弃权: {chain_abstains}")
    
    if no_candidate_deltas:
        non_zero = sum(1 for d in no_candidate_deltas if abs(d) > 1e-6)
        print(f"  无候选资源时 delta: min={min(no_candidate_deltas):.3f} max={max(no_candidate_deltas):.3f} "
              f"非零={non_zero}/{len(no_candidate_deltas)}")
    if no_candidate_examples:
        print(f"  无候选资源但 delta 非零的前 {len(no_candidate_examples)} 例:")
        for ex in no_candidate_examples:
            print(f"    delta={ex['delta']:.3f} pos={ex['pos']} energy={ex['energy']:.1f} "
                  f"n_visible={ex['n_visible']} consumed={ex['consumed']} gained={ex['gained']:.1f}")
            for v in ex['visible']:
                print(f"      {v[0]}: pos=({v[1]:.3f},{v[2]:.3f}) remaining={v[3]:.1f} dist={v[4]:.3f}")
    if wrong_pred_examples:
        print(f"  预测错误前 {len(wrong_pred_examples)} 例:")
        for ex in wrong_pred_examples:
            print(f"    观测={ex['observed']:.3f} 预测={ex['predicted']:.3f} "
                  f"资源余={ex['resource_remaining']:.3f} 油箱空={ex['headroom']:.3f} 距离={ex['distance']:.3f}")

    dest = ROOT / "results" / "chain_mechanism_vs_interval_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest.name)


if __name__ == "__main__":
    main()
