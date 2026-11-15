"""
Feasibility probe for true position tracking (docs/991 §5.4).

Runs P-arm (passive) on existing certified logs from bands 2193000 and 2194000.
Measures:
- Determinacy rate (fraction of FORAGE events that are decidable)
- Soundness (true value retention)
- Constraint production (visibility flips, bite constraints)
- Feasible set size evolution

This is an OFFLINE probe - no new worlds are run.
Probe band: 2195100-2195119 (registration only, not consumed).
"""

import sys
import os
import json
import glob
from pathlib import Path
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
from src.viability_agi.chain.tracking import GridConfig, TrackingSystem


def load_log_file(log_path: str) -> list:
    """Load a JSONL log file."""
    events = []
    with open(log_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))
    return events


def extract_tracking_events(events: list) -> dict:
    """
    Extract events relevant to tracking from a life log.
    
    Returns:
        {
            'agent_positions': [(step, x, y), ...],
            'visibility_sequences': {resource_id: [(step, visible), ...]},
            'bite_events': [(step, resource_id, agent_x, agent_y, hit), ...],
            'consumption_events': [(step, resource_id), ...],
        }
    """
    agent_positions = []
    visibility_sequences = {}
    bite_events = []
    consumption_events = []
    
    for event in events:
        step = event.get('step')
        event_type = event.get('event_type')
        payload = event.get('payload', {})
        
        if event_type == 'reset':
            # Initial observation
            obs = payload.get('observation', {})
            pos = obs.get('position')
            if pos:
                agent_positions.append((step, pos[0], pos[1]))
            
            visible = obs.get('visible_resources', [])
            for res in visible:
                rid = res.get('entity_id')
                if rid:
                    if rid not in visibility_sequences:
                        visibility_sequences[rid] = []
                    visibility_sequences[rid].append((step, True))
        
        elif event_type == 'step':
            # Action and observation
            action = payload.get('action', {})
            obs = payload.get('observation', {})
            info = payload.get('info', {})
            
            # Agent position
            pos = obs.get('position')
            if pos:
                agent_positions.append((step, pos[0], pos[1]))
            
            # Visibility
            visible = obs.get('visible_resources', [])
            visible_ids = set()
            for res in visible:
                rid = res.get('entity_id')
                if rid:
                    visible_ids.add(rid)
                    if rid not in visibility_sequences:
                        visibility_sequences[rid] = []
                    visibility_sequences[rid].append((step, True))
            
            # Mark resources that were tracked before but not visible now
            for rid in list(visibility_sequences.keys()):
                if rid not in visible_ids:
                    # Check if last entry was at a previous step
                    if visibility_sequences[rid] and visibility_sequences[rid][-1][0] < step:
                        visibility_sequences[rid].append((step, False))
            
            # FORAGE action
            if action.get('kind') == 'forage':
                consumed_rid = info.get('consumed_resource_id')
                hit = consumed_rid is not None
                
                if hit:
                    # Find which resource was consumed
                    # The consumed_resource_id tells us
                    bite_events.append((step, consumed_rid, pos[0], pos[1], True))
                    consumption_events.append((step, consumed_rid))
                else:
                    # Miss - we don't know which resource was targeted
                    # Assume it was the closest visible resource
                    if visible:
                        # Find closest
                        min_dist = float('inf')
                        target_rid = None
                        for res in visible:
                            rx = res.get('x')
                            ry = res.get('y')
                            if rx is not None and ry is not None:
                                dist = np.sqrt((pos[0] - rx)**2 + (pos[1] - ry)**2)
                                if dist < min_dist:
                                    min_dist = dist
                                    target_rid = res.get('entity_id')
                        
                        if target_rid:
                            bite_events.append((step, target_rid, pos[0], pos[1], False))
    
    return {
        'agent_positions': agent_positions,
        'visibility_sequences': visibility_sequences,
        'bite_events': bite_events,
        'consumption_events': consumption_events,
    }


