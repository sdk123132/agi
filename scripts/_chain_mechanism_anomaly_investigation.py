"""Investigate the 7% anomaly: 26 forages consumed resources outside interaction_radius.

The mechanism probe found 346/372 = 93% exact match, but 26 cases consumed resources
at distances 1.04-1.25, which is > interaction_radius=1.0.

This script:
1. Loads the same artifact.
2. For each of the 26 anomaly cases, prints detailed diagnostics.
3. Checks if there's a pattern (distance, energy, resource remaining, etc.).
4. Investigates whether the environment code has a different distance check.

Read-only on results/ and logs/. Writes diagnostic output.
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

INTERACTION_RADIUS = 1.0
PASSIVE_ENERGY_COST = 1.0
MAX_ENERGY = 100.0
FORAGE_GAIN_CAP = 25.0


def distance(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5


def main():
    artifact = "chain_certify_2190000_v030_full_20261112.json"
    payload = json.loads((ROOT / "results" / artifact).read_text(encoding="utf-8"))

    anomalies = []
    all_successful = []
    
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
            
            info = rec["payload"].get("info", {})
            consumed_id = info.get("consumed_resource_id")
            if consumed_id is None:
                continue
            
            pre_obs = prev["payload"]["observation"]
            post_obs = rec["payload"]["observation"]
            delta_energy = post_obs["energy"] - pre_obs["energy"]
            gained = info.get("energy_gained", 0.0)
            
            # Find the consumed resource in visible_resources
            consumed_resource = None
            consumed_dist = None
            for r in pre_obs["visible_resources"]:
                if r["entity_id"] == consumed_id:
                    consumed_resource = r
                    consumed_dist = distance(
                        tuple(pre_obs["position"]),
                        (r["x"], r["y"])
                    )
                    break
            
            case = {
                "seed": life["seed"],
                "step": rec["step"],
                "agent_pos": tuple(pre_obs["position"]),
                "pre_energy": pre_obs["energy"],
                "post_energy": post_obs["energy"],
                "delta_energy": delta_energy,
                "gained": gained,
                "consumed_id": consumed_id,
                "consumed_resource": consumed_resource,
                "consumed_dist": consumed_dist,
                "n_visible": len(pre_obs["visible_resources"]),
                "log_path": life["log"],
            }
            
            all_successful.append(case)
            
            # Check if this is an anomaly (consumed resource outside interaction_radius)
            if consumed_dist is not None and consumed_dist > INTERACTION_RADIUS:
                anomalies.append(case)
    
    print(f"=== 异常分析 ===")
    print(f"成功觅食总数: {len(all_successful)}")
    print(f"异常案例数: {len(anomalies)} ({len(anomalies)/len(all_successful)*100:.1f}%)")
    print()
    
    if anomalies:
        print(f"=== 异常案例详情（前 10 个）===")
        for i, a in enumerate(anomalies[:10]):
            print(f"\n异常 #{i+1}:")
            print(f"  seed={a['seed']} step={a['step']}")
            print(f"  agent_pos={a['agent_pos']}")
            print(f"  pre_energy={a['pre_energy']:.1f} post_energy={a['post_energy']:.1f}")
            print(f"  delta={a['delta_energy']:.3f} gained={a['gained']:.1f}")
            print(f"  consumed={a['consumed_id']} dist={a['consumed_dist']:.3f}")
            if a['consumed_resource']:
                r = a['consumed_resource']
                print(f"    resource_pos=({r['x']:.3f}, {r['y']:.3f})")
                print(f"    remaining={r['remaining_energy']:.1f}")
            
            # Check if there were closer resources
            closer = []
            # Re-parse from the life log to get all visible resources
            life_log = ROOT / a['log_path']
            if life_log.exists():
                records = [json.loads(line) for line in life_log.read_text(encoding="utf-8").splitlines()]
                for idx, rec in enumerate(records):
                    if rec["step"] == a["step"] and rec["event_type"] == "step":
                        if idx > 0:
                            pre_obs = records[idx-1]["payload"]["observation"]
                            for r in pre_obs["visible_resources"]:
                                d = distance(a["agent_pos"], (r["x"], r["y"]))
                                closer.append((r["entity_id"], d, r["remaining_energy"]))
                        break
            
            if closer:
                closer.sort(key=lambda x: x[1])
                print(f"  所有可见资源（按距离排序）:")
                for rid, d, rem in closer[:5]:
                    marker = " <-- consumed" if rid == a["consumed_id"] else ""
                    in_range = "✓" if d <= INTERACTION_RADIUS else "✗"
                    print(f"    {rid}: dist={d:.3f} remaining={rem:.1f} {in_range}{marker}")
    
    # Statistical summary
    if anomalies:
        dists = [a["consumed_dist"] for a in anomalies]
        gains = [a["gained"] for a in anomalies]
        print(f"\n=== 异常统计 ===")
        print(f"距离范围: {min(dists):.3f} - {max(dists):.3f}")
        print(f"平均距离: {sum(dists)/len(dists):.3f}")
        print(f"收益范围: {min(gains):.1f} - {max(gains):.1f}")
        print(f"平均收益: {sum(gains)/len(gains):.1f}")


if __name__ == "__main__":
    main()
