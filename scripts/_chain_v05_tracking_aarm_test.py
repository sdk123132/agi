"""
A-arm feasibility test for true position tracking (docs/991 §5.4).

Tests whether active exploration (greedy NBV) can produce enough
visibility flips to achieve decidable classifications.

Uses make_world to create test worlds, runs ActiveTrackingAgent,
measures flip production rate and decidable fraction.

Probe band: 2195100-2195119 (20 worlds).
"""

import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
from src.viability_agi.chain.tracking import GridConfig, TrackingSystem
from src.viability_agi.chain.active_tracking import ActiveTrackingAgent
from src.viability_agi.episode import make_world
from src.viability_agi.environment import ViabilityEnv, ActionType, Action


def run_arm_on_world(
    seed: int,
    grid_config: GridConfig,
    max_steps: int = 100,
    verbose: bool = False
) -> dict:
    """
    Run A-arm on a single world.
    
    Returns statistics on flip production and decidable rate.
    """
    # Create world
    config = make_world(seed)
    env = ViabilityEnv(config)
    
    # Initialize tracking system in active mode
    tracking = TrackingSystem(mode="active", grid_config=grid_config)
    agent = ActiveTrackingAgent(tracking)
    
    # Reset environment
    obs = env.reset()
    
    # Track visibility state for flip detection
    prev_visible_ids = set()
    prev_pos = obs.position
    
    # Statistics
    n_steps = 0
    n_forage_events = 0
    n_decidable = 0
    n_ambiguous = 0
    n_flips_produced = 0
    
    # Resource position tracking (for soundness check)
    true_positions = {}
    for res in env.config.resources:
        true_positions[res.entity_id] = (res.x, res.y)
    
    for step in range(max_steps):
        if not obs.alive:
            break
        
        # Update tracking with current observation
        agent_pos = obs.position
        
        # Detect visibility flips
        curr_visible_ids = set()
        for res in obs.visible_resources:
            rid = res.entity_id
            curr_visible_ids.add(rid)
            
            # Initialize tracker if new
            if rid not in tracking.trackers:
                tracking.get_or_create_tracker(rid)
        
        # Check for flips
        for rid in curr_visible_ids | prev_visible_ids:
            was_visible = rid in prev_visible_ids
            is_visible = rid in curr_visible_ids
            
            if was_visible != is_visible:
                # Flip detected
                if was_visible and not is_visible:
                    # Visible -> invisible
                    tracking.apply_visibility_flip_constraint(
                        resource_id=rid,
                        p_visible=prev_pos,
                        p_invisible=agent_pos
                    )
                    n_flips_produced += 1
                elif not was_visible and is_visible:
                    # Invisible -> visible
                    tracking.apply_visibility_flip_constraint(
                        resource_id=rid,
                        p_visible=agent_pos,
                        p_invisible=prev_pos
                    )
                    n_flips_produced += 1
        
        # Choose action
        action_type = agent.choose_action(obs, env)
        
        # Convert to Action object
        if action_type == ActionType.MOVE and hasattr(agent, '_intended_move'):
            target_pos, target_rid = agent._intended_move
            # Compute direction
            dx = target_pos[0] - agent_pos[0]
            dy = target_pos[1] - agent_pos[1]
            dist = np.sqrt(dx**2 + dy**2)
            if dist > 0:
                dx = dx / dist
                dy = dy / dist
            action = Action(kind=ActionType.MOVE, dx=dx, dy=dy)
        else:
            # Default action (no movement for non-MOVE actions)
            action = Action(kind=action_type)
        
        # Take step
        step_result = env.step(action)
        obs = step_result.observation
        done = step_result.done
        info = step_result.info
        
        # Track FORAGE events
        if action == ActionType.FORAGE:
            n_forage_events += 1
            
            # Check if decidable
            for rid, tracker in tracking.trackers.items():
                classification = tracker.classify(agent_pos)
                if classification in ("hit", "miss"):
                    n_decidable += 1
                else:
                    n_ambiguous += 1
        
        # Update state
        prev_visible_ids = curr_visible_ids
        prev_pos = agent_pos
        n_steps = step + 1
        
        if done:
            break
    
    # Check soundness
    soundness_violations = 0
    for rid, true_q in true_positions.items():
        if rid not in tracking.trackers:
            continue
        
        tracker = tracking.trackers[rid]
        n = grid_config.n_cells_per_dim
        h = grid_config.h
        
        i_true = int(true_q[0] / h)
        j_true = int(true_q[1] / h)
        
        if 0 <= i_true < n and 0 <= j_true < n:
            if not tracker.feasible_mask[i_true, j_true]:
                soundness_violations += 1
    
    # Compute summary
    summary = tracking.summary()
    agent_summary = agent.summary()
    
    decidable_rate = n_decidable / n_forage_events if n_forage_events > 0 else 0.0
    
    result = {
        "seed": seed,
        "n_steps": n_steps,
        "n_forage_events": n_forage_events,
        "n_decidable": n_decidable,
        "n_ambiguous": n_ambiguous,
        "decidable_rate": decidable_rate,
        "n_flips_produced": n_flips_produced,
        "n_flips_attempted": agent_summary["n_flips_attempted"],
        "flip_success_rate": agent_summary["flip_success_rate"],
        "soundness_violations": soundness_violations,
        "n_resources_tracked": summary["n_trackers"],
        "avg_feasible_cells": summary.get("avg_feasible_cells", 0),
        "avg_flips": summary.get("avg_flips", 0),
    }
    
    if verbose:
        print(f"  Seed {seed}: {n_steps} steps, {n_forage_events} forage, "
              f"{n_decidable} decidable ({decidable_rate:.4f}), "
              f"{n_flips_produced} flips produced")
    
    return result


