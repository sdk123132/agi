"""Feasibility probe for the mechanism-edge round. Runs OFFLINE on docs/930 logs.

No new worlds, no src change. Three questions the pre-registration must answer with
numbers instead of hope:

  Q1 resolution   how many validation events can a mechanism get right that a
                  per-action constant interval (the degenerate chain) gets wrong?
  Q2 ceiling      the observation carries sensor_noise_std=0.2 on entity positions,
                  so even the TRUE mechanism with TRUE parameters is not exact.
                  What fraction of events does it miss? D2 cannot be set above this.
  Q3 identity     which parameters are pinned by counted fit events, and does the
                  distance gate bracket cross because of noise?

Usage:
  .venv/Scripts/python.exe -X utf8 scripts/_chain_mech_feasibility.py
"""

from __future__ import annotations

import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import transitions_from_log  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402

# True world constants, read out of episode.make_world / environment.step.
# Used here ONLY as an oracle ceiling, never handed to a learner.
PASSIVE = 1.0
MOVE_COST = 1.5
REST_GAIN = 0.0
CAP = 25.0
MAX_E = 100.0
MAX_I = 100.0
DAMAGE = 12.0
RADIUS = 1.0
MAX_MOVE = 1.0

ARTIFACTS = {
    "2190000": ROOT / "results/chain_certify_2190000_v030_full_r2_20261112.json",
    "2191000": ROOT / "results/chain_certify_2191000_v030_full_r2_20261112.json",
}


def dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def post_position(pre, action) -> tuple[float, float]:
    if action.kind is not ActionType.MOVE:
        return pre.position
    dx, dy = action.dx, action.dy
    norm = math.hypot(dx, dy)
    if norm > MAX_MOVE and norm > 0:
        dx, dy = dx * MAX_MOVE / norm, dy * MAX_MOVE / norm
    return (min(20.0, max(0.0, pre.position[0] + dx)),
            min(20.0, max(0.0, pre.position[1] + dy)))


def nearest_resource(obs, position):
    live = [r for r in obs.visible_resources if (r.remaining_energy or 0.0) > 0.0]
    if not live:
        return None
    return min(live, key=lambda r: dist(position, (r.x, r.y)))


def hazard_count(obs, position, radius=RADIUS) -> int:
    return sum(1 for h in obs.visible_hazards if dist(position, (h.x, h.y)) <= radius)


def oracle(pre, action):
    """True mechanism, evaluated on the NOISY observation the agent actually gets."""
    e0 = max(0.0, pre.energy - PASSIVE)
    pos = post_position(pre, action)
    if action.kind is ActionType.MOVE:
        energy = e0 - MOVE_COST
    elif action.kind is ActionType.REST:
        energy = min(MAX_E, e0 + REST_GAIN)
    elif action.kind is ActionType.FORAGE:
        energy = e0
        target = nearest_resource(pre, pre.position)
        if target is not None and dist(pre.position, (target.x, target.y)) <= RADIUS:
            energy = e0 + max(0.0, min(CAP, target.remaining_energy, MAX_E - e0))
    else:
        energy = e0
    energy = min(MAX_E, max(0.0, energy))
    integrity = min(MAX_I, max(0.0, pre.integrity - DAMAGE * hazard_count(pre, pos)))
    return energy, integrity


def best_interval(values, budget):
    """Widest-count interval of width <= budget, chosen by COUNTING fit events.

    Deterministic, no statistics: maximise the number of events held, tie-break on
    the lower endpoint. Candidates are anchored at every observed value, from both
    ends, so the optimum over this grid is the optimum over all intervals whose
    endpoints are observed values.
    """
    if not values:
        return None
    ordered = sorted(values)
    uniq = sorted(set(values))
    candidates = {(v, v + budget) for v in uniq} | {(v - budget, v) for v in uniq}
    best = None
    for lo, hi in sorted(candidates):
        held = bisect_right(ordered, hi + 1e-9) - bisect_left(ordered, lo - 1e-9)
        key = (-held, lo, hi)
        if best is None or key < best[0]:
            best = (key, lo, hi, held)
    return best[1], best[2], best[3]


