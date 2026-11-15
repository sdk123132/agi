"""Feasibility pre-check for the invariant-anchored route (hard rule 2 triple).

Runs OFFLINE on the already-consumed probe band 2195100-2195119. No new band.
The action stream is produced by the UNCHANGED docs/1004 repaired policy, so the
two scorers below see bit-identical observations and bites.

Q1  repeat measurement: resources are static and sensor noise is drawn from
    random.Random(f"{seed}:{eid}:{step}"), i.e. independent across steps for a
    fixed entity. Does averaging k observations of the same invariant shrink
    localisation error, and is k > 1 actually available?

Q2  r-known re-scoring: agents.py:199 hands the OFFICIAL baseline
    interaction_radius=config.interaction_radius. The chain device instead
    gates "in" on r_lo > 0, i.e. on learning a body constant it was never
    given. Re-score the SAME event stream with r pinned to the config value
    and count decidable events. Isolates criterion artifact from world fact.

Q3  bite-pair lens: two landed bites at separation d certify
    q in disk(p1,r) & disk(p2,r), a lens of axial width 2r-d. Sweep d and
    measure, against truth for SCORING ONLY, how often both land and how
    small the certified region gets. No noise model is used anywhere.

Truth is read only for scoring. src/ is not modified.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from src.viability_agi.episode import make_world
from src.viability_agi.environment import ViabilityEnv, ActionType, Action

_spec = importlib.util.spec_from_file_location(
    "qual1004", ROOT / "scripts" / "_chain_aarm_repaired_qualification.py")
_q = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_q)
Tracker = _q.Tracker

OUT = ROOT / "results" / "chain_invariant_anchor_precheck_20261112.json"
SEEDS = _q.SEEDS
HORIZON = _q.HORIZON
D_SWEEP = [0.5, 1.0, 1.2, 1.4, 1.6, 1.8, 1.9, 1.95]


def replay(seed):
    """Same policy as docs/1004; two passive scorers on one event stream."""
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    tr = Tracker()                      # drives the policy (unchanged)
    trk = Tracker()                     # passive, r pinned to the config value
    r = float(cfg.interaction_radius)
    trk.r_lo = trk.r_hi = r

    wp = _q.sweep_waypoints(cfg.width, cfg.height, obs.position)
    wi = 0
    prev_visible: set = set()
    seen_obs: dict[str, list] = {}
    truth = {e.entity_id: (e.x, e.y) for e in cfg.resources}

    n_forage = 0
    dec_free = dec_pinned = 0
    in_free = in_pinned = 0
    out_free = out_pinned = 0
    empty_pinned = 0
    landed_p = []
    steps = 0

    for step in range(HORIZON):
        if not obs.alive:
            break
        p = tuple(obs.position)
        visible = {e.entity_id: (e.x, e.y, e.remaining_energy)
                   for e in obs.visible_resources}
        for eid, (x, y, _rem) in visible.items():
            seen_obs.setdefault(eid, []).append((x, y, step))
        curr = set(visible)
        tr.observe(p, visible, step)
        trk.observe(p, visible, step)
        prev_visible = curr

        cls = tr.classify(p)
        action = None
        if any(v == "in" for v in cls.values()):
            action = Action(kind=ActionType.FORAGE)
        else:
            near = [e for e in obs.visible_resources
                    if e.remaining_energy is not None and e.remaining_energy > 0
                    and math.hypot(e.x - p[0], e.y - p[1]) <= r]
            if near:
                action = Action(kind=ActionType.FORAGE)
            elif obs.energy < _q.SURVIVAL_ENERGY and obs.visible_resources:
                e = min(obs.visible_resources,
                        key=lambda z: math.hypot(z.x - p[0], z.y - p[1]))
                action = _q._step_toward(p, (e.x, e.y), cfg.max_move_distance)
            elif tr.Q:
                eid = max(tr.Q, key=lambda e: int(tr.Q[e].sum()))
                best, best_key = None, None
                for k in range(_q.N_CAND):
                    ang = 2.0 * math.pi * k / _q.N_CAND
                    cand = (p[0] + _q.CAND_RADIUS * math.cos(ang),
                            p[1] + _q.CAND_RADIUS * math.sin(ang))
                    cand = (min(cfg.width, max(0.0, cand[0])),
                            min(cfg.height, max(0.0, cand[1])))
                    s = _q.split_score(tr, eid, p, cand)
                    key = (-s, math.hypot(cand[0] - p[0], cand[1] - p[1]))
                    if best_key is None or key < best_key:
                        best_key, best = key, cand
                action = _q._step_toward(p, best, cfg.max_move_distance)
            else:
                while wi < len(wp) and math.hypot(wp[wi][0] - p[0], wp[wi][1] - p[1]) < 0.5:
                    wi += 1
                target = wp[wi] if wi < len(wp) else (cfg.width / 2, cfg.height / 2)
                action = _q._step_toward(p, target, cfg.max_move_distance)

        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            n_forage += 1
            eid = sr.info.get("consumed_resource_id")
            landed = eid is not None
            if landed:
                landed_p.append((p, eid))
            tr.bite(p, landed, eid, headroom_ok)
            trk.bite(p, landed, eid, headroom_ok)
            c1, c2 = tr.classify(p), trk.classify(p)
            if any(v == "in" for v in c1.values()):
                in_free += 1
            if any(v == "out" for v in c1.values()):
                out_free += 1
            if any(v in ("in", "out") for v in c1.values()):
                dec_free += 1
            if any(v == "in" for v in c2.values()):
                in_pinned += 1
            if any(v == "out" for v in c2.values()):
                out_pinned += 1
            if any(v in ("in", "out") for v in c2.values()):
                dec_pinned += 1
            empty_pinned += sum(1 for v in c2.values() if v == "empty")

        obs = sr.observation
        steps = step + 1
        if sr.done:
            break

    # ---- Q1: repeat measurement of a static invariant ----
    q1 = []
    for eid, lst in seen_obs.items():
        if eid not in truth:
            continue
        tq = truth[eid]
        arr = np.array([(x, y) for x, y, _s in lst])
        k = len(lst)
        mean = arr.mean(axis=0)
        # data-derived bound, no assumed distribution: half the max pairwise spread
        spread = float(np.max(np.linalg.norm(arr[:, None, :] - arr[None, :, :], axis=-1))) if k > 1 else 0.0
        q1.append({
            "eid": eid, "k": k,
            "err_first": round(math.hypot(arr[0][0] - tq[0], arr[0][1] - tq[1]), 6),
            "err_last": round(math.hypot(arr[-1][0] - tq[0], arr[-1][1] - tq[1]), 6),
            "err_mean": round(math.hypot(mean[0] - tq[0], mean[1] - tq[1]), 6),
            "half_spread": round(spread / 2.0, 6),
            "mean_within_r": bool(math.hypot(mean[0] - tq[0], mean[1] - tq[1]) <= r),
            "last_within_r": bool(math.hypot(arr[-1][0] - tq[0], arr[-1][1] - tq[1]) <= r),
            "truth_in_disk_of_half_spread": bool(
                math.hypot(mean[0] - tq[0], mean[1] - tq[1]) <= spread / 2.0 + 1e-9),
        })

    # ---- Q3: bite-pair lens geometry, scored against truth ----
    q3 = {d: {"n": 0, "both_land": 0, "lens_area": [], "lens_max_radius": [],
              "certifies_in": 0} for d in D_SWEEP}
    for eid, lst in seen_obs.items():
        if eid not in truth or len(lst) < 1:
            continue
        tq = truth[eid]
        arr = np.array([(x, y) for x, y, _s in lst])
        qh = arr.mean(axis=0)
        ex, ey = qh[0] - tq[0], qh[1] - tq[1]
        # axis chosen from the estimate only (truth never enters the design)
        nrm = math.hypot(ex, ey)
        u = (1.0, 0.0) if nrm < 1e-12 else (ex / nrm, ey / nrm)
        for d in D_SWEEP:
            p1 = (qh[0] - d / 2 * u[0], qh[1] - d / 2 * u[1])
            p2 = (qh[0] + d / 2 * u[0], qh[1] + d / 2 * u[1])
            l1 = math.hypot(p1[0] - tq[0], p1[1] - tq[1]) <= r
            l2 = math.hypot(p2[0] - tq[0], p2[1] - tq[1]) <= r
            rec = q3[d]
            rec["n"] += 1
            if l1 and l2:
                rec["both_land"] += 1
                half_ax = r - d / 2.0
                half_tr = math.sqrt(max(0.0, r * r - (d / 2.0) ** 2))
                # lens area of two disks radius r at separation d
                area = 2 * r * r * math.acos(min(1.0, d / (2 * r))) - \
                    (d / 2.0) * math.sqrt(max(0.0, 4 * r * r - d * d))
                rec["lens_area"].append(round(area, 6))
                rec["lens_max_radius"].append(round(math.hypot(half_ax, half_tr), 6))
                # "in" at the lens centre with r known: every lens point within r?
                if math.hypot(half_ax, half_tr) <= r:
                    rec["certifies_in"] += 1
    for d in D_SWEEP:
        rec = q3[d]
        for key in ("lens_area", "lens_max_radius"):
            vals = rec[key]
            rec["median_" + key] = round(float(np.median(vals)), 6) if vals else None
            del rec[key]
        rec["frac_both_land"] = round(rec["both_land"] / rec["n"], 6) if rec["n"] else None

    return {
        "seed": seed, "n_steps": steps, "n_forage": n_forage,
        "decidable_r_free": dec_free, "decidable_r_pinned": dec_pinned,
        "in_r_free": in_free, "in_r_pinned": in_pinned,
        "out_r_free": out_free, "out_r_pinned": out_pinned,
        "n_empty_feasible_r_pinned": empty_pinned,
        "n_landed": len(landed_p),
        "r_pinned": r,
        "q1_resources": q1,
        "q3_lens": {str(d): q3[d] for d in D_SWEEP},
    }


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    rows = [replay(s) for s in SEEDS]

    allq1 = [r for row in rows for r in row["q1_resources"]]
    ks = [r["k"] for r in allq1]
    multi = [r for r in allq1 if r["k"] > 1]
    agg = {
        "n_worlds": len(rows),
        "n_resources_observed": len(allq1),
        "median_k": float(np.median(ks)) if ks else None,
        "max_k": max(ks) if ks else None,
        "frac_k_gt_1": round(len(multi) / len(allq1), 6) if allq1 else None,
        "median_err_last": round(float(np.median([r["err_last"] for r in allq1])), 6),
        "median_err_mean": round(float(np.median([r["err_mean"] for r in allq1])), 6),
        "median_err_mean_multi_only": round(float(np.median([r["err_mean"] for r in multi])), 6) if multi else None,
        "median_err_last_multi_only": round(float(np.median([r["err_last"] for r in multi])), 6) if multi else None,
        "frac_mean_within_r": round(sum(r["mean_within_r"] for r in allq1) / len(allq1), 6),
        "frac_last_within_r": round(sum(r["last_within_r"] for r in allq1) / len(allq1), 6),
        "n_truth_in_disk_of_half_spread": sum(r["truth_in_disk_of_half_spread"] for r in allq1),
        "total_forage": sum(r["n_forage"] for r in rows),
        "total_decidable_r_free": sum(r["decidable_r_free"] for r in rows),
        "total_decidable_r_pinned": sum(r["decidable_r_pinned"] for r in rows),
        "total_in_r_free": sum(r["in_r_free"] for r in rows),
        "total_in_r_pinned": sum(r["in_r_pinned"] for r in rows),
        "total_out_r_pinned": sum(r["out_r_pinned"] for r in rows),
        "total_empty_feasible_r_pinned": sum(r["n_empty_feasible_r_pinned"] for r in rows),
        "total_landed": sum(r["n_landed"] for r in rows),
    }
    tf = agg["total_forage"]
    agg["rate_r_free"] = agg["total_decidable_r_free"] / tf if tf else None
    agg["rate_r_pinned"] = agg["total_decidable_r_pinned"] / tf if tf else None

    lens = {}
    for d in D_SWEEP:
        n = sum(row["q3_lens"][str(d)]["n"] for row in rows)
        bl = sum(row["q3_lens"][str(d)]["both_land"] for row in rows)
        ci = sum(row["q3_lens"][str(d)]["certifies_in"] for row in rows)
        areas = [row["q3_lens"][str(d)]["median_lens_area"] for row in rows
                 if row["q3_lens"][str(d)]["median_lens_area"] is not None]
        lens[str(d)] = {
            "n": n, "both_land": bl, "frac_both_land": round(bl / n, 6) if n else None,
            "certifies_in": ci,
            "median_of_per_world_median_lens_area": round(float(np.median(areas)), 6) if areas else None,
        }

    payload = {
        "probe": "invariant_anchor_feasibility_precheck",
        "kind": "offline_precheck_on_already_consumed_seeds",
        "band": [SEEDS[0], SEEDS[-1]],
        "new_band_consumed": None,
        "src_modified": False,
        "policy_unchanged_from": "docs/1004 repaired qualification",
        "truth_used_for_scoring_only": True,
        "questions": {
            "Q1": "does averaging k observations of a static resource shrink error, and is k>1 available",
            "Q2": "does pinning r to the config value (as agents.py:199 gives the baseline) change the decidable rate on the SAME event stream",
            "Q3": "is there a bite separation d where both bites land often and the certified lens is small",
        },
        "aggregate": agg,
        "Q3_lens_sweep": lens,
        "per_world": [{k: v for k, v in row.items() if k not in ("q1_resources", "q3_lens")}
                      for row in rows],
        "q1_all_resources": allq1,
        "caveats": [
            "Q2 is a re-scoring, not a new policy: the r-pinned tracker never drives an action, so a higher decidable rate does NOT by itself imply a survival gain.",
            "Q3 designs the bite axis from the estimate only; truth enters solely to score whether both bites land. It is a geometry feasibility check, not a run life.",
            "half_spread is a data-derived bound with no assumed noise distribution; Gaussian noise is unbounded, so its soundness rate is measured, not guaranteed.",
        ],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(agg, ensure_ascii=False, indent=1))
    print("\nQ3 lens sweep:")
    print(json.dumps(lens, ensure_ascii=False, indent=1))
    print(f"\n-> {OUT.name}")


if __name__ == "__main__":
    main()