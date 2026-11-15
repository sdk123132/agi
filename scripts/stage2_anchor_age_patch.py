"""docs/1216: violating_anchor_age field patch (anchor age undecidable -> decidable).

Reuses stage2_v06_survival engine verbatim; the ONLY change is audit() adds
anchor_age_min/max/n_anchors to each violation record (from claim.anchors[].step).
Behavior unchanged (A1 gate: per-life alive/steps/meals/n_violations must match
the stage2 archive bit-for-bit). Zero new band (reuses consumed band 2200040).

Run: .venv/Scripts/python.exe scripts/stage2_anchor_age_patch.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import io
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

# NOTE: stdout wrapping is done by the imported stage2_v06_survival module;
# do NOT double-wrap here (double TextIOWrapper closes the underlying buffer).
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from causal_cert_v06 import CausalCertV06Agent  # noqa: E402
import stage2_v06_survival as S2  # noqa: E402  (reuse run_v015/run_oracle/pseed/constants)

BAND = S2.BAND; STRIDE = S2.STRIDE; N = S2.N
FAMS = S2.FAMS; STATIC_FAM = S2.STATIC_FAM; TOTAL = S2.TOTAL; SP = S2.SP
ARCHIVE = ROOT / "results/stage2_v06_2200040_20261113.json"


def pseed(s, phase):
    return BAND + phase * STRIDE + s


def audit_with_age(claims, truth, r, ag):
    """stage2 audit() + violating_anchor_age fields (the only change).

    claims carry only n_anchors (count); the anchor list lives in the agent's
    regions: regions_in[eid].anchors for IN claims, regions[eid].anchors for OUT.
    anchor_age = violation_step - anchor_step (>=0).
    """
    bad = []
    for c in claims:
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r) if c["claim"] == "in" else (d > r)
        if not ok:
            eid = c["eid"]
            reg = (ag.regions_in.get(eid) if c["claim"] == "in"
                   else ag.regions.get(eid))
            anchors = list(reg.anchors) if reg is not None else []
            ages = [c["step"] - a["step"] for a in anchors
                    if isinstance(a, dict) and "step" in a]
            ages = [a for a in ages if a >= 0]
            rec = {"step": c["step"], "eid": c["eid"], "claim": c["claim"],
                   "d_true": round(d, 6),
                   "n_anchors": len(anchors),
                   "anchor_age_min": (min(ages) if ages else None),
                   "anchor_age_max": (max(ages) if ages else None)}
            bad.append(rec)
    return bad


def run_v06_age(family, s, protocol, reset_on_switch):
    """Verbatim stage2 run_v06 loop; only audit() -> audit_with_age()."""
    cfg0 = D.transfer_world(family, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    ag = CausalCertV06Agent(cfg0)
    ag.reset()
    obs = env.reset()
    all_claims = []; violations = []; meals = 0; steps = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            ph = step // SP
            D.switch_phase(env, family, pseed(s, ph))
            obs = env._observe()
            if reset_on_switch:
                ag.obs.clear(); ag.regions.clear(); ag.regions_in.clear()
                ag.remaining.clear(); ag.consumed.clear(); ag.miss_points.clear()
                ag.last_visible.clear(); ag.last_invisible.clear()
                ag.known.clear(); ag.lens_budget.clear(); ag.lens_plan = None
                ag.claims = []
        if not obs.alive:
            break
        n_before = len(ag.claims)
        action = ag.act(obs)
        new_claims = ag.claims[n_before:]
        truth = {e.entity_id: (e.x, e.y) for e in env.config.resources}
        all_claims.extend(new_claims)
        violations.extend(audit_with_age(new_claims, truth, float(env.config.interaction_radius), ag))
        headroom_ok = obs.energy < env.config.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            landed = eid is not None
            gain = float(sr.info.get("energy_gained", 0.0))
            if landed:
                meals += 1
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    ls = ag.lens_stats()
    return {"arm": "D6r" if reset_on_switch else "D6", "protocol": protocol,
            "family": family, "s": s, "alive": alive, "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4),
            "n_cert_in": ag.n_cert_in, "n_cert_out": ag.n_cert_out,
            "n_claims": len(all_claims), "n_violations": len(violations),
            "violations_sample": violations[:10],
            "lens_attempts": ls["n_attempts"],
            "lens_separated": ls["n_separated_ge_1p4"],
            "lens_both_landed": ls["n_both_landed_separated"],
            "lens_steps": ls["n_lens_steps"]}


def worker(task):
    kind, family, s, protocol = task
    if kind == "D6":
        return run_v06_age(family, s, protocol, False)
    if kind == "D6r":
        return run_v06_age(family, s, protocol, True)
    if kind == "v015":
        return S2.run_v015(family, s, protocol)
    if kind == "oracle":
        return S2.run_oracle(family, s, protocol)
    raise ValueError(kind)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/stage2_anchor_age_2200040_20261114_v2.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = []
    for fam in FAMS:
        for s in range(N):
            tasks += [("D6", fam, s, "S"), ("D6r", fam, s, "S"),
                      ("D6", fam, s, "T"), ("v015", fam, s, "S"),
                      ("v015", fam, s, "T"), ("oracle", fam, s, "S"),
                      ("oracle", fam, s, "T")]
    for s in range(N):
        tasks += [("D6", STATIC_FAM, s, "T"), ("v015", STATIC_FAM, s, "T"),
                  ("oracle", STATIC_FAM, s, "T")]
    with Pool(args.workers) as pool:
        rows = pool.map(worker, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["arm"], r["family"], r["protocol"], r["s"]))

    # A1 behavior-unchanged gate: compare to archive on shared fields
    arch = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    arch_by = {(r["arm"], r["family"], r["protocol"], r["s"]): r for r in arch["per_life"]}
    SHARED = ("alive", "steps", "meals", "n_violations", "n_claims", "energy_end")
    a1_bad = []
    for r in rows:
        a = arch_by.get((r["arm"], r["family"], r["protocol"], r["s"]))
        if a is None:
            continue
        for f in SHARED:
            if f in r and f in a and r[f] != a[f]:
                a1_bad.append({"key": [r["arm"], r["family"], r["protocol"], r["s"]],
                               "field": f, "new": r[f], "archive": a[f]})
    a1_pass = not a1_bad

    # collect all violation records with anchor age (D6/D6r arms)
    viols = []
    for r in rows:
        if r["arm"] in ("D6", "D6r"):
            for v in r.get("violations_sample", []):
                viols.append({"arm": r["arm"], "family": r["family"],
                              "protocol": r["protocol"], "s": r["s"], **v})
    n_viol = len(viols)
    with_age = [v for v in viols if v.get("anchor_age_min") is not None]
    a2_frac = len(with_age) / n_viol if n_viol else 0.0
    ages_min = [v["anchor_age_min"] for v in with_age]
    a3_nonzero = any(a > 0 for a in ages_min)
    short_lt3 = sum(1 for a in ages_min if a < 3)
    short_frac = short_lt3 / len(ages_min) if ages_min else 0.0
    ge3_frac = sum(1 for a in ages_min if a >= 3) / len(ages_min) if ages_min else 0.0
    age_hist = {}
    for a in ages_min:
        age_hist[a] = age_hist.get(a, 0) + 1

    # verdict tree
    if not (a1_pass and a2_frac >= 0.50 and a3_nonzero):
        verdict = "V4_floor_device_failure"
    elif ge3_frac >= 0.80:
        verdict = "V1_ttl3_reaches_majority"
    elif short_frac >= 0.50:
        verdict = "V2_ttl3_structurally_short"
    else:
        verdict = "V3_mixed_indeterminate"

    payload = {
        "band": BAND, "n_tasks": len(tasks),
        "A1_behavior_unchanged": {"pass": a1_pass, "n_mismatch": len(a1_bad),
                                  "sample": a1_bad[:8]},
        "A2_anchor_age_available_frac": round(a2_frac, 4),
        "A3_nonzero_age": a3_nonzero,
        "n_violations_sampled": n_viol, "n_with_anchor_age": len(with_age),
        "anchor_age_min_histogram": dict(sorted(age_hist.items())),
        "short_lt3_frac": round(short_frac, 4), "ge3_frac": round(ge3_frac, 4),
        "verdict": verdict,
        "per_life": rows,
        "elapsed_s": round(time.time() - t0, 1),
    }
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"A1_behavior_unchanged={a1_pass} (mism={len(a1_bad)}) A2_frac={a2_frac:.3f} A3_nonzero={a3_nonzero}")
    print(f"n_viol={n_viol} with_age={len(with_age)} short_lt3_frac={short_frac:.3f} ge3_frac={ge3_frac:.3f}")
    print(f"age_hist={dict(sorted(age_hist.items()))}")
    print(f"VERDICT={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())