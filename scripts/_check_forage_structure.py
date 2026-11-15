import json
from pathlib import Path

log = Path("logs/chain_2190000_v030_full/life_2190000.jsonl")
lines = log.read_text(encoding="utf-8").splitlines()
records = [json.loads(line) for line in lines]

# Find forage actions with gain
for i, rec in enumerate(records):
    if rec["event_type"] != "step":
        continue
    action = rec["payload"]["action"]
    if action["kind"] != "forage":
        continue
    info = rec["payload"].get("info", {})
    if info.get("energy_gained", 0) == 0:
        continue
    
    # This is a successful forage. Get previous observation.
    prev = records[i-1]
    prev_obs = prev["payload"]["observation"]
    curr_obs = rec["payload"]["observation"]
    
    print(f"\n=== Successful forage at step {curr_obs['step']} ===")
    print(f"Position BEFORE: {prev_obs['position']}")
    print(f"Position AFTER:  {curr_obs['position']}")
    print(f"Position changed? {prev_obs['position'] != curr_obs['position']}")
    print(f"Energy before: {prev_obs['energy']}, after: {curr_obs['energy']}")
    print(f"Resources visible BEFORE forage: {len(prev_obs['visible_resources'])}")
    
    consumed_id = info['consumed_resource_id']
    if consumed_id:
        consumed_before = [r for r in prev_obs['visible_resources'] if r['entity_id'] == consumed_id]
        consumed_after = [r for r in curr_obs['visible_resources'] if r['entity_id'] == consumed_id]
        
        if consumed_before:
            r = consumed_before[0]
            dist_before = ((prev_obs['position'][0] - r['x'])**2 + (prev_obs['position'][1] - r['y'])**2)**0.5
            print(f"Consumed {consumed_id} BEFORE: pos=({r['x']:.3f},{r['y']:.3f}) remaining={r['remaining_energy']:.1f} dist={dist_before:.3f}")
        
        if consumed_after:
            r = consumed_after[0]
            dist_after = ((curr_obs['position'][0] - r['x'])**2 + (curr_obs['position'][1] - r['y'])**2)**0.5
            print(f"Consumed {consumed_id} AFTER:  pos=({r['x']:.3f},{r['y']:.3f}) remaining={r['remaining_energy']:.1f} dist={dist_after:.3f}")
        
        print(f"Energy gained: {info['energy_gained']}")
        
        if consumed_before:
            r = consumed_before[0]
            dist = dist_before
            if dist <= 1.0:
                predicted = min(25.0, r['remaining_energy'], 100.0 - prev_obs['energy'])
                print(f"  Within interaction_radius: dist={dist:.3f} <= 1.0")
                print(f"  Predicted: min(25, {r['remaining_energy']:.1f}, {100.0 - prev_obs['energy']:.1f}) = {predicted:.1f}")
                print(f"  Actual: {info['energy_gained']:.1f}")
                print(f"  Match? {abs(predicted - info['energy_gained']) < 1e-6}")
            else:
                print(f"  OUTSIDE interaction_radius: dist={dist:.3f} > 1.0")
    
    break