def constant_control(fit, budget):
    """The degenerate chain: one region per action, one counted bound interval.

    ``budget`` is applied PER AXIS, which is strictly more generous than the device's
    MAX_CLAIM_WIDTH=2.5 on the SUM of both widths. If a mechanism beats this control,
    it did not win by being allowed a tighter budget.
    """
    bounds = {}
    for kind in ActionType:
        group = [t for t in fit if t.action.kind is kind]
        if not group:
            continue
        e = best_interval([t.d_energy for t in group], budget)
        i = best_interval([t.d_integrity for t in group], budget)
        bounds[kind] = (e[0], e[1], i[0], i[1], e[2], i[2], len(group))
    return bounds


def control_holds(bounds, t) -> bool:
    b = bounds.get(t.action.kind)
    if b is None:
        return False
    return (b[0] - 1e-9 <= t.d_energy <= b[1] + 1e-9
            and b[2] - 1e-9 <= t.d_integrity <= b[3] + 1e-9)


def sound_mechanism(pre, action, tau):
    """True structure, but the distance gate carries a COUNTED tolerance tau.

    Inside r-tau the bite certainly lands, outside r+tau it certainly does not, and
    in between BOTH outcomes are kept. The result is an interval that is sound by
    construction, not a point that noise can falsify. tau is identified from the
    extreme events (max success distance, min failure distance), never from a noise
    model, so nothing here is a probability.
    """
    e0 = max(0.0, pre.energy - PASSIVE)
    pos = post_position(pre, action)
    headroom = MAX_E - e0

    if action.kind is ActionType.MOVE:
        e_lo = e_hi = e0 - MOVE_COST
    elif action.kind is ActionType.REST:
        e_lo = e_hi = min(MAX_E, e0 + REST_GAIN)
    elif action.kind is ActionType.FORAGE:
        near = [r for r in pre.visible_resources
                if (r.remaining_energy or 0.0) > 0.0
                and dist(pre.position, (r.x, r.y)) <= RADIUS + tau]
        certain = [r for r in near if dist(pre.position, (r.x, r.y)) <= RADIUS - tau]
        if certain:
            best = min(certain, key=lambda r: dist(pre.position, (r.x, r.y)))
            gain = max(0.0, min(CAP, best.remaining_energy, headroom))
            e_lo = e_hi = e0 + gain
        elif near:
            # The env bites the TRUE nearest, which noise may reorder, so the upper
            # bound must use the largest remaining among all plausible targets.
            gain = max(0.0, min(CAP, max(r.remaining_energy for r in near), headroom))
            e_lo, e_hi = e0, e0 + gain
        else:
            e_lo = e_hi = e0
    else:
        e_lo = e_hi = e0

    ds = [dist(pos, (h.x, h.y)) for h in pre.visible_hazards]
    k_lo = sum(1 for d in ds if d <= RADIUS - tau)
    k_hi = sum(1 for d in ds if d <= RADIUS + tau)
    i_lo = min(MAX_I, max(0.0, pre.integrity - DAMAGE * k_hi))
    i_hi = min(MAX_I, max(0.0, pre.integrity - DAMAGE * k_lo))
    return (min(MAX_E, max(0.0, e_lo)), min(MAX_E, max(0.0, e_hi)), i_lo, i_hi)


def identify_tau(fit):
    """Tolerance forced by counted extremes: no hard threshold explains these events."""
    success, failure = [], []
    for t in fit:
        if t.action.kind is not ActionType.FORAGE:
            continue
        target = nearest_resource(t.pre, t.pre.position)
        if target is None:
            continue
        d = dist(t.pre.position, (target.x, target.y))
        if t.info.get("consumed_resource_id") is not None:
            success.append((d, t.anchor))
        elif t.pre.energy < MAX_E - PASSIVE:
            failure.append((d, t.anchor))
    out = {"tau": 0.0, "forced_by": None}
    if success:
        d, a = max(success, key=lambda x: x[0])
        if d - RADIUS > out["tau"]:
            out = {"tau": d - RADIUS, "forced_by": a.short() if a else None,
                   "kind": "bite_landed_at_observed_distance", "distance": round(d, 6)}
    if failure:
        d, a = min(failure, key=lambda x: x[0])
        if RADIUS - d > out["tau"]:
            out = {"tau": RADIUS - d, "forced_by": a.short() if a else None,
                   "kind": "bite_missed_at_observed_distance", "distance": round(d, 6)}
    out["tau"] = round(out["tau"], 6)
    return out