def main():
    """Run A-arm feasibility test on probe band."""
    print("=" * 70)
    print("A-arm Feasibility Test (docs/991 §5.4)")
    print("=" * 70)
    print()
    
    grid_config = GridConfig(h=0.25, box=24.0)
    
    # Probe band: 2195100-2195119 (20 worlds)
    seeds = list(range(2195100, 2195120))
    
    results = []
    
    print(f"Running A-arm on {len(seeds)} worlds...")
    print()
    
    for i, seed in enumerate(seeds):
        result = run_arm_on_world(seed, grid_config, max_steps=100, verbose=True)
        results.append(result)
        
        if (i + 1) % 5 == 0:
            print(f"  Progress: {i + 1}/{len(seeds)}")
    
    print()
    print("=" * 70)
    print("Aggregated Results")
    print("=" * 70)
    
    # Aggregate statistics
    total_forage = sum(r["n_forage_events"] for r in results)
    total_decidable = sum(r["n_decidable"] for r in results)
    total_flips = sum(r["n_flips_produced"] for r in results)
    total_violations = sum(r["soundness_violations"] for r in results)
    
    avg_decidable_rate = np.mean([r["decidable_rate"] for r in results])
    avg_flips_per_life = np.mean([r["n_flips_produced"] for r in results])
    avg_steps = np.mean([r["n_steps"] for r in results])
    
    print(f"Total worlds: {len(results)}")
    print(f"Total FORAGE events: {total_forage}")
    print(f"Total decidable: {total_decidable}")
    print(f"Average decidable rate: {avg_decidable_rate:.6f}")
    print(f"Total flips produced: {total_flips}")
    print(f"Average flips per life: {avg_flips_per_life:.2f}")
    print(f"Average steps: {avg_steps:.1f}")
    print(f"Soundness violations: {total_violations}")
    print()
    
    # Floor effect check (docs/991 §5.2)
    print("Floor effect check (docs/991 §5.2):")
    if avg_decidable_rate < 0.05:
        print(f"  A-arm decidable rate {avg_decidable_rate:.6f} < 0.05")
        print(f"  → FLOOR TRIGGERED for A-arm")
        
        # Check if both arms have floor
        # (P-arm already confirmed 0.000000 in offline probe)
        print()
        print("Both P-arm and A-arm have floor < 0.05")
        print("→ Per docs/991 §5.2/§7.2: CLOSE TRUE POSITION ROUTE")
        print("→ Write negative result document")
    else:
        print(f"  A-arm decidable rate {avg_decidable_rate:.6f} ≥ 0.05")
        print(f"  → Floor NOT triggered")
        print()
        print("A-arm shows promise. Next step:")
        print("→ Run main band 2198000-2198099 + confirmation band 2199000-2199099")
        print("→ Apply full E1-E8 criteria from docs/991 §6")
    
    # Save results
    timestamp = datetime.now().strftime('%Y%m%d')
    output_path = f'results/chain_v05_tracking_aarm_feasibility_{timestamp}.json'
    
    output = {
        "test_type": "A_arm_active_exploration",
        "grid_config": {
            "h": grid_config.h,
            "box": grid_config.box,
        },
        "n_worlds": len(results),
        "seeds": seeds,
        "aggregate": {
            "total_forage_events": total_forage,
            "total_decidable": total_decidable,
            "total_flips": total_flips,
            "avg_decidable_rate": avg_decidable_rate,
            "avg_flips_per_life": avg_flips_per_life,
            "avg_steps": avg_steps,
            "soundness_violations": total_violations,
        },
        "per_world": results,
        "timestamp": timestamp,
        "docs_reference": "991 §5.4",
        "probe_band": "2195100-2195119",
    }
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print()
    print("=" * 70)
    print(f"Results saved to {output_path}")
    print("=" * 70)


if __name__ == '__main__':
    main()
