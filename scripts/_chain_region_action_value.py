"""Does the sound feasible region Q_e have ACTION VALUE? (the gap docs/1005 §4.3 left open)

docs/1005 measured that the constraint set is sound (220/220 truth retained) and
non-vacuous (median 55.28% of the box excluded) but never localises (median bbox
68.13% of the box, only 2/220 reach <= 1/16). It explicitly did NOT test whether
"large-region exclusion" is useful for action. This probe tests it.

The competing estimate is free and already in hand: EVERY tracked resource has
been visible at least once (trackers are created on visibility), so the agent
holds a last observed position for it. Resources in this world are STATIC, so
that observation does not go stale. The question is therefore sharp:

    does Q_e localise the resource better than the last observation it was
    derived from?

If not, the tau-free route buys soundness by discarding the observation's
precision, and no navigation policy built on Q_e can beat one built on the
observation. That is a dominance argument about localisation precision, and it
decides whether retargeting the framework at "region claims" (owner option B/C)
has any action value in THIS world.

Measured per tracked resource:
  obs_err        |last observed position - truth|          (the noise the route refuses to model)
  centroid_err   |centroid(Q_e) - truth|
  Q_max_radius   max distance from centroid(Q_e) to a feasible cell  (search radius implied by Q_e)
  Q_bbox         width/height of Q_e's bounding box
  ratio          Q_max_radius / obs_err

OFFLINE. Same already-consumed seeds 2195100-2195119. No new band, no src edit,
no criterion change. Truth is read ONLY to score estimates afterwards; it is
never fed to the tracker and never used by the policy.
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

OUT = ROOT / "results" / "chain_region_action_value_20261112.json"
SEEDS = list(range(2195100, 2195120))
HORIZON = 300
SURVIVAL_ENERGY = 30.0
H = 0.25
BOX = 24.0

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


def run(seed):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    tr = Tracker(h=H, box=BOX)
    truth = {r.entity_id: (r.x, r.y) for r in cfg.resources}   # scoring only
    last_obs: dict[str, tuple[float, float, int]] = {}         # policy-visible only

    wp = sweep_waypoints(cfg.width, cfg.height, obs.position)
    wi = 0
    n_forage = n_decidable = 0
    steps = 0
    n_sightings = 0

    for step in range(HORIZON):
        if not obs.alive:
            break
        p = tuple(obs.position)
        visible = {}
        for r in obs.visible_resources:
            visible[r.entity_id] = (r.x, r.y, r.remaining_energy)
            last_obs[r.entity_id] = (r.x, r.y, step)   # observed, NOT truth
            n_sightings += 1
        tr.observe(p, visible, step)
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
            tr.bite(p, eid is not None, eid, headroom_ok)
            if any(v in ("in", "out") for v in tr.classify(p).values()):
                n_decidable += 1
        obs = sr.observation
        steps = step + 1
        if sr.done:
            break

    n = tr.n
    res = []
    for eid, q in tr.Q.items():
        k = int(q.sum())
        tq = truth.get(eid)
        lo = last_obs.get(eid)
        if k == 0 or tq is None or lo is None:
            continue
        idx = np.flatnonzero(q)
        cx, cy = tr.gx[idx], tr.gy[idx]
        mx, my = float(cx.mean()), float(cy.mean())
        rad = float(np.max(np.hypot(cx - mx, cy - my)))
        obs_err = math.hypot(lo[0] - tq[0], lo[1] - tq[1])
        cen_err = math.hypot(mx - tq[0], my - tq[1])
        ii, jj = idx // n, idx % n
        res.append({
            "eid": eid,
            "obs_err": round(obs_err, 6),
            "centroid_err": round(cen_err, 6),
            "Q_max_radius": round(rad, 6),
            "Q_size": k, "Q_frac": k / tr.ncell,
            "bbox_w": round((int(ii.max()) - int(ii.min()) + 1) * H, 4),
            "bbox_h": round((int(jj.max()) - int(jj.min()) + 1) * H, 4),
            "ratio_radius_over_obs_err": (rad / obs_err) if obs_err > 1e-12 else None,
            "observation_beats_centroid": obs_err < cen_err,
            "observation_beats_region": obs_err < rad,
            "last_obs_step": lo[2], "steps_total": steps,
            "obs_staleness_steps": steps - lo[2],
        })
    return {"seed": seed, "n_steps": steps, "n_forage": n_forage,
            "n_decidable": n_decidable, "n_sightings": n_sightings,
            "n_scored": len(res), "resources": res}


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    rows = [run(s) for s in SEEDS]
    allr = [r for w in rows for r in w["resources"]]
    ratios = [r["ratio_radius_over_obs_err"] for r in allr
              if r["ratio_radius_over_obs_err"] is not None]

    def med(key):
        v = [r[key] for r in allr if r[key] is not None]
        return float(np.median(v)) if v else None

    agg = {
        "n_worlds": len(rows),
        "n_resources_scored": len(allr),
        "median_obs_err": med("obs_err"),
        "max_obs_err": max(r["obs_err"] for r in allr),
        "median_centroid_err": med("centroid_err"),
        "median_Q_max_radius": med("Q_max_radius"),
        "min_Q_max_radius": min(r["Q_max_radius"] for r in allr),
        "median_ratio_radius_over_obs_err": float(np.median(ratios)) if ratios else None,
        "min_ratio_radius_over_obs_err": min(ratios) if ratios else None,
        "n_observation_beats_centroid": sum(1 for r in allr if r["observation_beats_centroid"]),
        "n_observation_beats_region": sum(1 for r in allr if r["observation_beats_region"]),
        "frac_observation_beats_region": (sum(1 for r in allr if r["observation_beats_region"])
                                          / len(allr)) if allr else None,
        "median_obs_staleness_steps": med("obs_staleness_steps"),
        "total_forage": sum(w["n_forage"] for w in rows),
        "total_decidable": sum(w["n_decidable"] for w in rows),
    }
    dominance = (agg["frac_observation_beats_region"] is not None
                 and agg["frac_observation_beats_region"] == 1.0)
    payload = {
        "probe": "region_action_value",
        "kind": "offline_diagnostic_on_already_consumed_seeds",
        "docs_reference": "closes the gap left open by docs/1005 §4.3 item 2",
        "worlds_run": len(rows), "new_band_consumed": None,
        "src_modified": False, "criterion_changed": False,
        "truth_used_for_scoring_only": True,
        "resources_are_static_in_this_world": True,
        "grid": {"h": H, "box": BOX},
        "aggregate": agg,
        "dominance_finding": {
            "claim": "the last observed position localises the resource better than Q_e "
                     "(both its centroid and its implied search radius) for every scored resource",
            "supported": dominance,
            "frac": agg["frac_observation_beats_region"],
            "implication": (
                "Q_e has no action value over the free observation in this world: the tau-free "
                "route buys soundness by discarding observation precision. Retargeting the "
                "framework at region claims (owner option B/C) cannot beat simply remembering "
                "the last observation, because resources are static and the observation never "
                "goes stale." if dominance else
                "NOT uniform; see per-resource rows before drawing a conclusion."),
            "not_tested": "a direct paired navigation experiment (steps-to-refind with and "
                          "without Q_e) was NOT run; this is a localisation-precision dominance "
                          "argument, not a measured navigation outcome",
        },
        "per_world": [{k: v for k, v in w.items() if k != "resources"} for w in rows],
        "resources": allr,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(agg, ensure_ascii=False, indent=2))
    print("\ndominance supported:", dominance)
    print(f"-> {OUT.name}")


if __name__ == "__main__":
    main()