def identifiability(fit):
    """Which parameters do counted fit events pin, and to what bracket?"""
    out = {}

    passive = [(-t.d_energy) for t in fit
               if t.action.kind in (ActionType.SENSE, ActionType.REST)
               and hazard_count(t.pre, post_position(t.pre, t.action)) == 0
               and t.pre.energy > PASSIVE]
    out["passive_cost"] = {
        "events": len(passive),
        "values": sorted(set(round(v, 6) for v in passive)),
        "pinned": len(set(passive)) == 1 and bool(passive),
    }

    move = [(-t.d_energy - PASSIVE) for t in fit
            if t.action.kind is ActionType.MOVE
            and hazard_count(t.pre, post_position(t.pre, t.action)) == 0
            and t.pre.energy > PASSIVE + MOVE_COST]
    out["move_cost"] = {
        "events": len(move),
        "values": sorted(set(round(v, 6) for v in move)),
        "pinned": len(set(move)) == 1 and bool(move),
    }

    caps, headroom_bound, rem_bound = [], [], []
    for t in fit:
        if t.action.kind is not ActionType.FORAGE:
            continue
        if t.info.get("consumed_resource_id") is None:
            continue
        e0 = max(0.0, t.pre.energy - PASSIVE)
        target = nearest_resource(t.pre, t.pre.position)
        if target is None:
            continue
        gained = t.info.get("energy_gained", t.d_energy + PASSIVE)
        headroom = MAX_E - e0
        rem = target.remaining_energy
        if gained < headroom - 1e-9 and gained < rem - 1e-9:
            caps.append(gained)
        if abs(gained - headroom) <= 1e-9:
            headroom_bound.append(gained)
        if abs(gained - rem) <= 1e-9:
            rem_bound.append(gained)
    out["forage_cap"] = {
        "cap_binding_events": len(caps),
        "cap_values": sorted(set(round(v, 6) for v in caps)),
        "headroom_binding_events": len(headroom_bound),
        "remaining_binding_events": len(rem_bound),
        "lower_bounds_only": len(caps) == 0,
        "max_resource_energy_seen": round(max(
            (r.remaining_energy or 0.0) for t in fit for r in t.pre.visible_resources), 6),
    }

    success, failure = [], []
    for t in fit:
        if t.action.kind is not ActionType.FORAGE:
            continue
        target = nearest_resource(t.pre, t.pre.position)
        if target is None:
            continue
        d = dist(t.pre.position, (target.x, target.y))
        # The log's own consumed_resource_id is ground truth for "did the bite land".
        # Classifying by d_energy > 0 mislabels a small bite on a nearly exhausted
        # resource as a failure, which fakes a crossing radius bracket.
        if t.info.get("consumed_resource_id") is not None:
            success.append(d)
        elif t.pre.energy < MAX_E - PASSIVE:
            failure.append(d)
    out["interaction_radius"] = {
        "success_events": len(success),
        "failure_events": len(failure),
        "max_success_distance": round(max(success), 6) if success else None,
        "min_failure_distance": round(min(failure), 6) if failure else None,
        "bracket_crosses": bool(success and failure and max(success) > min(failure)),
    }

    damage = defaultdict(list)
    for t in fit:
        pos = post_position(t.pre, t.action)
        k = hazard_count(t.pre, pos)
        if k == 0 or t.d_integrity >= 0:
            continue
        if t.pre.integrity - DAMAGE * k < 0:
            continue
        damage[k].append(round(-t.d_integrity / k, 6))
    out["hazard_damage"] = {
        f"k={k}": {"events": len(v), "per_hazard_values": sorted(set(v))}
        for k, v in sorted(damage.items())
    }
    out["max_energy"] = {
        "clamped_events": sum(1 for t in fit if abs(t.post.energy - MAX_E) <= 1e-9),
        "observed_max_post_energy": round(max(t.post.energy for t in fit), 6),
    }
    out["stacking_testable"] = {
        "k_ge_2_events": sum(len(v) for k, v in damage.items() if k >= 2),
    }
    return out


