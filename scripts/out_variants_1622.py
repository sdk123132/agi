"""docs/1622 -- D1 REPLACEMENT: does optimising the OUT reaction actually HELP?

docs/1423's dual-arm gate judged IN red / OUT green on the same device, but wrote
explicitly "GREEN != beneficial": it proved only that there is an object to change
and that changing it moves behaviour. This is the first measurement of BENEFIT.

Baseline is the CURRENT OUT reaction (certify_constraint=True, three new flags
off) -- NOT v0.15. The question is "can the OUT reaction be better", so the
control must be the existing OUT reaction.

Five arms, two NEW independent bands (verified free: 0 seed-field hits):
  base   : current OUT reaction
  VA     : out_energy_guard
  VB     : out_bite_target
  VC     : out_no_rest_fallback
  ALL    : all three

Frozen judgement: net difference CI must exclude 0 on BOTH bands.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from invariant_chain_agent import InvariantChainAgent  # noqa: E402

OUT = ROOT / "results" / "out_variants_1622_r3.json"
BANDS = {"J": list(range(6100000, 6100200)),
         "K": list(range(6150000, 6150200))}
HORIZON = 300
ARMS = {
    "base": {},
    "VA": {"out_energy_guard": True},
    "VB": {"out_bite_target": True},
    "VC": {"out_fallback_est": True},
    "ALL": {"out_energy_guard": True, "out_bite_target": True,
            "out_fallback_est": True},
}


def run_one(seed, flags):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    # docs/1622 pre-run revision: the FIRST round used CertifiedCuriosityAgent
    # and got cert_out == 0 everywhere. Reading dual_arm_precheck.load_units()
    # showed 1423's OUT-green came from d1_exit_family_probe_1419.json, i.e. the
    # InvariantChainAgent family. 1417/1420 both warn the two families must not
    # be extrapolated to each other -- that is exactly the mistake round 1 made.
    ag = InvariantChainAgent(cfg, certify=True, **flags)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        headroom_ok = obs.energy < cfg.max_energy
        r = env.step(a)
        # docs/1622 device fix: this family has NO learn_step. act() calls
        # observe() internally, but BITE outcomes must be fed explicitly via
        # ag.bite(...), verbatim from d1_exit_family_probe.run_life. Round 2
        # omitted it, so regions never contracted, no claims were produced and
        # every life died early (0/200) -- a device error, not a result.
        if a.kind == ActionType.FORAGE:
            eid = r.info.get("consumed_resource_id")
            landed = eid is not None
            gain = float(r.info.get("energy_gained", 0.0) or 0.0)
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = r.observation
        if r.done:
            break
    return {"seed": seed, "surv": int(bool(obs.alive)),
            "steps": obs.step, "energy": obs.energy,
            "n_cert_out": ag.n_cert_out, "n_cert_in": ag.n_cert_in,
            "n_veto": getattr(ag, "n_cert_out", 0),
            "n_guard_block": getattr(ag, "n_out_guard_block", 0)}


def boot_ci(diffs, n_boot=2000, seed=12345):
    """Deterministic bootstrap CI of the mean paired difference."""
    import random
    rng = random.Random(seed)
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    means = []
    for _ in range(n_boot):
        s = sum(diffs[rng.randrange(n)] for _ in range(n))
        means.append(s / n)
    means.sort()
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    data = {}
    for bname, seeds in BANDS.items():
        data[bname] = {}
        for arm, flags in ARMS.items():
            rows = [run_one(s, flags) for s in seeds]
            rows.sort(key=lambda r: r["seed"])
            data[bname][arm] = rows
            alive = sum(r["surv"] for r in rows)
            print(f"  band{bname} {arm:5s} alive={alive:3d}/{len(rows)} "
                  f"cert_out={sum(r['n_cert_out'] for r in rows):6d} "
                  f"guard_block={sum(r['n_guard_block'] for r in rows):5d} "
                  f"[{time.time()-t0:.0f}s]", flush=True)

    analysis = {}
    for arm in ARMS:
        if arm == "base":
            continue
        per_band = {}
        for bname in BANDS:
            b = {r["seed"]: r for r in data[bname]["base"]}
            v = {r["seed"]: r for r in data[bname][arm]}
            seeds = sorted(b)
            diffs = [v[s]["surv"] - b[s]["surv"] for s in seeds]
            lo, hi = boot_ci(diffs)
            per_band[bname] = {
                "net": sum(diffs), "n": len(seeds),
                "ci_lo": lo, "ci_hi": hi,
                "excludes_zero": (lo > 0 or hi < 0),
                "positive": lo > 0,
                "base_alive": sum(b[s]["surv"] for s in seeds),
                "arm_alive": sum(v[s]["surv"] for s in seeds),
                "dose_cert_out": sum(v[s]["n_cert_out"] for s in seeds),
                "guard_block": sum(v[s]["n_guard_block"] for s in seeds),
            }
        both_pos = all(x["positive"] for x in per_band.values())
        analysis[arm] = {"bands": per_band, "gain_two_bands": both_pos}

    base_floor = {b: sum(r["surv"] for r in data[b]["base"]) for b in BANDS}
    any_dose = any(analysis[a]["bands"][b]["dose_cert_out"] > 0
                   for a in analysis for b in BANDS)
    winners = [a for a in analysis if analysis[a]["gain_two_bands"]]
    any_single = any(x["positive"] for a in analysis
                     for x in analysis[a]["bands"].values())

    if not any_dose:
        verdict = "S1_no_dose"
    elif winners:
        verdict = "S1_gain_two_bands"
    elif any_single:
        verdict = "S1_gain_single_band"
    else:
        verdict = "S1_all_no_gain"

    payload = {
        "docs": "1622", "prereg": "docs/1622",
        "authorization": "D-2026-11-17-02 (d1授权)",
        "question": "1423 said OUT is GREEN (has an object, moves behaviour). "
                    "Does optimising it actually HELP? First benefit measurement.",
        "baseline": "current OUT reaction (certify_constraint=True, 3 flags off)",
        "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
        "n_per_band": len(next(iter(BANDS.values()))), "horizon": HORIZON,
        "base_alive_per_band": base_floor,
        "analysis": analysis, "winners": winners, "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 1),
        "rows": data,
        "limits": "make_world single-phase + CertifiedCuriosityAgent family "
                  "(same family as 1417/1423); NOT p_body, NOT stage13; "
                  "bootstrap CI deterministic seed 12345, 2000 resamples; "
                  "GREEN in 1423 never meant beneficial -- this measures benefit",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print()
    for arm, a in analysis.items():
        for b, x in a["bands"].items():
            print(f"  {arm:5s} band{b} net={x['net']:+4d} "
                  f"CI=[{x['ci_lo']:+.4f},{x['ci_hi']:+.4f}] "
                  f"excl0={x['excludes_zero']} pos={x['positive']}")
    print("winners:", winners)
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())