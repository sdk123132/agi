"""Does refining the grid start the r_lo bootstrap? (tests docs/1004 §4's own claim)

docs/1004 §4 measured r_lo == 0 in 20/20 worlds and named h=0.25 (via
cr = h*sqrt(2)/2) as "the only mechanistically-grounded loosening point",
pending owner approval. That is a CLAIM ABOUT A FIX, and it was not tested.
This script tests it before the owner acts on it.

Analytic conjecture under test:
  r_lo = max(0, min_d - cr), where min_d = distance from the bite position p to
  the nearest FEASIBLE CELL CENTRE. If the cell CONTAINING p is itself feasible,
  then its centre is within cr of p, so min_d <= cr and r_lo = 0 -- for ANY h.
  Refining h shrinks cr but also shrinks min_d, so the obstruction is
  "p lies inside the feasible region", which is h-INDEPENDENT.
  If that is what the data shows, changing h cannot fix the route, and
  docs/1004 §4's suggested loosening point must be withdrawn.

OFFLINE DIAGNOSTIC. Replays the same already-consumed seeds 2195100-2195119.
No new band, no src modification, no criterion change. h is swept as a
DIAGNOSTIC ONLY -- this is not a proposal to change the pre-registered grid.
True coordinates are read for diagnosis only and never fed to the tracker.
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

OUT = ROOT / "results" / "chain_rlo_bootstrap_resolution_test_20261112.json"
SEEDS = list(range(2195100, 2195120))
HORIZON = 300
SURVIVAL_ENERGY = 30.0

_spec = importlib.util.spec_from_file_location(
    "feas993", ROOT / "scripts" / "_chain_v05_tracking_feasibility.py")
_feas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_feas)
Tracker = _feas.Tracker

_qspec = importlib.util.spec_from_file_location(
    "qual1004", ROOT / "scripts" / "_chain_aarm_repaired_qualification.py")
_qual = importlib.util.module_from_spec(_qspec)
_qspec.loader.exec_module(_qual)
sweep_waypoints = _qual.sweep_waypoints
split_score = _qual.split_score
step_toward = _qual._step_toward


def run(seed, h):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    tr = Tracker(h=h, box=24.0)
    truth = {r.entity_id: (r.x, r.y) for r in cfg.resources}   # diagnosis only

    wp = sweep_waypoints(cfg.width, cfg.height, obs.position)
    wi = 0
    prev_visible: set = set()
    bites = []
    n_forage = n_decidable = 0
    steps = 0

    for step in range(HORIZON):
        if not obs.alive:
            break
        p = tuple(obs.position)
        visible = {r.entity_id: (r.x, r.y, r.remaining_energy)
                   for r in obs.visible_resources}
        curr = set(visible)
        tr.observe(p, visible, step)
        prev_visible = curr
        cls = tr.classify(p)

        if any(v == "in" for v in cls.values()):
            action = Action(kind=ActionType.FORAGE)
        else:
            near = [r for r in obs.visible_resources
                    if r.remaining_energy is not None and r.remaining_energy > 0
                    and math.hypot(r.x - p[0], r.y - p[1]) <= cfg.interaction_radius]
            if near:
                action = Action(kind=ActionType.FORAGE)
            elif obs.energy < SURVIVAL_ENERGY and obs.visible_resources:
                r = min(obs.visible_resources,
                        key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
                action = step_toward(p, (r.x, r.y), cfg.max_move_distance)
            elif tr.Q:
                eid = max(tr.Q, key=lambda e: int(tr.Q[e].sum()))
                best, best_key = None, None
                for k in range(_qual.N_CAND):
                    ang = 2.0 * math.pi * k / _qual.N_CAND
                    cand = (min(cfg.width, max(0.0, p[0] + _qual.CAND_RADIUS * math.cos(ang))),
                            min(cfg.height, max(0.0, p[1] + _qual.CAND_RADIUS * math.sin(ang))))
                    key = (-split_score(tr, eid, p, cand),
                           math.hypot(cand[0] - p[0], cand[1] - p[1]))
                    if best_key is None or key < best_key:
                        best_key, best = key, cand
                action = step_toward(p, best, cfg.max_move_distance)
            else:
                while wi < len(wp) and math.hypot(wp[wi][0] - p[0], wp[wi][1] - p[1]) < 0.5:
                    wi += 1
                target = wp[wi] if wi < len(wp) else (cfg.width / 2, cfg.height / 2)
                action = step_toward(p, target, cfg.max_move_distance)

        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            n_forage += 1
            eid = sr.info.get("consumed_resource_id")
            if eid is not None:
                q = tr.Q.get(eid)
                if q is not None and q.any():
                    d = tr._d2(p)
                    min_d = float(d[q].min())
                    # is the cell CONTAINING p feasible?
                    i = int(p[0] / h)
                    j = int(p[1] / h)
                    n = tr.n
                    p_cell_feasible = bool(0 <= i < n and 0 <= j < n and q[i * n + j])
                    tq = truth[eid]
                    bites.append({
                        "step": step, "min_d": round(min_d, 9),
                        "cr": round(tr.cr, 9),
                        "min_d_minus_cr": round(min_d - tr.cr, 9),
                        "p_cell_feasible": p_cell_feasible,
                        "d_to_true": round(math.hypot(tq[0] - p[0], tq[1] - p[1]), 6),
                        "Q_size": int(q.sum()),
                    })
            tr.bite(p, eid is not None, eid, headroom_ok)
            if any(v in ("in", "out") for v in tr.classify(p).values()):
                n_decidable += 1
        obs = sr.observation
        steps = step + 1
        if sr.done:
            break

    medQ = int(np.median([int(q.sum()) for q in tr.Q.values()])) if tr.Q else None
    n_p_inside = sum(1 for b in bites if b["p_cell_feasible"])
    return {
        "seed": seed, "h": h, "n_cells": tr.ncell, "cr": tr.cr,
        "n_steps": steps, "n_forage": n_forage, "n_decidable": n_decidable,
        "n_landed_bites": len(bites),
        "n_bites_with_p_cell_feasible": n_p_inside,
        "frac_p_cell_feasible": (n_p_inside / len(bites)) if bites else None,
        "max_min_d_minus_cr": max((b["min_d_minus_cr"] for b in bites), default=None),
        "max_min_d": max((b["min_d"] for b in bites), default=None),
        "r_lo_final": tr.r_lo,
        "r_hi_final": None if not math.isfinite(tr.r_hi) else tr.r_hi,
        "median_final_Q": medQ,
        "median_final_Q_frac": (medQ / tr.ncell) if medQ is not None else None,
        "bites": bites,
    }


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")

    # h sweep: full 20 at the pre-registered resolution, fewer at finer ones
    plan = [(0.25, SEEDS), (0.125, SEEDS[:5]), (0.0625, SEEDS[:3])]
    groups = []
    for h, seeds in plan:
        rows = [run(s, h) for s in seeds]
        nb = sum(r["n_landed_bites"] for r in rows)
        npi = sum(r["n_bites_with_p_cell_feasible"] for r in rows)
        groups.append({
            "h": h, "n_worlds": len(rows), "seeds": seeds,
            "n_cells_per_resource": rows[0]["n_cells"], "cr": rows[0]["cr"],
            "total_landed_bites": nb,
            "total_bites_with_p_cell_feasible": npi,
            "frac_p_cell_feasible": (npi / nb) if nb else None,
            "worlds_with_r_lo_gt_0": sum(1 for r in rows if r["r_lo_final"] > 0),
            "max_r_lo": max(r["r_lo_final"] for r in rows),
            "max_min_d_minus_cr_over_bites": max(
                (r["max_min_d_minus_cr"] for r in rows if r["max_min_d_minus_cr"] is not None),
                default=None),
            "total_forage": sum(r["n_forage"] for r in rows),
            "total_decidable": sum(r["n_decidable"] for r in rows),
            "median_final_Q_frac_median": float(np.median(
                [r["median_final_Q_frac"] for r in rows if r["median_final_Q_frac"] is not None])),
            "per_world": [{k: v for k, v in r.items() if k != "bites"} for r in rows],
        })
        g = groups[-1]
        print(f"h={h}: cells={g['n_cells_per_resource']} cr={g['cr']:.6f} "
              f"landed={nb} p_inside={npi} ({g['frac_p_cell_feasible']}) "
              f"r_lo>0 worlds={g['worlds_with_r_lo_gt_0']}/{len(rows)} "
              f"max_r_lo={g['max_r_lo']} dec={g['total_decidable']}/{g['total_forage']}")

    # The conjecture: p inside the feasible region => min_d <= cr => r_lo = 0, at ANY h.
    base = groups[0]
    finer = groups[1:]
    verdict = {
        "conjecture": "if the cell containing the bite position p is feasible then min_d <= cr, "
                      "so r_lo = max(0, min_d - cr) = 0 for ANY h; refining the grid cannot "
                      "start the bootstrap",
        "supported_at_h_025": (base["frac_p_cell_feasible"] is not None
                               and base["frac_p_cell_feasible"] > 0.95
                               and base["max_r_lo"] == 0.0),
        "max_min_d_minus_cr_at_h_025": base["max_min_d_minus_cr_over_bites"],
        "finer_grids_also_r_lo_zero": all(g["max_r_lo"] == 0.0 for g in finer),
        "finer_grids_p_inside_fraction": [g["frac_p_cell_feasible"] for g in finer],
        "implication_for_docs_1004_s4": None,
    }
    if verdict["supported_at_h_025"] and verdict["finer_grids_also_r_lo_zero"]:
        verdict["implication_for_docs_1004_s4"] = (
            "WITHDRAW the suggestion that changing h is a mechanistically-grounded loosening "
            "point. The obstruction is p lying inside the feasible region, which is "
            "h-independent. r_lo > 0 requires Q_e to exclude p's neighbourhood, i.e. to "
            "localise into a shell at distance in (cr, interaction_radius] from p -- a "
            "localisation requirement, not a resolution requirement.")
    else:
        verdict["implication_for_docs_1004_s4"] = (
            "NOT confirmed; h refinement may still matter. See per-group numbers.")

    payload = {
        "probe": "rlo_bootstrap_resolution_test",
        "kind": "offline_diagnostic_on_already_consumed_seeds",
        "docs_reference": "tests docs/1004 §4's own suggested loosening point",
        "worlds_run": sum(len(s) for _, s in plan),
        "new_band_consumed": None, "src_modified": False, "criterion_changed": False,
        "h_sweep_is_diagnostic_only": True,
        "truth_used_for_diagnosis_only": True,
        "groups": groups,
        "verdict": verdict,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(verdict, ensure_ascii=False, indent=2))
    print(f"-> {OUT.name}")


if __name__ == "__main__":
    main()