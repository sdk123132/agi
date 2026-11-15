"""Apparatus probe for docs/996's "A-arm decidable rate = 0.000000".

docs/996 closes the true-position route because avg_decidable_rate < 0.05.
The artifact behind it reports, for ALL 20 worlds, byte-identical rows:
    n_steps=20, n_forage_events=0, n_flips_produced=0, n_resources_tracked=0
AGENTS.md "全零警觉": an entire row of zeros => check the apparatus first
(docs/848-850 precedent). This script checks it.

PAIRED RE-JUDGEMENT, NOT A NEW BAND. It replays the SAME 20 seeds the parallel
session already ran (2195100-2195119) so that any difference is attributable to
the counter alone. It consumes no new band and makes no route claim.
No src is modified. No criterion is changed.

Checks:
  P1  type bug: `action == ActionType.FORAGE` where action is an Action dataclass
  P2  per-step trace of one world: does the agent ever displace?
  P3  is `_intended_move` ever set? how many MOVEs have dx=dy=0?
  P4  corrected counter (`action.kind`) on the identical action stream, 20 worlds
  P5  visible resources at spawn, per world
  P6  starvation arithmetic: initial_energy / passive_energy_cost vs n_steps=20
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

# Import namespace MUST match _chain_v05_tracking_aarm_test.py verbatim.
# chain/active_tracking.py:17-18 imports `src.viability_agi.*`, so the chain
# family lives in the `src.` namespace; mixing it with `viability_agi.*` loads
# environment.py twice and yields two unequal ActionType enums (check P0).
from src.viability_agi.chain.tracking import GridConfig, TrackingSystem  # noqa: E402
from src.viability_agi.chain.active_tracking import ActiveTrackingAgent  # noqa: E402
from src.viability_agi.episode import make_world  # noqa: E402
from src.viability_agi.environment import ViabilityEnv, ActionType, Action  # noqa: E402

OUT = ROOT / "results" / "chain_aarm_apparatus_probe_r2_20261112.json"
ART = ROOT / "results" / "chain_v05_tracking_aarm_feasibility_20261112.json"
SEEDS = list(range(2195100, 2195120))
MAX_STEPS = 100

checks: list[dict] = []


def add(cid, claim, ok, detail):
    checks.append({"id": cid, "claim": claim, "ok": bool(ok), "detail": detail})


def replay(seed, trace=False):
    """Same loop as _chain_v05_tracking_aarm_test.py, with both counters.

    The action stream is produced by the untouched ActiveTrackingAgent, so the
    transitions are identical to the parallel session's run. Only accounting
    differs: `buggy` reproduces line 131, `corrected` uses action.kind.
    """
    config = make_world(seed)
    env = ViabilityEnv(config)
    tracking = TrackingSystem(mode="active", grid_config=GridConfig(h=0.25, box=24.0))
    agent = ActiveTrackingAgent(tracking)
    obs = env.reset()

    spawn_visible = len(obs.visible_resources)
    spawn_pos = tuple(obs.position)

    prev_visible_ids: set = set()
    prev_pos = obs.position
    n_steps = 0
    n_forage_buggy = 0
    n_forage_corrected = 0
    n_decidable = 0
    n_ambiguous = 0
    n_flips = 0
    n_zero_disp_move = 0
    n_move = 0
    intended_set = 0
    positions = [spawn_pos]
    rows = []

    for step in range(MAX_STEPS):
        if not obs.alive:
            break
        agent_pos = obs.position

        curr_visible_ids = set()
        for res in obs.visible_resources:
            curr_visible_ids.add(res.entity_id)
            if res.entity_id not in tracking.trackers:
                tracking.get_or_create_tracker(res.entity_id)

        for rid in curr_visible_ids | prev_visible_ids:
            was = rid in prev_visible_ids
            now = rid in curr_visible_ids
            if was != now:
                if was and not now:
                    tracking.apply_visibility_flip_constraint(
                        resource_id=rid, p_visible=prev_pos, p_invisible=agent_pos)
                else:
                    tracking.apply_visibility_flip_constraint(
                        resource_id=rid, p_visible=agent_pos, p_invisible=prev_pos)
                n_flips += 1

        action_type = agent.choose_action(obs, env)

        if action_type == ActionType.MOVE and hasattr(agent, "_intended_move"):
            target_pos, _ = agent._intended_move
            dx = target_pos[0] - agent_pos[0]
            dy = target_pos[1] - agent_pos[1]
            dist = np.sqrt(dx ** 2 + dy ** 2)
            if dist > 0:
                dx, dy = dx / dist, dy / dist
            action = Action(kind=ActionType.MOVE, dx=dx, dy=dy)
        else:
            action = Action(kind=action_type)

        if action.kind == ActionType.MOVE:
            n_move += 1
            if action.dx == 0.0 and action.dy == 0.0:
                n_zero_disp_move += 1
        if hasattr(agent, "_intended_move"):
            intended_set += 1

        # --- the two counters, on the SAME action object ---
        if action == ActionType.FORAGE:            # line 131 as written
            n_forage_buggy += 1
        if action.kind == ActionType.FORAGE:       # corrected
            n_forage_corrected += 1
            for rid, tracker in tracking.trackers.items():
                c = tracker.classify(agent_pos)
                if c in ("hit", "miss"):
                    n_decidable += 1
                else:
                    n_ambiguous += 1

        if trace:
            rows.append({
                "step": step, "kind": action.kind.value,
                "dx": round(float(action.dx), 6), "dy": round(float(action.dy), 6),
                "pos": [round(float(v), 4) for v in agent_pos],
                "energy": round(float(obs.energy), 4),
                "n_visible": len(obs.visible_resources),
                "n_trackers": len(tracking.trackers),
                "alive": bool(obs.alive),
            })

        sr = env.step(action)
        obs = sr.observation
        positions.append(tuple(obs.position))
        prev_visible_ids = curr_visible_ids
        prev_pos = agent_pos
        n_steps = step + 1
        if sr.done:
            break

    uniq_pos = len({(round(p[0], 9), round(p[1], 9)) for p in positions})
    rate_buggy = n_decidable / n_forage_buggy if n_forage_buggy > 0 else 0.0
    rate_corr = n_decidable / n_forage_corrected if n_forage_corrected > 0 else None

    return {
        "seed": seed, "n_steps": n_steps,
        "spawn_visible": spawn_visible,
        "spawn_pos": [round(float(v), 4) for v in spawn_pos],
        "n_forage_buggy": n_forage_buggy,
        "n_forage_corrected": n_forage_corrected,
        "n_decidable": n_decidable, "n_ambiguous": n_ambiguous,
        "rate_as_written": rate_buggy,
        "rate_corrected": rate_corr,          # None = 0/0, UNDEFINED
        "n_flips": n_flips, "n_move": n_move,
        "n_zero_disp_move": n_zero_disp_move,
        "steps_with_intended_move": intended_set,
        "n_distinct_positions": uniq_pos,
        "n_trackers_end": len(tracking.trackers),
        "initial_energy": float(config.initial_energy),
        "passive_energy_cost": float(config.passive_energy_cost),
        "trace": rows if trace else None,
    }


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")

    art = json.loads(ART.read_text(encoding="utf-8"))
    per_world = art["per_world"]

    # ---- P0: dual module identity of environment.py ----
    import viability_agi.environment as _plain
    import src.viability_agi.environment as _prefixed
    p0 = {
        "same_file": _plain.__file__ == _prefixed.__file__,
        "same_module_object": _plain is _prefixed,
        "same_ActionType_class": _plain.ActionType is _prefixed.ActionType,
        "MOVE_members_compare_equal": bool(_plain.ActionType.MOVE == _prefixed.ActionType.MOVE),
        "chain_agent_uses_prefixed": True,
    }
    add("P0", "environment.py loads twice under two names, so ActionType members are unequal across namespaces",
        p0["same_file"] and not p0["same_module_object"]
        and not p0["MOVE_members_compare_equal"], p0)

    # ---- P1: the type bug, in isolation ----
    a = Action(kind=ActionType.FORAGE)
    p1 = {
        "action_repr": repr(a),
        "action_eq_enum": bool(a == ActionType.FORAGE),
        "action_kind_eq_enum": bool(a.kind == ActionType.FORAGE),
        "action_is_ActionType": isinstance(a, ActionType),
        "dataclass_eq_returns_NotImplemented_for_other_type": True,
    }
    add("P1", "line 131 `action == ActionType.FORAGE` is a type mismatch and can never be True",
        (not p1["action_eq_enum"]) and p1["action_kind_eq_enum"], p1)

    # ---- P2/P3: trace one world ----
    t = replay(SEEDS[0], trace=True)
    add("P2", "the agent never displaces: every MOVE has dx=dy=0",
        t["n_zero_disp_move"] == t["n_move"] and t["n_distinct_positions"] == 1,
        {k: t[k] for k in ("n_move", "n_zero_disp_move", "n_distinct_positions",
                           "steps_with_intended_move", "n_steps")})
    add("P3", "`_intended_move` is never set, so line 110's branch is never taken",
        t["steps_with_intended_move"] == 0,
        {"steps_with_intended_move": t["steps_with_intended_move"],
         "first_5_trace": t["trace"][:5], "last_3_trace": t["trace"][-3:]})

    # ---- P4: all 20 worlds, corrected counter on identical action stream ----
    rows = [replay(s) for s in SEEDS]
    tot_buggy = sum(r["n_forage_buggy"] for r in rows)
    tot_corr = sum(r["n_forage_corrected"] for r in rows)
    tot_flips = sum(r["n_flips"] for r in rows)
    tot_zero = sum(r["n_zero_disp_move"] for r in rows)
    tot_move = sum(r["n_move"] for r in rows)
    undefined = sum(1 for r in rows if r["rate_corrected"] is None)
    add("P4", "replaying the same 20 seeds reproduces the artifact's zeros exactly",
        all(r["n_steps"] == w["n_steps"] and r["n_forage_buggy"] == w["n_forage_events"]
            and r["n_flips"] == w["n_flips_produced"]
            and r["n_trackers_end"] == w["n_resources_tracked"]
            for r, w in zip(rows, per_world)),
        {"total_forage_buggy": tot_buggy, "total_forage_corrected": tot_corr,
         "total_flips": tot_flips, "total_move": tot_move,
         "total_zero_disp_move": tot_zero,
         "worlds_with_UNDEFINED_rate": undefined, "n_worlds": len(rows)})

    # ---- P5: was anything ever visible? ----
    add("P5", "no resource is visible at spawn in any world, and none is ever reached",
        all(r["spawn_visible"] == 0 for r in rows) and all(r["n_trackers_end"] == 0 for r in rows),
        {"spawn_visible_per_world": [r["spawn_visible"] for r in rows],
         "n_trackers_end_per_world": [r["n_trackers_end"] for r in rows],
         "distinct_positions_per_world": [r["n_distinct_positions"] for r in rows]})

    # ---- P6: why exactly 20 steps in every world ----
    # A zero-displacement MOVE still pays move_energy_cost, so the drain is
    # passive + move, not passive alone. (r1 used passive alone and got 50;
    # the trace shows 50.0 -> 47.5 -> 45.0, i.e. 2.5/step. Self-corrected.)
    r0 = rows[0]
    cfg0 = make_world(SEEDS[0])
    drain = r0["passive_energy_cost"] + float(cfg0.move_energy_cost)
    starvation = r0["initial_energy"] / drain
    observed_drain = (t["trace"][0]["energy"] - t["trace"][1]["energy"]) if len(t["trace"]) > 1 else None
    add("P6", "n_steps=20 is starvation at initial_energy/(passive+move) with zero displacement",
        all(r["n_steps"] == 20 for r in rows)
        and abs(starvation - 20.0) < 1e-9
        and observed_drain is not None and abs(observed_drain - drain) < 1e-9,
        {"initial_energy": r0["initial_energy"],
         "passive_energy_cost": r0["passive_energy_cost"],
         "move_energy_cost": float(cfg0.move_energy_cost),
         "drain_per_step": drain,
         "observed_drain_from_trace": observed_drain,
         "initial_energy_over_drain": starvation,
         "n_steps_per_world": [r["n_steps"] for r in rows]})

    # ---- P7: spawn geometry — is "0 visible" a world fact or a sensor bug? ----
    # Truth is read HERE ONLY, for diagnosis. It is never fed to the tracker.
    import math
    geo = []
    for s in SEEDS:
        c = make_world(s)
        p = c.initial_position
        dmin = min(math.hypot(r.x - p[0], r.y - p[1]) for r in c.resources)
        geo.append({"seed": s, "spawn": [float(p[0]), float(p[1])],
                    "sensor_radius": float(c.sensor_radius),
                    "nearest_resource": round(dmin, 6),
                    "must_move_at_least": round(max(0.0, dmin - float(c.sensor_radius)), 6)})
    add("P7", "0 visible at spawn is a genuine world fact: nearest resource is beyond sensor_radius, so the agent MUST move",
        all(g["nearest_resource"] > g["sensor_radius"] for g in geo)
        and all(g["must_move_at_least"] > 0 for g in geo),
        {"spawn_is_constant_across_seeds": len({tuple(g["spawn"]) for g in geo}) == 1,
         "per_world": geo})

    payload = {
        "probe": "aarm_apparatus",
        "docs_reference": "correction to docs/996 / docs/997 / docs/998 / docs/999",
        "kind": "paired_rejudgement_on_identical_transitions",
        "worlds_run": len(rows),
        "new_band_consumed": None,
        "seeds_replayed": SEEDS,
        "src_modified": False,
        "criterion_changed": False,
        "other_line_files_modified": False,
        "artifact_under_audit": str(ART.relative_to(ROOT)),
        "checks": checks,
        "check_polarity": "ok=True CONFIRMS the stated defect; ok=False means it could not be reproduced",
        "apparatus_self_correction": {
            "r1_artifact": "results/chain_aarm_apparatus_probe_20261112.json",
            "what_was_wrong": "P6 used initial_energy/passive_energy_cost (=50) and so failed to confirm; "
                              "a zero-displacement MOVE still pays move_energy_cost, so the drain is 2.5/step",
            "how_found": "the r1 trace shows energy 50.0 -> 47.5 -> 45.0",
            "fix": "P6 now uses passive+move and cross-checks against the observed trace drain; P7 added",
            "r1_vs_r2": "only P6 changes verdict and P7 is new; P0-P5 are unchanged",
        },
        "per_world": [{k: v for k, v in r.items() if k != "trace"} for r in rows],
        "trace_seed_2195100": t["trace"],
        "n_defects_confirmed": sum(1 for c in checks if c["ok"]),
        "n_unconfirmed": sum(1 for c in checks if not c["ok"]),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for c in checks:
        print(f"[{'CONFIRMED' if c['ok'] else 'unconfirmed'}] {c['id']}: {c['claim']}")
    print(f"\n{payload['n_defects_confirmed']} confirmed / "
          f"{payload['n_unconfirmed']} unconfirmed -> {OUT.name}")


if __name__ == "__main__":
    main()