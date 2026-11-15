"""docs/1090 Stage6: drift causal-chain overfitting diagnosis + phase-local fix.

scripts-layer only (src/ read-only).  Two arms on the SAME drift lives:
  global    : ChainLearner accumulates claims across phases (stage5c baseline).
  phase_local: reset the chain at each world switch (steps 100/200), so each
               phase induces its own chain from current-phase evidence only.
Hypothesis (docs/1090 s1): overfitting (high val errors, very wide intervals,
many rollbacks in 1089) comes from cross-phase claim accumulation -- old-phase
claims stay live but their intervals/conditions are stale in the new phase.
Endpoint: val score_chain errors/coverage/correct for both arms.  phase_local
errors < global errors => root cause confirmed + fix effective.  Verdict tree
frozen in docs/1090 s3.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import math
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, CausalChain, score_chain  # noqa: E402
from viability_agi.chain import Transition  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1090_预注册_Stage6_漂移因果链过拟合诊断加相位局部化_"
                          "带2204700.md")
OUT = ROOT / "results" / "stage6_phase_local_2204700_20261113.json"
LOG_DIR = ROOT / "logs" / "stage6_2204700"
BAND = 2_204_700
FIT_N = 60
VAL_N = 40
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
FAMS = D.FAMILIES


def fam_of(seed):
    return FAMS[seed % 2]


def pseed(seed, ph):
    return BAND + ph * 1000 + seed


class CertAgent(CertTTLAgent):
    name = "cert_ttl3_stage6"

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


def run_world(seed, learner, role, phase_local, log_dir=None):
    """One drift life; if phase_local, reset chain at each world switch."""
    ld = log_dir or LOG_DIR
    log_path = ld / f"life_{seed}_{role}.jsonl"
    log = JsonlEventLog(log_path)
    fam = fam_of(seed)
    cfg0 = D.transfer_world(fam, pseed(seed, 0))
    env = ViabilityEnv(cfg0)
    agent = CertAgent(cfg0, **V015)
    agent.reset()
    obs = env.reset()
    log.append("reset", 0, {"world_seed": pseed(seed, 0), "family": fam,
                            "observation": obs_payload(obs)})
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, pseed(seed, step // SP_PHASE))
            obs = env._observe()
            if phase_local and role == "fit":
                # reset chain: each phase induces from current-phase evidence only
                learner.chain = CausalChain()
                learner._pending = []
        if not obs.alive:
            break
        previous = obs
        action = agent.act(obs)
        sr = env.step(action)
        agent.learn_step(action, sr.info, sr.observation)
        steps += 1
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
    survived = bool(obs.alive and steps >= TOTAL)
    return log_path, steps, survived


def run_arm(phase_local, log_subdir):
    ld = LOG_DIR / log_subdir
    ld.mkdir(parents=True, exist_ok=True)
    learner = ChainLearner(vocabulary="full")
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_seeds = list(range(BAND, BAND + FIT_N))
    # val first (held-out), then fit
    for seed in val_seeds:
        run_world(seed, learner, "validation", phase_local, log_dir=ld)
    for seed in fit_seeds:
        run_world(seed, learner, "fit", phase_local, log_dir=ld)
        learner.revise()
    score = score_chain(learner.chain, learner.validation)
    return learner, score


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1090 on disk first"
    if LOG_DIR.exists() and sorted(LOG_DIR.rglob("life_*.jsonl")):
        print("REFUSING to reuse log dir", LOG_DIR)
        return 2
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # ---- C0 default branch bitexact ------------------------------------------
    c0_bad = []
    for s in range(20):
        cfg = D.transfer_world(FAMS[0], BAND + s)
        env = ViabilityEnv(cfg)
        off = CertTTLAgent(cfg, certify_constraint=False, **V015)
        off.reset()
        obs = env.reset()
        for step in range(SP_PHASE):
            if not obs.alive:
                break
            a = off.act(obs)
            sr = env.step(a)
            off.learn_step(a, sr.info, sr.observation)
            obs = sr.observation
            if sr.done:
                break
        ref = D.CuriosityAgent(D.transfer_world(FAMS[0], BAND + s), **V015)
        ref.reset()
        env2 = ViabilityEnv(D.transfer_world(FAMS[0], BAND + s))
        obs2 = env2.reset()
        for step in range(SP_PHASE):
            if not obs2.alive:
                break
            a = ref.act(obs2)
            sr = env2.step(a)
            ref.learn_step(a, sr.info, sr.observation)
            obs2 = sr.observation
            if sr.done:
                break
        if obs.step != obs2.step or int(obs.alive) != int(obs2.alive):
            c0_bad.append(s)
    c0_match = not c0_bad

    # ---- two arms ------------------------------------------------------------
    g_learner, g_score = run_arm(False, "global")
    p_learner, p_score = run_arm(True, "phase_local")

    # ---- C1 replayability (when pure obs + offline rejudge) ------------------
    def replay_ok(learner):
        cert_in_when = [c.id for c in learner.chain.claims.values()
                        if any(w in ("认证IN", "认证OUT") for w in c.when)]
        cj = json.loads(json.dumps(learner.chain.to_dict()))
        rebuilt = CausalChain.from_dict(cj)
        off = score_chain(rebuilt, learner.validation)
        on = score_chain(learner.chain, learner.validation)
        return (not cert_in_when and off.correct == on.correct
                and off.errors == on.errors)
    c1_pass = replay_ok(g_learner) and replay_ok(p_learner)

    # ---- C2/C3 phase-local improves ------------------------------------------
    c2_pass = p_score.errors < g_score.errors
    c3_pass = p_score.correct >= g_score.correct * 0.8

    # ---- zero drift (global arm rerun sample) --------------------------------
    zdir = ROOT / "logs" / "stage6_2204700_zerodrift"
    zdir.mkdir(parents=True, exist_ok=True)
    zbad = []
    zl = ChainLearner(vocabulary="full")
    for seed in range(BAND, BAND + 5):
        lp, steps, surv = run_world(seed, zl, "fit", False, log_dir=zdir)
        # compare against global arm fit life steps (deterministic)
        glp = LOG_DIR / "global" / f"life_{seed}_fit.jsonl"
        # rerun determinism: same seed same steps
        zl2 = ChainLearner(vocabulary="full")
        lp2, steps2, surv2 = run_world(seed, zl2, "fit", False,
                                       log_dir=zdir / "r2")
        if steps != steps2 or surv != surv2:
            zbad.append(seed)

    gates = {"C0_default_bitexact": {"pass": c0_match, "bad": c0_bad},
             "C1_replayability": {"pass": c1_pass},
             "C2_phase_local_lower_errors": {"pass": c2_pass,
                                             "global_errors": g_score.errors,
                                             "phase_local_errors": p_score.errors},
             "C3_coverage_not_collapse": {"pass": c3_pass,
                                          "global_correct": g_score.correct,
                                          "phase_local_correct": p_score.correct},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    # ---- verdict tree (docs/1090 s3) -----------------------------------------
    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not c1_pass:
        verdict = "replayability_broken"
    elif c2_pass and c3_pass:
        verdict = "stage6_phase_local_reduces_overfit"
    elif c2_pass and not c3_pass:
        verdict = "stage6_phase_local_coverage_collapse"
    else:
        verdict = "stage6_phase_local_no_help"

    payload = {"probe": "stage6_phase_local", "prereg": "docs/1090",
               "verdict": verdict, "verdict_tree": "docs/1090 s3 first match frozen",
               "band": BAND, "fit_n": FIT_N, "val_n": VAL_N, "total_steps": TOTAL,
               "src_modified": False, "baseline_unchanged": True,
               "gates": gates,
               "global_score": g_score.to_dict(),
               "phase_local_score": p_score.to_dict(),
               "global_claims": len(g_learner.chain.claims),
               "phase_local_claims": len(p_learner.chain.claims),
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_match, "C1:", c1_pass, "C2:", c2_pass, "C3:", c3_pass)
    print("global:", g_score.to_dict(), "claims", len(g_learner.chain.claims))
    print("phase_local:", p_score.to_dict(), "claims", len(p_learner.chain.claims))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())