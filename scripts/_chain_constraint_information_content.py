"""How much SOUND, non-vacuous causal information does the constraint set carry?

docs/1004 established that the pre-registered metric (decidable FORAGE rate) sits
on a structurally vacuous channel: r_lo = max(0, min_d - cr) is 0 whenever the
bite position p lies inside the feasible region, and
results/chain_rlo_bootstrap_resolution_test_20261112.json shows p's own cell was
feasible at 147/147 landed bites (h=0.25), 27/27 (h=0.125), 10/10 (h=0.0625).
So r_lo == 0 at EVERY resolution -- a localisation obstruction, not a grid one.

That closes the "certify a hit" channel. It does NOT by itself show the route
carries no information. This probe measures what the accumulated constraints DO
license, so the owner can judge option B/C (task #14) on numbers rather than on
a floor measured against one unreachable channel:

  L1  soundness: is the true position retained in Q_e for every tracked resource?
  L2  non-vacuity: what fraction of the declared box does Q_e exclude?
  L3  localisation shape: bounding-box area and diameter of Q_e vs the whole box
  L4  readable negative claims: "resource e is NOT in region X" -- how large is X,
      and is it verified correct against truth?
  L5  does any resource localise to a small region (<= 1/16 of box)?

OFFLINE. Same already-consumed seeds 2195100-2195119. No new band, no src edit,
no criterion change. Truth is read ONLY to score soundness, never fed to the
tracker. This probe proposes no metric and changes no verdict.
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

OUT = ROOT / "results" / "chain_constraint_information_content_20261112.json"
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

    wp = sweep_waypoints(cfg.width, cfg.height, obs.position)
    wi = 0
    prev_visible: set = set()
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
            tr.bite(p, eid is not None, eid, headroom_ok)
            if any(v in ("in", "out") for v in tr.classify(p).values()):
                n_decidable += 1
        obs = sr.observation
        steps = step + 1
        if sr.done:
            break

    # ---- score the final constraint set ----
    n = tr.n
    res = []
    for eid, q in tr.Q.items():
        k = int(q.sum())
        if k == 0:
            res.append({"eid": eid, "Q_size": 0, "empty": True})
            continue
        idx = np.flatnonzero(q)
        ii, jj = idx // n, idx % n
        cx, cy = tr.gx[idx], tr.gy[idx]
        bw = (int(ii.max()) - int(ii.min()) + 1) * H
        bh = (int(jj.max()) - int(jj.min()) + 1) * H
        # diameter: max pairwise distance is O(k^2); use the bounding-box diagonal
        # as an upper bound and the max distance from the centroid as a lower proxy
        mx, my = float(cx.mean()), float(cy.mean())
        rad = float(np.max(np.hypot(cx - mx, cy - my)))
        tq = truth.get(eid)
        retained = None
        if tq is not None:
            ti, tj = int(tq[0] / H), int(tq[1] / H)
            retained = bool(0 <= ti < n and 0 <= tj < n and q[ti * n + tj])
        res.append({
            "eid": eid, "Q_size": k, "empty": False,
            "Q_frac": k / tr.ncell,
            "excluded_frac": 1.0 - k / tr.ncell,
            "bbox_w": round(bw, 4), "bbox_h": round(bh, 4),
            "bbox_area_frac": (bw * bh) / (BOX * BOX),
            "max_radius_from_centroid": round(rad, 4),
            "truth_retained": retained,
            "localised_le_1_16": k <= tr.ncell / 16,
        })
    ok = [r for r in res if not r["empty"]]
    return {
        "seed": seed, "n_steps": steps, "n_forage": n_forage, "n_decidable": n_decidable,
        "n_tracked": len(res), "n_empty": sum(1 for r in res if r["empty"]),
        "n_truth_retained": sum(1 for r in ok if r["truth_retained"] is True),
        "n_truth_checked": sum(1 for r in ok if r["truth_retained"] is not None),
        "median_excluded_frac": float(np.median([r["excluded_frac"] for r in ok])) if ok else None,
        "max_excluded_frac": max((r["excluded_frac"] for r in ok), default=None),
        "median_bbox_area_frac": float(np.median([r["bbox_area_frac"] for r in ok])) if ok else None,
        "n_localised_le_1_16": sum(1 for r in ok if r["localised_le_1_16"]),
        "resources": res,
    }


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    rows = [run(s) for s in SEEDS]
    allres = [r for w in rows for r in w["resources"] if not r["empty"]]
    checked = [r for r in allres if r["truth_retained"] is not None]
    retained = [r for r in checked if r["truth_retained"]]
    agg = {
        "n_worlds": len(rows),
        "total_resources_tracked": sum(w["n_tracked"] for w in rows),
        "total_empty_feasible": sum(w["n_empty"] for w in rows),
        "L1_truth_checked": len(checked),
        "L1_truth_retained": len(retained),
        "L1_soundness_rate": (len(retained) / len(checked)) if checked else None,
        "L2_median_excluded_frac": float(np.median([r["excluded_frac"] for r in allres])),
        "L2_mean_excluded_frac": float(np.mean([r["excluded_frac"] for r in allres])),
        "L2_max_excluded_frac": max(r["excluded_frac"] for r in allres),
        "L2_resources_excluding_gt_half": sum(1 for r in allres if r["excluded_frac"] > 0.5),
        "L3_median_bbox_area_frac": float(np.median([r["bbox_area_frac"] for r in allres])),
        "L3_min_bbox_area_frac": min(r["bbox_area_frac"] for r in allres),
        "L3_median_max_radius": float(np.median([r["max_radius_from_centroid"] for r in allres])),
        "L5_resources_localised_le_1_16": sum(1 for r in allres if r["localised_le_1_16"]),
        "total_forage": sum(w["n_forage"] for w in rows),
        "total_decidable": sum(w["n_decidable"] for w in rows),
    }
    payload = {
        "probe": "constraint_information_content",
        "kind": "offline_diagnostic_on_already_consumed_seeds",
        "docs_reference": "feasibility evidence for owner option B/C (task #14); changes no verdict",
        "worlds_run": len(rows), "new_band_consumed": None,
        "src_modified": False, "criterion_changed": False,
        "truth_used_for_scoring_only": True,
        "grid": {"h": H, "box": BOX, "n_cells": int(round(BOX / H)) ** 2},
        "aggregate": agg,
        "per_world": [{k: v for k, v in w.items() if k != "resources"} for w in rows],
        "resources": allres,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(agg, ensure_ascii=False, indent=2))
    print(f"-> {OUT.name}")


if __name__ == "__main__":
    main()