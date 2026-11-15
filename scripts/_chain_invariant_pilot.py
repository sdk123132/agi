"""Pilot for docs/1007: floor/ceiling + variance calibration + soundness gate.

Pilot band 2200100-2200119 (20 worlds), declared in docs/1007 before execution.
Fixes the thresholds in docs/1007 §8 BEFORE the main band 2200120-2200199 runs.

Arms: oracle / A curiosity v0.11 / B last+no-cert / C mean+no-cert / D mean+cert.
Soundness gate: every certified claim is checked against truth (scoring only).
Mutation test: three deliberate rule breakages MUST make the gate FAIL,
otherwise the gate is a tautology (docs/994 D5 v2 pathology) and everything
this script reports is void.
"""

import importlib.util
import json
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

# curiosity_exploration.py (the registered baseline's own harness) imports the
# non-`src.` namespace. Mixing the two loads environment.py twice and yields two
# unequal ActionType enums (docs/1004 check P0), so everything here matches it.
from viability_agi.episode import make_world
from viability_agi.environment import ViabilityEnv, ActionType

from invariant_chain_agent import InvariantChainAgent

_spec = importlib.util.spec_from_file_location(
    "ce", ROOT / "scripts" / "curiosity_exploration.py")
ce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ce)

OUT = ROOT / "results" / "chain_invariant_pilot_r4_2200100_20261112.json"
SEEDS = list(range(2200100, 2200120))
HORIZON = ce.HORIZON
ARMS = ("oracle", "A", "B", "C", "D")


# ---------------- mutations: the gate MUST fail on each ----------------
class M1FlipReversed(InvariantChainAgent):
    def _flip(self, eid, p_in, p_out, step):
        super()._flip(eid, p_out, p_in, step)      # inequality direction reversed


class M2InUsesMinDist(InvariantChainAgent):
    """Claim IN because SOME point of the region is close, instead of EVERY
    point. r3's threshold-inflation variant never manifested: the regions are
    tight enough that a 1.5x slack still landed inside r."""

    def _region_claim(self, eid, p):
        reg = self.regions.get(eid)
        if reg is None or reg.empty:
            return "amb"
        if reg.min_dist(p) <= self.r:          # UNSOUND: existential, not universal
            return "in"
        if reg.min_dist(p) > self.r:
            return "out"
        return "amb"


class M3BiteDiskDeflated(InvariantChainAgent):
    """Shrink the landed-bite disk below r, so the region no longer contains the
    truth. r3's OUT-threshold deflation never manifested for the same reason:
    inflating a disk is conservative in BOTH directions, deflating is not."""

    def bite(self, p, landed, eid, step, gained=0.0, headroom_ok=True):
        if landed and eid is not None and self.certify:
            self._region(eid).clip_disk(p, self.r * 0.5, {
                "kind": "bite_landed_MUTATED", "step": step, "p": list(p),
                "rule": "landed => |p-q| <= r/2 (FALSE)", "r": self.r * 0.5,
            })
            rem = self.remaining.get(eid)
            if rem is not None:
                rem -= gained
                self.remaining[eid] = rem
                if rem <= 0.0:
                    self.consumed.add(eid)
        elif headroom_ok:
            self.miss_points.append((p[0], p[1]))


class M4MissOnLanded(InvariantChainAgent):
    """Record an empty-position exclusion even when the bite LANDED, i.e. assert
    nothing is within r at a position where something provably is. r3's
    headroom variant never manifested because the agent does not forage at
    energy==max_energy with a resource in range."""

    def bite(self, p, landed, eid, step, gained=0.0, headroom_ok=True):
        super().bite(p, landed, eid, step, gained, headroom_ok)
        if landed:
            self.miss_points.append((p[0], p[1]))


MUTATIONS = {"M1_flip_reversed": M1FlipReversed,
             "M2_in_uses_min_dist": M2InUsesMinDist,
             "M3_bite_disk_deflated": M3BiteDiskDeflated,
             "M4_miss_on_landed": M4MissOnLanded}


def audit(claims, truth, r_true):
    """Check every certified claim against truth. Returns violations."""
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


