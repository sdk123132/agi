"""docs/1228: T4 Ring1 epoch-domain chapter vs global vs phase_local (two bands).

scripts-layer, src/ read-only. epoch predicates injected into P.REGISTRY at
runtime (W5/1214 mode). Three arms on the SAME drift lives (fit/val split per
stage6): global (accumulate), phase_local (reset each phase), epoch_domain
(keep chain, stamp claims with epoch_is_k; cross-epoch claims degrade to amb
at val). Endpoint: score_chain errors/coverage/width on val, forage attribution.

Run: .venv/Scripts/python.exe scripts/t4_epoch_domain_chain.py --band 2264000 --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, CausalChain, score_chain  # noqa: E402
from viability_agi.chain import Transition, predicates as P  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

SP = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
FAMS = D.FAMILIES
FIT_N = 60
VAL_N = 40

# ---- runtime epoch predicate injection (src/ untouched) ---------------------
_EPOCH_CTX: dict[int, int] = {}

def set_epoch(obs, ph):
    _EPOCH_CTX[obs.step] = ph

def _mk_epoch_pred(ph):
    def test(obs):
        return _EPOCH_CTX.get(obs.step, -1) == ph
    return test

for ph in (0, 1, 2):
    P.REGISTRY[f"epoch_is_{ph}"] = _mk_epoch_pred(ph)
VOCAB_EPOCH = tuple(sorted(set(P.VOCABULARIES["full"]) | {f"epoch_is_{ph}" for ph in (0, 1, 2)}))


def fam_of(seed):
    return FAMS[seed % 2]


def pseed(seed, ph, band):
    return band + ph * 1000 + seed


class CertAgent(CertTTLAgent):
    name = "cert_ttl3_t4"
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


def run_world(seed, learner, role, arm, band, log_dir):
    log_path = log_dir / f"life_{seed}_{role}.jsonl"
    log = JsonlEventLog(log_path)
    fam = fam_of(seed)
    cfg0 = D.transfer_world(fam, pseed(seed, 0, band))
    env = ViabilityEnv(cfg0)
    agent = CertAgent(cfg0, **V015)
    agent.reset()
    obs = env.reset()
    set_epoch(obs, 0)
    log.append("reset", 0, {"world_seed": pseed(seed, 0, band), "family": fam,
                            "observation": obs_payload(obs)})
    steps = 0
    cur_phase = 0
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            cur_phase = step // SP
            D.switch_phase(env, fam, pseed(seed, cur_phase, band))
            obs = env._observe()
            set_epoch(obs, cur_phase)
            if arm == "phase_local" and role == "fit":
                learner.chain = CausalChain()
                learner._pending = []
        if not obs.alive:
            break
        previous = obs
        action = agent.act(obs)
        sr = env.step(action)
        agent.learn_step(action, sr.info, sr.observation)
        steps += 1
        set_epoch(sr.observation, cur_phase)
        rec = log.append("step", steps, {
            "controller": agent.name, "action": action.to_dict(),
            "observation": obs_payload(sr.observation), "done": sr.done,
            "reward": 0.0, "info": sr.info})
        anchor = Anchor(str(log_path), steps, rec.record_hash)
        trans = Transition(previous, action, sr.observation, dict(sr.info), anchor)
        if role == "fit":
            learner.observe_fit(trans)
        else:
            learner.observe_validation(trans)
        obs = sr.observation
        if sr.done:
            break
    return steps, bool(obs.alive and steps >= TOTAL)


def run_arm(arm, band, log_dir):
    vocab = VOCAB_EPOCH if arm == "epoch_domain" else "full"
    learner = ChainLearner(vocabulary=vocab)
    val_seeds = list(range(band + FIT_N, band + FIT_N + VAL_N))
    fit_seeds = list(range(band, band + FIT_N))
    for seed in val_seeds:
        run_world(seed, learner, "validation", arm, band, log_dir)
    for seed in fit_seeds:
        run_world(seed, learner, "fit", arm, band, log_dir)
        learner.revise()
    score = score_chain(learner.chain, learner.validation)
    # forage attribution
    f_err = f_cov = 0
    for tr in learner.validation:
        if tr.action.kind.value != "forage":
            continue
        pred = learner.chain.predict(tr.pre, tr.action.kind)
        if pred is None:
            continue
        f_cov += 1
        if not pred.effect.holds(tr.d_energy, tr.d_integrity):
            f_err += 1
    # epoch domain: count cross-epoch claims (when contains epoch_is_k)
    n_epoch_claims = sum(1 for c in learner.chain.active()
                         if any(w.startswith("epoch_is_") for w in c.when))
    return {"arm": arm, "errors": score.errors, "coverage": score.coverage,
            "width": round(score.width, 2),
            "forage_errors": f_err, "forage_coverage": f_cov,
            "n_claims": len(learner.chain.active()),
            "n_epoch_claims": n_epoch_claims}


def worker(task):
    arm, band, log_sub = task
    ld = ROOT / "logs" / log_sub / arm   # per-arm subdir: avoid log filename clash
    ld.mkdir(parents=True, exist_ok=True)
    return run_arm(arm, band, ld)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    band = args.band
    dst = ROOT / f"results/t4_epoch_domain_{band}_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    log_sub = f"t4_epoch_{band}"
    tasks = [(arm, band, log_sub) for arm in ("global", "phase_local", "epoch_domain")]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {r["arm"]: r for r in results}
    g = by["global"]; e = by["epoch_domain"]; pl = by["phase_local"]
    ratio = e["errors"] / g["errors"] if g["errors"] else 1.0
    width_ratio = e["width"] / g["width"] if g["width"] else 0.0
    cov_ratio = e["coverage"] / g["coverage"] if g["coverage"] else 0.0
    # device self-check: epoch_domain must have epoch claims + degradation
    if e["n_epoch_claims"] == 0:
        verdict = "V5_device_epoch_not_induced"
    elif ratio < 0.8 and width_ratio >= 0.5 and cov_ratio >= 0.8:
        verdict = "V1_epoch_effective_no_collapse"
    elif ratio >= 0.95:
        verdict = "V2_epoch_no_margin"
    elif ratio < 0.8 and (width_ratio < 0.5 or cov_ratio < 0.8):
        verdict = "V3_epoch_collapse"
    else:
        verdict = "V4_intermediate"
    payload = {"band": band, "arms": by,
               "epoch_vs_global": {"errors_ratio": round(ratio, 4),
                                   "width_ratio": round(width_ratio, 4),
                                   "coverage_ratio": round(cov_ratio, 4)},
               "verdict": verdict, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for arm in ("global", "phase_local", "epoch_domain"):
        r = by[arm]
        print(f"{arm}: errors={r['errors']} cov={r['coverage']} width={r['width']} "
              f"forage_err={r['forage_errors']} epoch_claims={r['n_epoch_claims']}")
    print(f"epoch/global errors_ratio={ratio:.3f} width_ratio={width_ratio:.3f} "
          f"cov_ratio={cov_ratio:.3f} VERDICT={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())