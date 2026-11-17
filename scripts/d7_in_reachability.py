"""docs/1445: can IN certification EVER fire?  Unit-level test of the REAL criterion.

docs/1444 measured IN == 0 across all four archived arms while 47444/47739
forage rows had truth inside r.  But the archive does not log c_regions_in, so
1444 could not tell whether IN is unreachable in principle or merely never
reached on those streams.  Without that answer, upgrading the world (W1) is
blind construction: if IN can never fire, the three-arm primary endpoint
(mis-certification rate) has a zero denominator forever.

THIS IS NOT A MIRROR.  It imports the repository's own
scripts/certified_curiosity_agent.py and calls its real _perceive / learn_step /
_claim.  No IN standard is invented here (docs/1387 / docs/1441 lesson).

Source facts already located (certified_curiosity_agent.py):
  line 242      _clip_disk_in(...)  -- IN region accumulates ONLY on a landed bite
  line 112-128  inscribed polygon, ap = r*cos(pi/n)  -- vertices sit ON radius r
  line 176-186  IN iff ri non-empty and ri.max_dist(p) <= self.r
  line 263-273  drift trigger -> _invalidate() -> _cert_reset() wipes beliefs

Two rival hypotheses, resolved by four frozen unit conditions:
  H-a geometric self-limitation: the IN polygon's farthest point is at distance
      r from the bite point, so max_dist(p) <= r only barely holds at p == bite
      point and fails once the agent moves away.
  H-b drift wiping: IN accumulates fine but the drift trigger keeps clearing it.

Flags cert_in_margin / cert_in_w6 stay at their DEFAULT OFF, because 1444's
archived readings were produced with them off; enabling them would impose a
constraint the baseline does not bear (institutional patch 4).

Zero new band, zero new world, zero new life: unit-level only, no life loop.
No src change, no criterion change, no default flag change.
"""
from __future__ import annotations

import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
OUT = ROOT / "results" / "d7_in_reachability_1445.json"

R = 1.0
NEAR_OFFSETS = (0.05, 0.2, 0.5)
EID = "food-probe"


def judge_verdict(import_ok, intake_ok, u1_in, u2_any_in, u3_in, u4_in):
    """Frozen tree, docs/1445 s3.

    Z1 (geometric) outranks Z2 (drift) because it is the more fundamental
    cause, but Z2 evidence must still be listed in the payload.
    """
    if not import_ok:
        return "Z6_import_fail"
    if not intake_ok:
        return "Z5_no_bite_intake"
    if u2_any_in and u4_in:
        return "Z3_reachable"
    if u1_in and not u2_any_in:
        return "Z1_geometrically_self_limited"
    if u3_in and not u4_in:
        return "Z2_drift_wipes_it"
    if not (u1_in or u2_any_in or u3_in or u4_in):
        return "Z4_never_in_anywhere"
    # mixed evidence that fits no single branch: report honestly, do not force
    return "Z1_geometrically_self_limited" if u1_in else "Z2_drift_wipes_it"


