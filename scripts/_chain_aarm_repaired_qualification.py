"""A-arm apparatus QUALIFICATION after docs/996's 0/0 closure (correction probe).

docs/996 closed the true-position route because "P and A both < 0.05". The P arm
is a genuine measured zero (0/1375, 0/1828) and is NOT disputed here. The A arm
is 0/0: _chain_v05_tracking_aarm_test.py:171 turns an undefined rate into 0.0,
which trips :248's `< 0.05`. The apparatus probe
(results/chain_aarm_apparatus_probe_r2_20261112.json, 8/8 confirmed) shows why
the denominator is empty: all 400 MOVEs across 20 worlds had dx=dy=0, every life
occupied exactly 1 distinct position, no resource was ever visible, no tracker
was ever created, and every life starved at step 20 = 50.0/(1.0+1.5).

This script repairs the plumbing and re-measures on the SAME 20 seeds, so the
comparison is paired. It is an APPARATUS QUALIFICATION, not the pre-registered
main A-arm run: it makes no route claim and consumes no new band.

Device: the shared-r Tracker from _chain_v05_tracking_feasibility.py (docs/993),
which retained truth 509/509 and whose r bracket is system-level. The src module
tracking.py is NOT used and NOT modified (its T2/T3 per-resource r defects are
recorded in docs/995/1002; the parallel line owns that file).

Faithful to docs/991 §4: candidate choice maximises the number of Q_e cells the
visibility-flip half-plane would exclude; ties break on minimum movement cost.
No probability, no fitting.

DECLARED DEVIATIONS (not pre-registered, recorded in the payload):
  D-a  bootstrap sweep: before any resource is visible there is no Q_e, so §4's
       rule is undefined. A deterministic lawnmower sweep acquires first sight.
  D-b  survival forage: §4 alone never forages until r_lo is raised, so the agent
       starves. A bite is also taken when an OBSERVED resource is within
       interaction_radius. This is a heuristic, not a tracker-certified hit; the
       decidable metric is still computed from tracker.classify only.
  D-c  approach: when energy is low and a resource is visible, move toward its
       observed position.
  D-d  horizon 300 (docs/991 main-run horizon), not the parallel script's 100.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.viability_agi.episode import make_world  # noqa: E402
from src.viability_agi.environment import ViabilityEnv, ActionType, Action  # noqa: E402

OUT = ROOT / "results" / "chain_aarm_repaired_qualification_r2_20261112.json"
SEEDS = list(range(2195100, 2195120))
HORIZON = 300
N_CAND = 12
CAND_RADIUS = 3.0
SWEEP_STEP = 2.0
SURVIVAL_ENERGY = 30.0

_spec = importlib.util.spec_from_file_location(
    "feas993", ROOT / "scripts" / "_chain_v05_tracking_feasibility.py")
_feas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_feas)
Tracker = _feas.Tracker


def sweep_waypoints(width, height, start):
    """Deterministic lawnmower; spacing SWEEP_STEP < sensor_radius so rows overlap."""
    pts = []
    y = SWEEP_STEP
    row = 0
    while y < height:
        xs = np.arange(SWEEP_STEP, width, SWEEP_STEP)
        if row % 2:
            xs = xs[::-1]
        for x in xs:
            pts.append((float(x), float(y)))
        y += SWEEP_STEP
        row += 1
    return pts


def split_score(tracker, eid, p, cand):
    """docs/991 §4: cells of Q_e excluded by the flip half-plane |p-q| < |cand-q|."""
    q = tracker.Q.get(eid)
    if q is None or not q.any():
        return 0
    ax, ay = cand[0] - p[0], cand[1] - p[1]
    rhs = (cand[0] ** 2 + cand[1] ** 2 - p[0] ** 2 - p[1] ** 2) / 2.0
    m = (abs(ax) + abs(ay)) * tracker.h / 2.0
    keep = (ax * tracker.gx + ay * tracker.gy) < rhs + m
    return int((q & ~keep).sum())


def run(seed):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    tr = Tracker()

    wp = sweep_waypoints(cfg.width, cfg.height, obs.position)
    wi = 0
    n_forage = n_decidable = n_amb = n_empty = 0
    n_flip_observed = 0
    prev_visible: set = set()
    positions = [tuple(obs.position)]
    kinds = {"move": 0, "forage": 0, "rest": 0, "sense": 0}
    n_zero_disp = 0
    steps = 0
    cert_hit_forage = 0
    heur_forage = 0
    n_landed = n_missed = 0
    landed_min_d: list[float] = []
    in_events = out_events = 0

    for step in range(HORIZON):
        if not obs.alive:
            break
        p = tuple(obs.position)

        visible = {r.entity_id: (r.x, r.y, r.remaining_energy)
                   for r in obs.visible_resources}
        curr = set(visible)
        n_flip_observed += len(curr ^ prev_visible)
        tr.observe(p, visible, step)
        prev_visible = curr

        cls = tr.classify(p)
        n_empty += sum(1 for v in cls.values() if v == "empty")

        # --- action selection ---
        action = None
        if any(v == "in" for v in cls.values()):
            action = Action(kind=ActionType.FORAGE)      # tracker-certified
            cert_hit_forage += 1
        else:
            near = [r for r in obs.visible_resources
                    if r.remaining_energy is not None and r.remaining_energy > 0
                    and math.hypot(r.x - p[0], r.y - p[1]) <= cfg.interaction_radius]
            if near:
                action = Action(kind=ActionType.FORAGE)  # D-b heuristic
                heur_forage += 1
            elif obs.energy < SURVIVAL_ENERGY and obs.visible_resources:
                r = min(obs.visible_resources,
                        key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
                action = _step_toward(p, (r.x, r.y), cfg.max_move_distance)  # D-c
            elif tr.Q:
                eid = max(tr.Q, key=lambda e: int(tr.Q[e].sum()))
                best, best_key = None, None
                for k in range(N_CAND):
                    ang = 2.0 * math.pi * k / N_CAND
                    cand = (p[0] + CAND_RADIUS * math.cos(ang),
                            p[1] + CAND_RADIUS * math.sin(ang))
                    cand = (min(cfg.width, max(0.0, cand[0])),
                            min(cfg.height, max(0.0, cand[1])))
                    s = split_score(tr, eid, p, cand)
                    cost = math.hypot(cand[0] - p[0], cand[1] - p[1])
                    key = (-s, cost)            # §4: max split, then min cost
                    if best_key is None or key < best_key:
                        best_key, best = key, cand
                action = _step_toward(p, best, cfg.max_move_distance)
            else:
                while wi < len(wp) and math.hypot(wp[wi][0] - p[0], wp[wi][1] - p[1]) < 0.5:
                    wi += 1
                target = wp[wi] if wi < len(wp) else (cfg.width / 2, cfg.height / 2)
                action = _step_toward(p, target, cfg.max_move_distance)  # D-a

        if action.kind == ActionType.MOVE:
            kinds["move"] += 1
            if action.dx == 0.0 and action.dy == 0.0:
                n_zero_disp += 1
        else:
            kinds[action.kind.value] += 1

        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            n_forage += 1
            eid = sr.info.get("consumed_resource_id")
            landed = eid is not None
            if landed:
                n_landed += 1
                q = tr.Q.get(eid)
                if q is not None and q.any():
                    landed_min_d.append(float(tr._d2(p)[q].min()))
            else:
                n_missed += 1
            tr.bite(p, landed, eid, headroom_ok)
            c2 = tr.classify(p)
            if any(v == "in" for v in c2.values()):
                in_events += 1
            if any(v == "out" for v in c2.values()):
                out_events += 1
            # per-EVENT, matching docs/993 (n_decidable + n_ambiguous == n_forage)
            if any(v in ("in", "out") for v in c2.values()):
                n_decidable += 1
            else:
                n_amb += 1

        obs = sr.observation
        positions.append(tuple(obs.position))
        steps = step + 1
        if sr.done:
            break

    uniq = len({(round(a, 9), round(b, 9)) for a, b in positions})
    rate = n_decidable / n_forage if n_forage > 0 else None
    medQ = int(np.median([int(q.sum()) for q in tr.Q.values()])) if tr.Q else None
    return {
        "seed": seed, "n_steps": steps, "alive_at_end": bool(obs.alive),
        "n_forage": n_forage, "n_decidable": n_decidable, "n_ambiguous": n_amb,
        "decidable_rate": rate,
        "n_certified_forage": cert_hit_forage, "n_heuristic_forage": heur_forage,
        "n_bite_landed": n_landed, "n_bite_missed": n_missed,
        "landed_min_d_to_Q": [round(v, 6) for v in landed_min_d],
        "max_landed_min_d": round(max(landed_min_d), 6) if landed_min_d else None,
        "cell_radius": tr.cr,
        "n_events_with_any_in": in_events, "n_events_with_any_out": out_events,
        "n_visibility_flips_observed": n_flip_observed,
        "n_empty_feasible": n_empty,
        "n_trackers": len(tr.Q), "median_final_Q": medQ,
        "r_lo": tr.r_lo, "r_hi": None if not math.isfinite(tr.r_hi) else tr.r_hi,
        "action_kinds": kinds, "n_zero_disp_move": n_zero_disp,
        "n_distinct_positions": uniq,
        "energy_end": round(float(obs.energy), 4),
    }


def _step_toward(p, target, maxd):
    dx, dy = target[0] - p[0], target[1] - p[1]
    d = math.hypot(dx, dy)
    if d <= 1e-12:
        return Action(kind=ActionType.REST)
    length = min(d, maxd)
    return Action(kind=ActionType.MOVE, dx=dx / d * length, dy=dy / d * length)


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    rows = [run(s) for s in SEEDS]
    tf = sum(r["n_forage"] for r in rows)
    td = sum(r["n_decidable"] for r in rows)
    undefined = sum(1 for r in rows if r["decidable_rate"] is None)
    payload = {
        "probe": "aarm_repaired_qualification",
        "kind": "paired_apparatus_qualification_on_already_consumed_seeds",
        "docs_reference": "correction to docs/996; implements docs/991 §4 split rule",
        "worlds_run": len(rows), "new_band_consumed": None,
        "seeds": SEEDS, "horizon": HORIZON,
        "src_modified": False, "criterion_changed": False,
        "device": "scripts/_chain_v05_tracking_feasibility.py Tracker (shared r, docs/993)",
        "declared_deviations": {
            "D-a": "deterministic lawnmower bootstrap before first sight (§4 undefined when Q_e empty)",
            "D-b": "survival forage on OBSERVED proximity, not tracker-certified; metric still uses classify only",
            "D-c": "approach nearest observed resource when energy < 30",
            "D-d": "horizon 300, not the parallel script's 100",
        },
        "aggregate": {
            "total_forage": tf, "total_decidable": td,
            "pooled_rate": (td / tf) if tf > 0 else None,
            "worlds_with_UNDEFINED_rate": undefined,
            "total_visibility_flips": sum(r["n_visibility_flips_observed"] for r in rows),
            "total_zero_disp_move": sum(r["n_zero_disp_move"] for r in rows),
            "total_distinct_positions": sum(r["n_distinct_positions"] for r in rows),
            "n_survived_300": sum(1 for r in rows if r["alive_at_end"]),
            "mean_steps": sum(r["n_steps"] for r in rows) / len(rows),
            "total_empty_feasible": sum(r["n_empty_feasible"] for r in rows),
            "total_certified_forage": sum(r["n_certified_forage"] for r in rows),
            "total_heuristic_forage": sum(r["n_heuristic_forage"] for r in rows),
            "total_bite_landed": sum(r["n_bite_landed"] for r in rows),
            "total_bite_missed": sum(r["n_bite_missed"] for r in rows),
            "total_events_with_any_in": sum(r["n_events_with_any_in"] for r in rows),
            "total_events_with_any_out": sum(r["n_events_with_any_out"] for r in rows),
            "worlds_with_r_lo_gt_0": sum(1 for r in rows if r["r_lo"] > 0),
            "max_r_lo_over_worlds": max(r["r_lo"] for r in rows),
            "max_landed_min_d_over_worlds": max(
                (r["max_landed_min_d"] for r in rows if r["max_landed_min_d"] is not None),
                default=None),
            "cell_radius": rows[0]["cell_radius"],
            "flips_per_life_mean": sum(r["n_visibility_flips_observed"] for r in rows) / len(rows),
            "median_final_Q_over_worlds": float(np.median(
                [r["median_final_Q"] for r in rows if r["median_final_Q"] is not None])),
        },
        "per_world": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    a = payload["aggregate"]
    print(json.dumps(a, ensure_ascii=False, indent=2))
    for r in rows[:5]:
        print(f"  seed {r['seed']}: steps={r['n_steps']} forage={r['n_forage']} "
              f"decidable={r['n_decidable']} rate={r['decidable_rate']} "
              f"flips={r['n_visibility_flips_observed']} pos={r['n_distinct_positions']}")
    print(f"-> {OUT.name}")


if __name__ == "__main__":
    main()