def analyse(band, path, budget):
    payload = json.loads(path.read_text(encoding="utf-8"))
    fit, val = [], []
    for life in payload["lives"]:
        (fit if life["role"] == "fit" else val).extend(transitions_from_log(life["log"]))

    bounds = constant_control(fit, budget)
    tau_info = identify_tau(fit)
    tau = tau_info["tau"]
    per_action = defaultdict(Counter)
    miss_axis = Counter()
    miss_gate = Counter()
    sound_width = 0.0
    sound_wrong = []
    for t in val:
        energy, integrity = oracle(t.pre, t.action)
        e_ok = abs(energy - t.post.energy) <= 1e-6
        i_ok = abs(integrity - t.post.integrity) <= 1e-6
        ok_oracle = e_ok and i_ok
        ok_control = control_holds(bounds, t)
        kind = t.action.kind.value
        per_action[kind]["n"] += 1
        per_action[kind]["control_wrong"] += (not ok_control)
        per_action[kind]["oracle_wrong"] += (not ok_oracle)
        per_action[kind]["discriminating"] += (not ok_control and ok_oracle)
        per_action[kind]["both_wrong"] += (not ok_control and not ok_oracle)
        per_action[kind]["control_width"] = round(
            (bounds[t.action.kind][1] - bounds[t.action.kind][0])
            + (bounds[t.action.kind][3] - bounds[t.action.kind][2]), 6)

        elo, ehi, ilo, ihi = sound_mechanism(t.pre, t.action, tau)
        s_ok = (elo - 1e-6 <= t.post.energy <= ehi + 1e-6
                and ilo - 1e-6 <= t.post.integrity <= ihi + 1e-6)
        w = (ehi - elo) + (ihi - ilo)
        sound_width += w
        per_action[kind]["sound_wrong"] += (not s_ok)
        per_action[kind]["sound_point"] += (w <= 1e-9)
        per_action[kind]["sound_width_total"] = round(
            per_action[kind]["sound_width_total"] + w, 6)
        if not s_ok and len(sound_wrong) < 12:
            ds = sorted(
                (round(dist(t.pre.position, (r.x, r.y)), 6), r.entity_id,
                 r.remaining_energy)
                for r in t.pre.visible_resources
            )
            sound_wrong.append({
                "kind": kind, "anchor": t.anchor.short() if t.anchor else None,
                "predicted_energy": [round(elo, 4), round(ehi, 4)],
                "predicted_integrity": [round(ilo, 4), round(ihi, 4)],
                "actual_energy": t.post.energy, "actual_integrity": t.post.integrity,
                "consumed_resource_id": t.info.get("consumed_resource_id"),
                "observed_resource_distances": ds[:4],
                "gate_outer_edge": round(RADIUS + tau, 6),
            })
        if not ok_oracle:
            miss_axis["energy" if not e_ok else "integrity"] += 1
            pos = post_position(t.pre, t.action)
            target = nearest_resource(t.pre, t.pre.position)
            d = dist(t.pre.position, (target.x, target.y)) if target else None
            near = (d is not None and RADIUS - tau <= d <= RADIUS + tau)
            ds = [dist(pos, (h.x, h.y)) for h in t.pre.visible_hazards]
            h_near = (sum(1 for x in ds if x <= RADIUS - tau)
                      != sum(1 for x in ds if x <= RADIUS + tau))
            if not e_ok and near:
                miss_gate["forage_gate_inside_counted_tolerance"] += 1
            elif not i_ok and h_near:
                miss_gate["hazard_gate_inside_counted_tolerance"] += 1
            elif not e_ok:
                miss_gate["energy_other"] += 1
            else:
                miss_gate["integrity_other"] += 1

    total = Counter()
    for c in per_action.values():
        total.update({k: v for k, v in c.items()
                      if k not in ("control_width", "sound_width_total")})
    return {
        "band": band,
        "artifact": str(path.relative_to(ROOT)),
        "control_budget_per_axis": budget,
        "fit_transitions": len(fit),
        "validation_transitions": len(val),
        "counted_tolerance": tau_info,
        "control_bounds": {
            k.value: {"energy": [round(v[0], 6), round(v[1], 6)],
                      "integrity": [round(v[2], 6), round(v[3], 6)],
                      "fit_held_energy": v[4], "fit_held_integrity": v[5], "fit_n": v[6]}
            for k, v in bounds.items()
        },
        "per_action": {k: dict(v) for k, v in sorted(per_action.items())},
        "total": dict(total),
        "control_correct": len(val) - total["control_wrong"],
        "oracle_correct": len(val) - total["oracle_wrong"],
        "discriminating_fraction": round(total["discriminating"] / len(val), 6),
        "sound_mechanism": {
            "correct": len(val) - total["sound_wrong"],
            "wrong": total["sound_wrong"],
            "point_predictions": total["sound_point"],
            "point_fraction": round(total["sound_point"] / len(val), 6),
            "width_total": round(sound_width, 6),
            "width_mean": round(sound_width / len(val), 6),
            "wrong_cases": sound_wrong,
        },
        "oracle_miss_axis": dict(miss_axis),
        "oracle_miss_gate": dict(miss_gate),
        "device_v030_full": {
            "correct": payload["C5"]["real"]["correct"],
            "errors": payload["C5"]["real"]["errors"],
            "coverage": payload["C5"]["real"]["coverage"],
            "width_total": payload["C5"]["real"]["width"],
            "width_mean": round(payload["C5"]["real"]["width"]
                                / max(1, payload["C5"]["real"]["coverage"]), 6),
        },
        "identifiability": identifiability(fit),
    }


