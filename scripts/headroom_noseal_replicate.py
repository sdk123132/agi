"""docs/1284: headroom_noseal independent-band replication (hard rule 3).

Generates Stage6-device fit/val logs on NEW bands 2266000/2266100 (global arm,
CertAgent TTL=3, S-protocol phase switch), then runs three arms (headroom_seal /
headroom_noseal / full_noseal) to replicate docs/1282 (coverage restore + low errors).
src/ untouched.

Run: .venv/Scripts/python.exe scripts/headroom_noseal_replicate.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, CausalChain, score_chain, Transition  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402
import headroom_bin_experiment as HB  # noqa: E402  (HEAD_VOCAB)
import seal_repair_experiment as SR  # noqa: E402  (NoSealChain)

BANDS = (2_266_000, 2_266_100)
FIT_N, VAL_N = 60, 40
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
FAMS = D.FAMILIES


class CertAgent(CertTTLAgent):
    name = "cert_ttl3_repl"
    def __init__(self, config, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)


def obs_payload(obs):
    return {"position": list(obs.position), "energy": obs.energy,
            "integrity": obs.integrity, "step": obs.step, "alive": obs.alive,
            "visible_resources": [
                {"entity_id": e.entity_id, "kind": e.kind, "x": e.x, "y": e.y,
                 "remaining_energy": e.remaining_energy} for e in obs.visible_resources],
            "visible_hazards": [
                {"entity_id": e.entity_id, "kind": e.kind, "x": e.x, "y": e.y,
                 "remaining_energy": e.remaining_energy} for e in obs.visible_hazards]}


def gen_log(band, seed, role, log_dir):
    fam = FAMS[seed % 2]
    def pseed(ph): return band + ph * 1000 + seed
    log_path = log_dir / f"life_{seed}_{role}.jsonl"
    log = JsonlEventLog(log_path)
    cfg0 = D.transfer_world(fam, pseed(0))
    env = ViabilityEnv(cfg0)
    agent = CertAgent(cfg0, **V015)
    agent.reset()
    obs = env.reset()
    log.append("reset", 0, {"world_seed": pseed(0), "family": fam, "observation": obs_payload(obs)})
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, pseed(step // SP_PHASE))
            obs = env._observe()
        if not obs.alive:
            break
        previous = obs
        action = agent.act(obs)
        sr = env.step(action)
        agent.learn_step(action, sr.info, sr.observation)
        steps += 1
        rec = log.append("step", steps, {"controller": agent.name, "action": action.to_dict(),
                                         "observation": obs_payload(sr.observation), "done": sr.done,
                                         "reward": 0.0, "info": sr.info})
        obs = sr.observation
        if sr.done:
            break
    return log_path


def load_trans(log_dir, band):
    from viability_agi.chain import transitions_from_log
    fit, val = [], []
    for s in range(band, band + FIT_N):
        p = log_dir / f"life_{s}_fit.jsonl"
        if p.exists():
            fit.extend(transitions_from_log(p))
    for s in range(band + FIT_N, band + FIT_N + VAL_N):
        p = log_dir / f"life_{s}_validation.jsonl"
        if p.exists():
            val.extend(transitions_from_log(p))
    return fit, val


ARMS = {"headroom_seal": (HB.HEAD_VOCAB, CausalChain),
        "headroom_noseal": (HB.HEAD_VOCAB, SR.NoSealChain),
        "full_noseal": ("full", SR.NoSealChain),
        "full_seal": ("full", CausalChain)}


def run_arm(arm, band, log_dir):
    vocab, cls = ARMS[arm]
    fit_trans, val_trans = load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=vocab)
    learner.chain = cls()
    for t in val_trans:
        learner.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()
    score = score_chain(learner.chain, val_trans)
    f_err = f_cov = 0
    for tr in val_trans:
        if tr.action.kind.value != "forage":
            continue
        pred = learner.chain.predict(tr.pre, tr.action.kind)
        if pred is None:
            continue
        f_cov += 1
        if not pred.effect.holds(tr.d_energy, tr.d_integrity):
            f_err += 1
    return {"arm": arm, "band": band, "forage_errors": f_err, "forage_coverage": f_cov,
            "width": round(score.width, 2), "n_claims": len(learner.chain.active())}


def band_worker(band):
    log_dir = ROOT / "logs" / f"headroom_repl_{band}" / "global"
    log_dir.mkdir(parents=True, exist_ok=True)
    if not sorted(log_dir.glob("life_*.jsonl")):
        for s in range(band + FIT_N, band + FIT_N + VAL_N):
            gen_log(band, s, "validation", log_dir)
        for s in range(band, band + FIT_N):
            gen_log(band, s, "fit", log_dir)
    out = {}
    for arm in ARMS:
        out[arm] = run_arm(arm, band, log_dir)
    return band, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/headroom_noseal_replicate_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(band_worker, list(BANDS))
    per_band = {}
    for band, out in results:
        seal = out["headroom_seal"]; noseal = out["headroom_noseal"]
        fullseal = out["full_seal"]; fullns = out["full_noseal"]
        full_base_err = fullseal["forage_errors"]
        cov_ok = noseal["forage_coverage"] >= seal["forage_coverage"]
        err_ok = full_base_err > 0 and noseal["forage_errors"] <= 0.2 * full_base_err
        ceiling = seal["forage_coverage"] >= 0.95 * fullseal["forage_coverage"] if fullseal["forage_coverage"] else False
        if full_base_err < 100:
            v = "R4_device_error"
        elif cov_ok and err_ok:
            v = "R1_band_replicated"
        else:
            v = "R3_band_not_replicated"
        per_band[str(band)] = {"arms": out, "full_baseline_err": full_base_err,
                               "noseal_cov_ok": cov_ok, "noseal_err_ok": err_ok,
                               "ceiling": ceiling, "verdict": v}
    vs = [p["verdict"] for p in per_band.values()]
    if all(v == "R4_device_error" for v in vs):
        overall = "R4_device_error"
    elif all(v == "R1_band_replicated" for v in vs):
        overall = "R1_replicated"
    elif any(v == "R1_band_replicated" for v in vs):
        overall = "R2_partial"
    else:
        overall = "R3_not_replicated"
    payload = {"bands": list(BANDS), "per_band": per_band, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for band, p in per_band.items():
        o = p["arms"]
        print("band %s: full_seal err=%s cov=%s | headroom_seal err=%s cov=%s | headroom_noseal err=%s cov=%s | full_noseal err=%s -> %s" % (
            band, o["full_seal"]["forage_errors"], o["full_seal"]["forage_coverage"],
            o["headroom_seal"]["forage_errors"], o["headroom_seal"]["forage_coverage"],
            o["headroom_noseal"]["forage_errors"], o["headroom_noseal"]["forage_coverage"],
            o["full_noseal"]["forage_errors"], p["verdict"]))
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())