def run_tracking_on_life(
    tracking_events: dict,
    grid_config: GridConfig,
    true_positions: dict = None
) -> dict:
    """
    Run tracking system on a single life's events.
    
    Args:
        tracking_events: extracted events from extract_tracking_events
        grid_config: grid configuration
        true_positions: optional dict of {resource_id: (x, y)} for soundness check
    
    Returns:
        Tracking results and statistics
    """
    system = TrackingSystem(mode="passive", grid_config=grid_config)
    
    # Build position lookup
    pos_lookup = {step: (x, y) for step, x, y in tracking_events['agent_positions']}
    
    # Process visibility sequences to detect flips
    prev_visible = {}
    for rid, vis_seq in tracking_events['visibility_sequences'].items():
        for step, visible in vis_seq:
            if step not in pos_lookup:
                continue
            
            agent_pos = pos_lookup[step]
            
            # Check if this is a flip
            was_visible = prev_visible.get(rid, False)
            
            if visible and not was_visible:
                # Became visible - no constraint yet
                pass
            elif not visible and was_visible:
                # Became invisible - need previous position
                # Find the last step where it was visible
                prev_step = None
                for s, v in vis_seq:
                    if s >= step:
                        break
                    if v:
                        prev_step = s
                
                if prev_step is not None and prev_step in pos_lookup:
                    prev_pos = pos_lookup[prev_step]
                    system.apply_visibility_flip_constraint(
                        resource_id=rid,
                        p_visible=prev_pos,
                        p_invisible=agent_pos
                    )
            
            prev_visible[rid] = visible
    
    # Process bite events
    for step, rid, x, y, hit in tracking_events['bite_events']:
        system.observe_bite(
            resource_id=rid,
            agent_pos=(x, y),
            bite_hit=hit
        )
    
    # Mark consumed resources
    for step, rid in tracking_events['consumption_events']:
        if rid in system.trackers:
            system.trackers[rid].mark_consumed()
    
    # Check soundness if true positions provided
    soundness_violations = 0
    if true_positions:
        for rid, true_q in true_positions.items():
            if rid not in system.trackers:
                continue
            
            tracker = system.trackers[rid]
            n = grid_config.n_cells_per_dim
            h = grid_config.h
            
            # Find cell containing true position
            i_true = int(true_q[0] / h)
            j_true = int(true_q[1] / h)
            
            if 0 <= i_true < n and 0 <= j_true < n:
                if not tracker.feasible_mask[i_true, j_true]:
                    soundness_violations += 1
    
    # Compute statistics
    summary = system.summary()
    
    return {
        'summary': summary,
        'soundness_violations': soundness_violations,
        'n_resources_tracked': len(system.trackers),
        'trackers': {
            rid: t.to_dict() for rid, t in system.trackers.items()
        },
    }


def probe_band(band_dir: str, grid_config: GridConfig) -> dict:
    """
    Run feasibility probe on a band of logs.
    
    Returns aggregated statistics.
    """
    log_files = sorted(glob.glob(os.path.join(band_dir, 'life_*.jsonl')))
    
    all_results = []
    total_forage_events = 0
    total_decidable = 0
    total_soundness_violations = 0
    total_resources = 0
    
    for log_file in log_files:
        events = load_log_file(log_file)
        tracking_events = extract_tracking_events(events)
        
        # Note: we don't have true positions in the logs, so soundness check is skipped
        result = run_tracking_on_life(tracking_events, grid_config, true_positions=None)
        all_results.append(result)
        
        total_forage_events += result['summary'].get('n_forage_events', 0)
        total_decidable += result['summary'].get('n_decidable', 0)
        total_resources += result['n_resources_tracked']
    
    n_lives = len(log_files)
    decidable_rate = total_decidable / total_forage_events if total_forage_events > 0 else 0.0
    
    return {
        'band_dir': band_dir,
        'n_lives': n_lives,
        'total_forage_events': total_forage_events,
        'total_decidable': total_decidable,
        'decidable_rate': decidable_rate,
        'total_resources_tracked': total_resources,
        'avg_resources_per_life': total_resources / n_lives if n_lives > 0 else 0.0,
        'soundness_violations': total_soundness_violations,
    }


def main():
    """Run feasibility probe on certified bands."""
    print("=" * 70)
    print("True Position Tracking Feasibility Probe (docs/991 §5.4)")
    print("=" * 70)
    print()
    
    grid_config = GridConfig(h=0.25, box=24.0)
    
    # Probe bands 2193000 and 2194000
    bands = [
        'logs/chain_mech_2193000',
        'logs/chain_mech_2194000',
    ]
    
    results = {}
    
    for band in bands:
        if not os.path.exists(band):
            print(f"[SKIP] Band {band} not found")
            continue
        
        print(f"Probing {band}...")
        result = probe_band(band, grid_config)
        results[band] = result
        
        print(f"  Lives: {result['n_lives']}")
        print(f"  FORAGE events: {result['total_forage_events']}")
        print(f"  Decidable: {result['total_decidable']}")
        print(f"  Decidable rate: {result['decidable_rate']:.6f}")
        print(f"  Resources tracked: {result['total_resources_tracked']}")
        print(f"  Avg resources/life: {result['avg_resources_per_life']:.2f}")
        print()
    
    # Save results
    timestamp = datetime.now().strftime('%Y%m%d')
    output_path = f'results/chain_v05_tracking_feasibility_probe_{timestamp}.json'
    
    output = {
        'probe_type': 'P_arm_offline',
        'grid_config': {
            'h': grid_config.h,
            'box': grid_config.box,
            'n_cells_per_dim': grid_config.n_cells_per_dim,
        },
        'bands': results,
        'timestamp': timestamp,
        'docs_reference': '991 §5.4',
        'probe_band_registration': '2195100-2195119',
    }
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print("=" * 70)
    print(f"Results saved to {output_path}")
    print("=" * 70)
    
    # Check floor effect (docs/991 §5.2)
    print()
    print("Floor effect check (docs/991 §5.2):")
    for band, result in results.items():
        rate = result['decidable_rate']
        if rate < 0.05:
            print(f"  {band}: {rate:.6f} < 0.05 → FLOOR TRIGGERED")
        else:
            print(f"  {band}: {rate:.6f} ≥ 0.05 → OK")
    
    print()
    print("Next step: If floor triggered for both bands, close true position route")
    print("           (docs/991 §5.4 pre-committed closure action)")


if __name__ == '__main__':
    main()