def main() -> None:
    out = {
        "device": "mechanism_feasibility_probe_v0",
        "note": "offline on docs/930 r2 full-arm logs; no new worlds, no src change",
        "true_constants": {
            "passive": PASSIVE, "move_cost": MOVE_COST, "rest_gain": REST_GAIN,
            "forage_cap": CAP, "max_energy": MAX_E, "hazard_damage": DAMAGE,
            "interaction_radius": RADIUS, "max_move": MAX_MOVE, "sensor_noise_std": 0.2,
        },
        "device_max_claim_width": 2.5,
        "bands": [
            analyse(band, path, budget)
            for band, path in sorted(ARTIFACTS.items())
            for budget in (2.5, 25.0)
        ],
    }
    dest = ROOT / "results/chain_mech_feasibility_20261112.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    for band in out["bands"]:
        print(f"=== band {band['band']}  budget/axis {band['control_budget_per_axis']}  "
              f"fit {band['fit_transitions']}  val {band['validation_transitions']}")
        print("  control correct:", band["control_correct"],
              " oracle correct:", band["oracle_correct"],
              " discriminating:", band["total"]["discriminating"],
              f"({band['discriminating_fraction']:.4f})",
              " device v0.3:", band["device_v030_full"])
        for kind, c in band["per_action"].items():
            print(f"  {kind:7s} {json.dumps(c, ensure_ascii=False)}")
        print("  miss axis:", json.dumps(band["oracle_miss_axis"], ensure_ascii=False),
              " gate:", json.dumps(band["oracle_miss_gate"], ensure_ascii=False))
        sm = band["sound_mechanism"]
        print("  SOUND mechanism: correct", sm["correct"], "wrong", sm["wrong"],
              "width_mean", sm["width_mean"], " tau", band["counted_tolerance"])
        if sm["wrong_cases"]:
            print("  sound wrong cases:", json.dumps(sm["wrong_cases"][:4], ensure_ascii=False))
        if band["control_budget_per_axis"] == 2.5:
            ident = band["identifiability"]
            for key in ("passive_cost", "move_cost", "forage_cap", "interaction_radius",
                        "hazard_damage", "max_energy", "stacking_testable"):
                print(f"  {key}: {json.dumps(ident[key], ensure_ascii=False)}")
    print("wrote", dest.relative_to(ROOT))


if __name__ == "__main__":
    main()