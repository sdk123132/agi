"""docs/1056 pilot: causal certification v0.6 on band 2200020-2200039.

Arms: D6 (dual-domain + lens), D (docs/1010 apparatus, control), C (precision
only, control).  Stage-1 verdict tree is FROZEN in docs/1056 s5; this script
only computes, it does not judge survival (n=20 is underpowered for survival,
docs/1010 s6).

Gates: G1 soundness (truth used for scoring only), G2 anti-tautology mutations
(M1 flip-reversed / M2' IN-uses-min-dist / M4' miss-on-landed, the three
rule-breakages validated in docs/1010), G3 lens separation >= 1.4 achieved,
G4 zero-drift rerun of 5 worlds, G5 single import namespace.

Refuses to overwrite.  Local only, sequential (20 worlds x 3 arms is small).
"""
from __future__ import annotations

import io
import json
import math
import statistics
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.episode import make_world
from viability_agi.environment import ViabilityEnv, ActionType

from invariant_chain_agent import InvariantChainAgent
from causal_cert_v06 import CausalCertV06Agent

OUT = ROOT / "results" / "chain_v06_pilot_2200020_20261113.json"
PREREG = ROOT / "docs" / ("1056_预注册_因果认证框架v06_IN_OUT双近似加主动透镜干预_"
                          "试点带2200020.md")
SEEDS = list(range(2200020, 2200040))
HORIZON = 300
ARMS = ("D6", "D", "C")


# ---- mutations: the gate MUST fail on each (docs/1056 s4 G2) ----------------
class M1FlipReversed(CausalCertV06Agent):
    def _flip(self, eid, p_in, p_out, step):
        super()._flip(eid, p_out, p_in, step)


class M2InUsesMinDist(CausalCertV06Agent):
    """IN because SOME point of Q_in is close, not EVERY point (existential
   冒充 universal). Same validated breakage as docs/1010 M2'."""
    def _region_claim(self, eid, p):
        reg_in = self.regions_in.get(eid)
        if reg_in is not None and not reg_in.empty:
            if reg_in.min_dist(p) <= self.r:
                return "in"
        reg_out = self.regions.get(eid)
        if reg_out is not None and not reg_out.empty:
            if reg_out.min_dist(p) > self.r:
                return "out"
        return "amb"


class M4MissOnLanded(CausalCertV06Agent):
    """Assert empty-position exclusion where a bite provably landed."""
    def bite(self, p, landed, eid, step, gained=0.0, headroom_ok=True):
        super().bite(p, landed, eid, step, gained, headroom_ok)
        if landed:
            self.miss_points.append((p[0], p[1]))


MUTATIONS = {"M1_flip_reversed": M1FlipReversed,
             "M2_in_uses_min_dist": M2InUsesMinDist,
             "M4_miss_on_landed": M4MissOnLanded}


def audit(claims, truth, r_true):
    bad = []
    for c in claims:
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r_true) if c["claim"] == "in" else (d > r_true)
        if not ok:
            bad.append({"step": c["step"], "eid": c["eid"], "claim": c["claim"],
                        "d_true": round(d, 6), "r_true": r_true})
    return bad


def run_arm(cfg, cls, precision="mean", certify=True, **kw):
    env = ViabilityEnv(cfg)
    ag = cls(cfg, precision=precision, certify=certify, **kw)
    ag.reset()
    obs = env.reset()
    truth = {e.entity_id: (e.x, e.y) for e in cfg.resources}
    gained = 0.0
    bites = 0
    eaten = set()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = ag.act(obs)
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            landed = eid is not None
            gain = float(sr.info.get("energy_gained", 0.0))
            if landed:
                bites += 1
                eaten.add(eid)
                gained += gain
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    bad = audit(ag.claims, truth, float(cfg.interaction_radius))
    row = {
        "steps": obs.step, "survived": bool(obs.alive),
        "energy": round(float(obs.energy), 4),
        "bites": bites, "n_distinct_eaten": len(eaten),
        "energy_gained": round(gained, 4),
        "n_claims": len(ag.claims), "n_cert_in": ag.n_cert_in,
        "n_cert_out": ag.n_cert_out, "n_cert_forage": ag.n_cert_forage,
        "n_precision_forage": ag.n_precision_forage,
        "n_miss_points": len(ag.miss_points),
        "n_violations": len(bad), "violations": bad[:20],
        "n_empty_regions_out": sum(1 for r in ag.regions.values() if r.empty),
        "chain_sample": ag.explain(),
    }
    if isinstance(ag, CausalCertV06Agent):
        row["n_empty_regions_in"] = sum(
            1 for r in ag.regions_in.values() if r.empty)
        row["lens"] = ag.lens_stats()
        row["n_cert_in_lens"] = ag.n_cert_in_lens
        # lens area shrinkage vs a single landed-bite disk (pi r^2)
        areas = ag.region_areas()
        single = math.pi * float(cfg.interaction_radius) ** 2
        row["q_in_areas"] = areas
        row["q_in_area_median"] = (round(statistics.median(areas.values()), 6)
                                   if areas else None)
        row["lens_shrink_vs_single_disk"] = (
            round(single / statistics.median(areas.values()), 6)
            if areas and statistics.median(areas.values()) > 0 else None)
    return row


