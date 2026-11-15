"""Floor-condition feasibility boundary (docs/89).

A cheating oracle reads the full EnvironmentConfig (resource positions,
remaining energy, hazard positions) and plays the registered world under the
real dynamics. Its survival is an upper bound for ANY perception/learning
algorithm. Analytical energy-ledger bounds are also computed from the config
constants. Analysis-only; runs on CPU; writes results/floor_feasibility.json.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS = PROJECT_ROOT / "results"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import Action, ActionType, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

CONDITIONS = ("clean", "p_vision", "p_body", "p_scarcity")
BANDS = {"clean": range(0, 80), "p_vision": range(700, 780),
         "p_body": range(900, 980), "p_scarcity": range(50_000, 50_080)}
HORIZON = 300
SAFETY = 2.0  # hazard clearance band (multiples of interaction radius)


def _net_gain(env: ViabilityEnv, rid: str, energy: float) -> float:
    cap = env.config.max_energy - energy
    return min(env.resource_remaining(rid), env.config.forage_energy_gain, cap)


def _path_clear(env: ViabilityEnv, x: float, y: float, tx: float, ty: float) -> bool:
    r = env.config.interaction_radius * SAFETY
    for h in env.config.hazards:
        # distance from hazard to segment (x,y)->(tx,ty)
        ax, ay = tx - x, ty - y
        L2 = ax * ax + ay * ay
        t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((h.x - x) * ax + (h.y - y) * ay) / L2))
        px, py = x + t * ax, y + t * ay
        if math.hypot(h.x - px, h.y - py) <= r:
            return False
    return True


def oracle_episode(env: ViabilityEnv) -> dict:
    obs = env.reset()
    step_cost = env.config.passive_energy_cost + env.config.move_energy_cost
    for _ in range(HORIZON):
        if not env._state.alive:
            break
        s = env._state
        # 1) forage if resource in range and net gain available
        best_local = None
        for res in env.config.resources:
            if env.resource_remaining(res.entity_id) <= 0:
                continue
            d = math.hypot(res.x - s.x, res.y - s.y)
            if d <= env.config.interaction_radius:
                g = _net_gain(env, res.entity_id, s.energy)
                if g > 1e-9 and (best_local is None or g > best_local[1]):
                    best_local = (res, g)
        if best_local is not None:
            env.step(Action.forage())
            continue
        # 2) pick best net-value resource: gain - travel steps * step cost
        targets = []
        for res in env.config.resources:
            rem = env.resource_remaining(res.entity_id)
            if rem <= 0:
                continue
            d = math.hypot(res.x - s.x, res.y - s.y)
            if d <= env.config.interaction_radius:
                continue
            steps = math.ceil(d / env.config.max_move_distance)
            gain = min(rem, env.config.forage_energy_gain, env.config.max_energy - s.energy)
            net = gain - steps * step_cost
            if net > 0:
                targets.append((net, d, res))
        if targets:
            targets.sort(key=lambda t: (-t[0], t[1]))
            _, _, res = targets[0]
            dx, dy = res.x - s.x, res.y - s.y
            if not _path_clear(env, s.x, s.y, s.x + dx, s.y + dy):
                # try tangent detour around nearest blocking hazard
                moved = False
                for h in env.config.hazards:
                    if math.hypot(h.x - s.x, h.y - s.y) < env.config.interaction_radius * SAFETY * 2:
                        # perpendicular bump
                        d = math.hypot(res.x - s.x, res.y - s.y) or 1.0
                        ux, uy = (res.x - s.x) / d, (res.y - s.y) / d
                        px, py = -uy, ux
                        for sgn in (1.0, -1.0):
                            mx = ux * 0.7 + px * sgn * 0.7
                            my = uy * 0.7 + py * sgn * 0.7
                            if _path_clear(env, s.x, s.y, s.x + mx * 5, s.y + my * 5):
                                env.step(Action.move(mx * env.config.max_move_distance,
                                                      my * env.config.max_move_distance))
                                moved = True
                                break
                        break
                if moved:
                    continue
            env.step(Action.move(dx, dy))
            continue
        # 3) nothing worth reaching: rest until death
        env.step(Action.rest())
    s = env._state
    return {"steps": s.step, "survived": s.alive,
            "energy": s.energy, "integrity": s.integrity}


def analytical_bound(config) -> dict:
    supply = config.initial_energy + sum(r.energy for r in config.resources)
    idle_steps = supply / config.passive_energy_cost
    n_res = len([r for r in config.resources if r.energy > 0])
    # with foraging: total supply but every meal requires travel; optimistic
    # travel estimate: mean distance between resources * step cost
    return {"total_supply": supply, "resources": n_res,
            "idle_upper_bound_steps": idle_steps,
            "survivable_by_idle": idle_steps >= HORIZON}


def run_condition(cond: str) -> dict:
    lives = []
    per_seed = []
    for seed in BANDS[cond]:
        cfg = perturbed_world(cond, seed)
        env = ViabilityEnv(cfg)
        r = oracle_episode(env)
        r["seed"] = seed
        per_seed.append(r)
        lives.append(r)
    surv = sum(1 for m in lives if m["survived"]) / len(lives) if lives else 0.0
    steps = statistics.fmean(m["steps"] for m in lives) if lives else 0.0
    cfg0 = perturbed_world(cond, BANDS[cond][0])
    return {"n": len(lives), "oracle_surv": surv,
            "oracle_steps": steps,
            "max_steps": max(m["steps"] for m in lives),
            "analytical": analytical_bound(cfg0),
            "per_seed": per_seed}


def main() -> int:
    report = {"what": "docs/89 floor feasibility (oracle upper bound)",
              "horizon": HORIZON, "conditions": {}}
    for cond in CONDITIONS:
        v = run_condition(cond)
        report["conditions"][cond] = v
        a = v["analytical"]
        print(f"=== {cond} ===")
        print(f"  oracle surv={v['oracle_surv']:.3f} steps={v['oracle_steps']:.1f} "
              f"max={v['max_steps']} | supply={a['total_supply']:.0f} "
              f"idle_bound={a['idle_upper_bound_steps']:.1f} "
              f"idle_survivable={a['survivable_by_idle']}", flush=True)
    (RESULTS / "floor_feasibility.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote results/floor_feasibility.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