def run_candidate(cfg, cls, precision, certify):
    env = ViabilityEnv(cfg)
    ag = cls(cfg, precision=precision, certify=certify)
    ag.reset()
    obs = env.reset()
    truth = {e.entity_id: (e.x, e.y) for e in cfg.resources}
    gained = 0.0
    consumed = 0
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
                consumed += 1
                eaten.add(eid)
                gained += gain
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    bad = audit(ag.claims, truth, float(cfg.interaction_radius))
    return {
        "steps": obs.step, "survived": bool(obs.alive),
        "energy": round(float(obs.energy), 4),
        "resources_consumed": consumed, "n_distinct_eaten": len(eaten),
        "energy_gained": round(gained, 4),
        "n_claims": len(ag.claims), "n_cert_in": ag.n_cert_in,
        "n_cert_out": ag.n_cert_out, "n_cert_forage": ag.n_cert_forage,
        "n_precision_forage": ag.n_precision_forage,
        "n_miss_points": len(ag.miss_points),
        "n_region_vs_miss_contradiction": ag.n_contradiction,
        "n_violations": len(bad), "violations": bad[:20],
        "n_empty_regions": sum(1 for r in ag.regions.values() if r.empty),
        "chain_sample": ag.explain(),
    }


def run_baseline(cfg):
    env = ViabilityEnv(cfg)
    ag = ce.build_arm("curiosity", cfg)
    ag.reset()
    obs = env.reset()
    gained = 0.0
    consumed = 0
    eaten = set()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = ag.act(obs)
        sr = env.step(action)
        ag.learn_step(action, sr.info, sr.observation)
        if sr.info.get("consumed_resource_id") is not None:
            consumed += 1
            eaten.add(sr.info["consumed_resource_id"])
            gained += float(sr.info["energy_gained"])
        obs = sr.observation
        if sr.done:
            break
    ag._close_segment()
    return {"steps": obs.step, "survived": bool(obs.alive),
            "energy": round(float(obs.energy), 4),
            "resources_consumed": consumed, "n_distinct_eaten": len(eaten),
            "energy_gained": round(gained, 4)}


def run_oracle(cfg):
    env = ViabilityEnv(cfg)
    out = ce.oracle_episode(env)
    return {"steps": out.get("steps"), "survived": bool(out.get("survived")),
            "energy": out.get("energy"),
            "resources_consumed": out.get("resources_consumed"),
            "energy_gained": out.get("energy_gained")}