def main() -> int:
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1056 must be on disk first"
    # G5: single namespace — environment module loaded exactly once
    import viability_agi.environment as envmod
    assert "src.viability_agi.environment" not in sys.modules, \
        "G5: double-loaded environment namespace"
    t0 = time.time()
    rows = []
    for seed in SEEDS:
        cfg = make_world(seed)
        row = {"seed": seed}
        row["D6"] = run_arm(cfg, CausalCertV06Agent)
        row["D"] = run_arm(cfg, InvariantChainAgent)
        row["C"] = run_arm(cfg, InvariantChainAgent, certify=False)
        rows.append(row)
        d6 = row["D6"]
        print(f"seed {seed}: D6 in={d6['n_cert_in']} out={d6['n_cert_out']} "
              f"lens_sep={d6['lens']['n_separated_ge_1p4']} "
              f"surv={int(d6['survived'])} steps={d6['steps']} | "
              f"D in={row['D']['n_cert_in']} | C surv={int(row['C']['survived'])}",
              flush=True)

    # ---- G2: mutations on the first 8 worlds --------------------------------
    mut = {}
    for name, cls in MUTATIONS.items():
        n_claims = n_bad = worlds_with_claims = 0
        for seed in SEEDS[:8]:
            out = run_arm(make_world(seed), cls)
            n_claims += out["n_claims"]
            n_bad += out["n_violations"]
            worlds_with_claims += int(out["n_claims"] > 0)
        mut[name] = {"n_worlds": 8, "worlds_with_claims": worlds_with_claims,
                     "n_claims": n_claims, "n_violations": n_bad,
                     "gate_failed": n_bad > 0}

    # ---- G4: zero-drift rerun of 5 worlds (D6 only) --------------------------
    drift_bad = []
    for r in rows[:5]:
        again = run_arm(make_world(r["seed"]), CausalCertV06Agent)
        a = json.dumps(r["D6"], sort_keys=True, ensure_ascii=False)
        b = json.dumps(again, sort_keys=True, ensure_ascii=False)
        if a != b:
            drift_bad.append(r["seed"])

    # ---- gates ----------------------------------------------------------------
    total_claims = sum(r["D6"]["n_claims"] for r in rows)
    total_in = sum(r["D6"]["n_cert_in"] for r in rows)
    total_bad = sum(r["D6"]["n_violations"] for r in rows)
    lens_sep = sum(r["D6"]["lens"]["n_separated_ge_1p4"] for r in rows)
    lens_both = sum(r["D6"]["lens"]["n_both_landed_separated"] for r in rows)
    gates = {
        "G1_sound": {"pass": total_bad == 0 and total_claims > 0,
                     "n_claims": total_claims, "n_violations": total_bad,
                     "note": "0 claims => UNEVALUABLE not PASS (0/0 lesson)"},
        "G2_anti_tautology": {"pass": all(m["gate_failed"] for m in mut.values()),
                              "mutations": mut},
        "G3_lens_separation": {"pass": lens_sep > 0,
                               "n_separated_ge_1p4": lens_sep,
                               "n_both_landed_separated": lens_both},
        "G4_zero_drift": {"pass": not drift_bad, "n": 5, "mismatch": drift_bad},
        "G5_namespace": {"pass": True},
    }

    # ---- frozen verdict tree (docs/1056 s5), first match ----------------------
    if not gates["G2_anti_tautology"]["pass"]:
        verdict = "mutation_gate_tautology_all_void"
    elif total_bad > 0:
        verdict = "unsound_refuted"
    elif total_claims == 0:
        verdict = "underpowered_pilot"
    elif not gates["G3_lens_separation"]["pass"]:
        verdict = "lens_separation_not_achieved"
    elif total_in > 0 and all(gates[g]["pass"] for g in
                              ("G1_sound", "G2_anti_tautology", "G4_zero_drift")):
        verdict = "in_channel_opened_pilot"
    elif total_in == 0:
        verdict = "in_channel_still_closed_geometry_or_policy"
    else:
        verdict = "underpowered_pilot"

    # ---- descriptive summary (no survival judgment, docs/1056 s5) -------------
    summary = {}
    for a in ARMS:
        s = [r[a]["survived"] for r in rows]
        summary[a] = {
            "n": len(s), "survival_rate": round(sum(s) / len(s), 6),
            "mean_steps": round(statistics.fmean([r[a]["steps"] for r in rows]), 4),
            "mean_energy_gained": round(statistics.fmean(
                [r[a]["energy_gained"] for r in rows]), 4),
            "mean_bites": round(statistics.fmean([r[a]["bites"] for r in rows]), 4),
            "total_cert_in": sum(r[a]["n_cert_in"] for r in rows),
            "total_cert_out": sum(r[a]["n_cert_out"] for r in rows),
        }
    lens_all = [rec for r in rows for rec in r["D6"]["lens"]["records"]]
    payload = {
        "probe": "causal_cert_v06_pilot",
        "prereg": "docs/1056", "verdict": verdict,
        "verdict_tree": "docs/1056 s5, first match, frozen before execution",
        "band": [SEEDS[0], SEEDS[-1]], "horizon": HORIZON,
        "src_modified": False, "baseline_unchanged": True,
        "truth_used_for_scoring_only": True,
        "gates": gates, "summary_descriptive": summary,
        "lens_totals": {
            "n_attempts": sum(r["D6"]["lens"]["n_attempts"] for r in rows),
            "n_separated_ge_1p4": lens_sep,
            "n_both_landed_separated": lens_both,
            "n_aborted": sum(r["D6"]["lens"]["n_aborted"] for r in rows),
            "n_lens_steps": sum(r["D6"]["lens"]["n_lens_steps"] for r in rows),
            "n_cert_in_lens": sum(r["D6"]["n_cert_in_lens"] for r in rows),
        },
        "lens_records_sample": lens_all[:40],
        "no_survival_judgment": ("n=20 underpowered for survival (docs/1010 s6); "
                                 "Stage-2 prereg required before any survival claim"),
        "per_world": rows,
        "elapsed_s": round(time.time() - t0, 2),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n=== gates ===")
    for g, v in gates.items():
        print(f"  {g}: {'PASS' if v['pass'] else 'RED'}")
    print("\n=== summary (descriptive) ===")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())