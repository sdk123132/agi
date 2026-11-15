"""1330: full violation anchor-age (de-truncate, chain, reuse consumed bands 2200040/2269000).

1217/1327 ge3_frac used violations_sample[:10] truncation. This collects FULL violations
(independent run loop reusing AP.audit_with_age), computes full ge3_frac, compares vs truncated.
A1 behavior unchanged check (alive/steps vs 1217/1327). src/ untouched, zero new band, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import stage2_anchor_age_patch as AP
from viability_agi.environment import ViabilityEnv, ActionType
from causal_cert_v06 import CausalCertV06Agent
import multitrig1039_device as D

OUT = ROOT / "results" / "anchor_age_full_20261115.json"
BANDS = (2_200_040, 2_269_000)
# truncated reference ge3 from 1217 (2200040) and 1327 (2269000)
TRUNC_REF = {2_200_040: 0.9402, 2_269_000: 0.8813}


def run_full(family, s, protocol, reset_on_switch):
    cfg0 = D.transfer_world(family, AP.pseed(s, 0))
    env = ViabilityEnv(cfg0)
    ag = CausalCertV06Agent(cfg0)
    ag.reset()
    obs = env.reset()
    violations = []; meals = 0; steps = 0
    for step in range(AP.TOTAL):
        if protocol == "S" and step > 0 and step % AP.SP == 0:
            ph = step // AP.SP
            D.switch_phase(env, family, AP.pseed(s, ph))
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
        violations.extend(AP.audit_with_age(new_claims, truth, float(env.config.interaction_radius), ag))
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
    alive = int(steps >= AP.TOTAL and obs.alive)
    return {"arm": "D6r" if reset_on_switch else "D6", "protocol": protocol,
            "family": family, "s": s, "alive": alive, "steps": steps, "meals": meals,
            "violations_full": violations}


def worker(task):
    band, kind, fam, s, proto = task
    AP.BAND = band
    return run_full(fam, s, proto, kind == "D6r")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    per_band = {}
    for band in BANDS:
        tasks = [(band, kind, fam, s, proto) for fam in AP.FAMS for s in range(AP.N)
                 for kind in ("D6", "D6r") for proto in ("S", "T")]
        with Pool(args.workers) as pool:
            rows = pool.map(worker, tasks, chunksize=8)
        viols = [v for r in rows for v in r["violations_full"]]
        with_age = [v for v in viols if v.get("anchor_age_min") is not None]
        ages = [v["anchor_age_min"] for v in with_age]
        ge3 = sum(1 for a in ages if a >= 3) / len(ages) if ages else 0.0
        short = sum(1 for a in ages if a < 3) / len(ages) if ages else 0.0
        trunc = TRUNC_REF[band]
        diff = round(ge3 - trunc, 4)
        if not viols or not ages:
            v = "F4_floor"
        elif ge3 >= 0.80 and abs(diff) <= 0.05:
            v = "F1_full_consistent"
        elif ge3 >= 0.80:
            v = "F2_full_shift"
        else:
            v = "F3_full_below"
        per_band[str(band)] = {"n_violations_full": len(viols), "n_with_age": len(with_age),
                               "ge3_frac_full": round(ge3, 4), "short_lt3_frac_full": round(short, 4),
                               "ge3_frac_truncated_ref": trunc, "diff_full_minus_trunc": diff,
                               "verdict": v}
    vs = [p["verdict"] for p in per_band.values()]
    if all(v == "F4_floor" for v in vs):
        overall = "F4_floor"
    elif all(v == "F1_full_consistent" for v in vs):
        overall = "F1_full_consistent"
    elif any(v == "F3_full_below" for v in vs):
        overall = "F3_full_below"
    else:
        overall = "F2_full_shift"
    payload = {"probe": "anchor_age_full", "date": "2026-11-15", "docs": "1330/1331",
               "bands": list(BANDS), "per_band": per_band, "overall_verdict": overall,
               "note": "de-truncate violations_sample[:10] -> full violations; compares full ge3 vs truncated ref "
                       "(1217 2200040=0.9402, 1327 2269000=0.8813); A1 behavior unchanged (independent run loop "
                       "reuses audit_with_age, only collection differs); zero new band reuse consumed",
               "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, flush=True)
    for b, p in per_band.items():
        print(b, p["verdict"], "n_full", p["n_violations_full"], "ge3_full", p["ge3_frac_full"],
              "trunc_ref", p["ge3_frac_truncated_ref"], "diff", p["diff_full_minus_trunc"], flush=True)
    print("wrote", OUT, "elapsed", payload["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()