def main():
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    t0 = time.time()
    rows = []
    for seed in SEEDS:
        cfg = make_world(seed)
        row = {"seed": seed}
        row["oracle"] = run_oracle(cfg)
        row["A"] = run_baseline(cfg)
        row["B"] = run_candidate(cfg, InvariantChainAgent, "last", False)
        row["C"] = run_candidate(cfg, InvariantChainAgent, "mean", False)
        row["D"] = run_candidate(cfg, InvariantChainAgent, "mean", True)
        rows.append(row)
        print(f"seed {seed}: " + " ".join(
            f"{a}={row[a]['steps']}/{int(row[a]['survived'])}/{row[a]['resources_consumed']}"
            for a in ARMS), flush=True)

    # ---- mutation test: gate MUST fail on every variant ----
    mut = {}
    for name, cls in MUTATIONS.items():
        n_claims = n_bad = 0
        worlds_with_claims = 0
        for seed in SEEDS[:8]:
            cfg = make_world(seed)
            out = run_candidate(cfg, cls, "mean", True)
            n_claims += out["n_claims"]
            n_bad += out["n_violations"]
            worlds_with_claims += int(out["n_claims"] > 0)
        mut[name] = {"n_worlds": 8, "worlds_with_claims": worlds_with_claims,
                     "n_claims": n_claims, "n_violations": n_bad,
                     "gate_failed": n_bad > 0}

    def col(arm, key):
        return [r[arm][key] for r in rows if r[arm].get(key) is not None]

    summary = {}
    for a in ARMS:
        s = col(a, "survived")
        rc = col(a, "resources_consumed")
        de = col(a, "n_distinct_eaten")
        eg = col(a, "energy_gained")
        st = col(a, "steps")
        summary[a] = {
            "n": len(s),
            "survival_rate": round(sum(s) / len(s), 6) if s else None,
            "mean_resources_consumed": round(statistics.fmean(rc), 6) if rc else None,
            "sd_resources_consumed": round(statistics.stdev(rc), 6) if len(rc) > 1 else None,
            "mean_distinct_eaten": round(statistics.fmean(de), 6) if de else None,
            "mean_energy_gained": round(statistics.fmean(eg), 6) if eg else None,
            "sd_energy_gained": round(statistics.stdev(eg), 6) if len(eg) > 1 else None,
            "mean_steps": round(statistics.fmean(st), 6) if st else None,
            "sd_steps": round(statistics.stdev(st), 6) if len(st) > 1 else None,
        }

    def paired(a1, a2, key):
        d = [r[a1][key] - r[a2][key] for r in rows
             if r[a1].get(key) is not None and r[a2].get(key) is not None]
        if not d:
            return None
        m = statistics.fmean(d)
        sd = statistics.stdev(d) if len(d) > 1 else 0.0
        se = sd / math.sqrt(len(d)) if d else 0.0
        disc = sum(1 for x in d if x != 0)
        return {"n": len(d), "mean_diff": round(m, 6), "sd_diff": round(sd, 6),
                "se_diff": round(se, 6),
                "ci95_low": round(m - 1.96 * se, 6), "ci95_high": round(m + 1.96 * se, 6),
                "mde95": round(1.96 * se, 6),
                "discordant_pairs": disc, "discordant_frac": round(disc / len(d), 6)}

    contrasts = {}
    for key in ("resources_consumed", "energy_gained", "steps", "survived"):
        contrasts[key] = {"C_minus_B": paired("C", "B", key),
                          "D_minus_C": paired("D", "C", key),
                          "D_minus_A": paired("D", "A", key),
                          "oracle_minus_A": paired("oracle", "A", key)}

    total_claims = sum(r["D"]["n_claims"] for r in rows)
    total_bad = sum(r["D"]["n_violations"] for r in rows)
    gate = {"n_claims_D": total_claims, "n_violations_D": total_bad,
            "sound": total_bad == 0,
            "evaluable": total_claims > 0,
            "mutation_all_failed": all(m["gate_failed"] for m in mut.values()),
            "mutations": mut}
    if total_claims == 0:
        gate["note"] = "0 claims => soundness gate UNEVALUABLE, not PASS (docs/1004 0/0 lesson)"

    # r3->r4 changed only the mutation classes, so every arm must be bit-identical.
    drift = None
    prev = ROOT / "results" / "chain_invariant_pilot_r3_2200100_20261112.json"
    if prev.exists():
        old = json.loads(prev.read_text(encoding="utf-8"))["per_world"]
        keys = ("steps", "survived", "energy", "resources_consumed",
                "n_distinct_eaten", "energy_gained", "n_claims", "n_violations")
        diffs = []
        for o, n in zip(old, rows):
            for a in ARMS:
                for k in keys:
                    if o[a].get(k) != n[a].get(k):
                        diffs.append({"seed": n["seed"], "arm": a, "field": k,
                                      "r3": o[a].get(k), "r4": n[a].get(k)})
        drift = {"n_compared": len(old) * len(ARMS) * len(keys),
                 "n_diffs": len(diffs), "identical": not diffs, "diffs": diffs[:20]}

    payload = {
        "probe": "invariant_chain_pilot",
        "docs_reference": "docs/1007 pilot band, thresholds fixed in §8 after this run",
        "band": [SEEDS[0], SEEDS[-1]], "horizon": HORIZON,
        "src_modified": False, "baseline_unchanged": True,
        "truth_used_for_scoring_only": True,
        "summary": summary, "contrasts": contrasts,
        "soundness_gate": gate,
        "zero_drift_vs_r3": drift,
        "apparatus_changes": {
            "r1_to_r2": [
                "bite() no longer marks a resource consumed on a landed bite: environment._forage caps gained at max_energy-energy, so a partial bite leaves it edible. Affects ALL arms, so r1->r2 is NOT a zero-drift re-run.",
                "certified OUT wired into the decision (r1 computed cert_out but never used it, so D-C was identically 0 by construction, not by measurement).",
                "mutations M2/M3 redesigned: r1's inscribed-disk variant is conservative in the IN direction and r1's inflated-r variant produced 0 claims, so neither tested the gate.",
                "added n_distinct_eaten: resources_consumed counts BITES, not distinct resources.",
            ],
            "r2_outcome": "REGRESSION. Both candidate arms ate exactly 1 resource (sd 0) and died at step ~63. Cause: a missed FORAGE leaves position and estimate unchanged, so the argmax repeats the same FORAGE until death. r1's consume-on-bite bug had accidentally masked this. Soundness gate UNEVALUABLE (0 claims).",
            "r2_to_r3": [
                "miss is now used as EXACT evidence: _forage reports no id iff no resource with remaining>0 is within r, provided headroom>0. Recorded as a miss point; classify returns certified OUT for every unconsumed resource at that position. This is the signal _chain_v05 discarded behind `if math.isfinite(self.r_hi)` (docs/1006 §3.4).",
                "the miss guard is decision hygiene for ALL arms (missed_here), so B/C are not degenerate; certify still controls only the convex-region machinery, which is what D-C isolates.",
                "_nav_out: a certified-OUT target is navigated by the sound region's vertices/centroid, choosing max clearance from miss points. p has clearance 0, so the chosen point differs from p and the MOVE makes progress. With certify off there are no region candidates, so the arm falls back to the sweep.",
                "depletion is exact arithmetic: remaining is reported noiselessly, so remaining -= gained; consumed only at remaining<=0. The r2 branch `if observed remaining<=0` was dead code because _observe filters remaining>0.",
                "added M4_miss_ignores_headroom: dropping the headroom guard must make the gate FAIL, since at energy==max_energy a zero-gain forage reports no id even with a resource in range.",
                "added n_miss_points and n_region_vs_miss_contradiction (superset looseness: region says IN where the exact miss test says OUT).",
            ],
        },
        "r3_outcome": "Apparatus works: 3314 certified claims, 0 violations, evaluable. Survival B/C 0.65, D 0.55, A 0.95. M1_flip_reversed FAILED the gate (66 violations), so the gate is not a tautology. But M2_in_threshold_inflated (2115 claims), M3_out_threshold_deflated (1102) and M4_miss_ignores_headroom (849) all produced 0 violations: the regions are tight enough that threshold slack never manifests, and the agent does not forage at energy==max_energy with a resource in range. Three of four mutations therefore tested nothing.",
        "r3_to_r4": [
            "mutations redesigned to break the RULES rather than slacken the thresholds: M2 claims IN from min_dist (existential instead of universal), M3 deflates the landed-bite disk to r/2 so the region no longer contains the truth, M4 records an empty-position exclusion even when the bite landed.",
            "note: inflating a disk is conservative in BOTH directions (bigger region => smaller min_dist => fewer OUT, larger max_dist => fewer IN). r1's and r3's inflated-radius variants could never fail the gate. Only deflation is unsound.",
            "no decision rule, no arm definition and no judgment criterion changed between r3 and r4; only the mutation classes. The D arm is therefore a zero-drift re-run of r3 and is checked as such.",
        ],
        "r1_artifact": "chain_invariant_pilot_2200100_20261112.json",
        "r2_artifact": "chain_invariant_pilot_r2_2200100_20261112.json",
        "r3_artifact": "chain_invariant_pilot_r3_2200100_20261112.json",
        "per_world": rows,
        "elapsed_s": round(time.time() - t0, 2),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n=== summary ===")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("\n=== soundness gate ===")
    print(json.dumps(gate, ensure_ascii=False, indent=1))
    print(f"\nelapsed {payload['elapsed_s']}s -> {OUT.name}")


if __name__ == "__main__":
    main()