def mutations():
    cases = [
        {"id": "V1_import_first", "imp": False, "intake": True, "u1": True,
         "u2": True, "u3": True, "u4": True, "expected": "Z6_import_fail"},
        {"id": "V2_intake_second", "imp": True, "intake": False, "u1": True,
         "u2": True, "u3": True, "u4": True, "expected": "Z5_no_bite_intake"},
        {"id": "V3_geometric", "imp": True, "intake": True, "u1": True,
         "u2": False, "u3": True, "u4": False,
         "expected": "Z1_geometrically_self_limited"},
        {"id": "V4_drift", "imp": True, "intake": True, "u1": False,
         "u2": False, "u3": True, "u4": False, "expected": "Z2_drift_wipes_it"},
        {"id": "V5_reachable_reversal", "imp": True, "intake": True,
         "u1": True, "u2": True, "u3": True, "u4": True,
         "expected": "Z3_reachable"},
        {"id": "V6_never", "imp": True, "intake": True, "u1": False,
         "u2": False, "u3": False, "u4": False,
         "expected": "Z4_never_in_anywhere"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["imp"], c["intake"], c["u1"], c["u2"],
                                 c["u3"], c["u4"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def build():
    from viability_agi.environment import (Observation, Action, ActionType,
                                           ObservedEntity)
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    import certified_curiosity_agent as C
    # Use the repository's OWN world generator with its default family, so no
    # environment parameter is invented here.  interaction_radius default = 1.0.
    fam = WorldFamilyConfig()
    cfg = generate_world(fam, 0)
    assert float(cfg.interaction_radius) == R, cfg.interaction_radius
    return cfg, Observation, Action, ActionType, ObservedEntity, C


def make_obs(Observation, ResourceView, pos, step, energy=50.0):
    rv = ResourceView(entity_id=EID, kind="food", x=5.0, y=5.0,
                      remaining_energy=100.0)
    return Observation(position=tuple(pos), energy=energy, integrity=100.0,
                       step=step, alive=True, visible_resources=(rv,),
                       visible_hazards=())


def run_unit(C, cfg, Observation, Action, ActionType, ResourceView,
             drift_invalidate, n_bites, probe_offsets, force_drift):
    agent = C.CertifiedCuriosityAgent(cfg, certify_constraint=True,
                                      drift_invalidate=drift_invalidate)
    p0 = (5.0, 5.0)
    step = 0
    # land bites at p0 (truth given directly by info, never derived from claim)
    for _ in range(n_bites):
        obs = make_obs(Observation, ResourceView, p0, step)
        agent._perceive(obs)
        act = Action.forage()
        info = {"consumed_resource_id": EID, "energy_gained": 5.0}
        agent.learn_step(act, info, obs)
        step += 1
    region = agent.c_regions_in.get(EID)
    intake_ok = region is not None and not region.empty
    region_info = {"present": region is not None,
                   "empty": (region.empty if region is not None else None),
                   "n_poly": agent.n_poly}
    if intake_ok:
        region_info["max_dist_at_bite"] = region.max_dist(p0)
        region_info["r"] = agent.r
        region_info["apothem"] = R * math.cos(math.pi / agent.n_poly)

    if force_drift:
        # manufacture >= TRIG_K hard misses to fire the drift trigger
        for _ in range(C.TRIG_K + 1):
            obs = make_obs(Observation, ResourceView, p0, step)
            agent._perceive(obs)
            agent.learn_step(Action.forage(),
                             {"consumed_resource_id": None,
                              "energy_gained": 0.0}, obs)
            step += 1

    claims = {}
    for off in (0.0,) + tuple(probe_offsets):
        q = (p0[0] + off, p0[1])
        obs = make_obs(Observation, ResourceView, q, step)
        agent._perceive(obs)
        c = agent._claim(EID, q)
        reg = agent.c_regions_in.get(EID)
        claims[str(off)] = {
            "claim": c,
            "region_present": reg is not None,
            "region_empty": (reg.empty if reg is not None else None),
            "max_dist": (reg.max_dist(q) if reg is not None and not reg.empty
                         else None),
        }
        step += 1
    return {"intake_ok": intake_ok, "region": region_info, "claims": claims,
            "n_drift_resets": len(agent._trig_ledger),
            "n_cert_in": agent.n_cert_in}


def main():
    try:
        cfg, Observation, Action, ActionType, ResourceView, C = build()
        import_ok = True
        import_err = None
    except Exception as exc:  # noqa: BLE001 - report honestly, never mirror
        payload = {"prereg": "docs/1445", "verdict": "Z6_import_fail",
                   "error": repr(exc), "mutations": mutations()}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: Z6_import_fail |", repr(exc))
        return 0

    units = {}
    units["U1_same_point"] = run_unit(C, cfg, Observation, Action, ActionType,
                                      ResourceView, True, 1, (), False)
    units["U2_near_point"] = run_unit(C, cfg, Observation, Action, ActionType,
                                      ResourceView, True, 1, NEAR_OFFSETS,
                                      False)
    units["U3_no_drift"] = run_unit(C, cfg, Observation, Action, ActionType,
                                    ResourceView, False, 3, NEAR_OFFSETS,
                                    False)
    units["U4_with_drift"] = run_unit(C, cfg, Observation, Action, ActionType,
                                      ResourceView, True, 3, NEAR_OFFSETS,
                                      True)

    u1_in = units["U1_same_point"]["claims"]["0.0"]["claim"] == "in"
    u2_any_in = any(v["claim"] == "in"
                    for k, v in units["U2_near_point"]["claims"].items()
                    if k != "0.0")
    u3_in = any(v["claim"] == "in"
                for v in units["U3_no_drift"]["claims"].values())
    u4_in = any(v["claim"] == "in"
                for v in units["U4_with_drift"]["claims"].values())
    intake_ok = units["U1_same_point"]["intake_ok"]

    verdict = judge_verdict(import_ok, intake_ok, u1_in, u2_any_in, u3_in,
                            u4_in)
    z2_evidence = {"U3_any_in": u3_in, "U4_any_in": u4_in,
                   "U4_drift_resets": units["U4_with_drift"]["n_drift_resets"]}

    mut = mutations()
    payload = {
        "prereg": "docs/1445",
        "verdict": verdict,
        "limits": "unit-level construction, NOT a full life loop; uses the "
                  "repository's REAL criterion class (no mirror); "
                  "cert_in_margin/cert_in_w6 left at DEFAULT OFF to match "
                  "1444's archived baseline; no src/criterion/world/default "
                  "flag change; zero new band/world/life",
        "device": {"criterion_file": "scripts/certified_curiosity_agent.py",
                   "in_condition_lines": "176-186",
                   "in_accumulator_line": 242,
                   "drift_reset_lines": "263-273",
                   "interaction_radius": R, "TRIG_K": C.TRIG_K},
        "units": units,
        "summary": {"U1_in": u1_in, "U2_any_near_in": u2_any_in,
                    "U3_any_in": u3_in, "U4_any_in": u4_in,
                    "bite_intake_ok": intake_ok},
        "Z2_evidence_listed_even_if_Z1_wins": z2_evidence,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "import_error": import_err,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict)
    print("SUMMARY:", json.dumps(payload["summary"], ensure_ascii=False))
    for name, u in units.items():
        print(f"  {name}: intake={u['intake_ok']} "
              f"resets={u['n_drift_resets']} region={u['region']}")
        for off, v in u["claims"].items():
            print(f"     off={off:>4s} claim={v['claim']:4s} "
                  f"empty={v['region_empty']} max_dist={v['max_dist']}")
    for c in mut:
        print(f"  MUT {c['id']:26s} -> {c['got']:32s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())