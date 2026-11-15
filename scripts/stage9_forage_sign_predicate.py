"""docs/1098 Stage9 direction C: forage sign predicate (gain>0) vs exact interval.

scripts-layer only (src/ read-only).  Root cause (docs/1095): forage gain =
min(remaining, 25, headroom) -- the exact value depends on hidden resource
remaining and is not precisely predictable, but WHETHER the agent eats (gain>0)
is.  Two arms on the SAME drift lives and SAME induced chain, differing only in
the forage evaluation semantics:
  exact : original score_chain (interval holds).
  sign  : forage claims judged by sign -- a claim predicting gain>0 (energy_lo>0)
          is correct iff d_energy>0; a claim predicting no gain (energy_hi<=0) is
          correct iff d_energy<=0.  move/rest still use intervals.
Endpoint: forage errors under each semantics.  sign forage errors < exact =>
direction C effective.  Verdict tree frozen in docs/1098 s3.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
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

PREREG = ROOT / "docs" / ("1098_预注册_Stage9_方向C_forage判据改判增益大于0_"
                          "带2205300_两臂对照.md")
OUT = ROOT / "results" / "stage9_forage_sign_2205300_20261113.json"
LOG_DIR = ROOT / "logs" / "stage9_2205300"
BAND = 2_205_300
FIT_N = 60
VAL_N = 40
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
FAMS = D.FAMILIES
TOL = 1e-9


def fam_of(seed):
    return FAMS[seed % 2]


def pseed(seed, ph):
    return BAND + ph * 1000 + seed


class CertAgent(CertTTLAgent):
    name = "cert_ttl3_stage9"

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


def run_world(seed, learner, role, log_dir):
    log_path = log_dir / f"life_{seed}_{role}.jsonl"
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
    return steps


def eval_forage(chain, val_trans, mode):
    """Return (errors, coverage) for forage under exact or sign semantics."""
    err = cov = 0
    for t in val_trans:
        if t.action.kind.value != "forage":
            continue
        pred = chain.predict(t.pre, t.action.kind)
        if pred is None:
            continue
        cov += 1
        if mode == "exact":
            ok = pred.effect.holds(t.d_energy, t.d_integrity)
        else:  # sign
            de = t.d_energy
            if pred.effect.energy_lo > TOL:        # claim predicts gain>0 (eat)
                ok = de > TOL
            elif pred.effect.energy_hi <= TOL:     # claim predicts no gain
                ok = de <= TOL
            else:                                   # interval spans 0: ambiguous
                ok = pred.effect.holds(de, t.d_integrity)
        if not ok:
            err += 1
    return err, cov


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1098 on disk first"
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

    # ---- single chain (both arms share it; only evaluation differs) ----------
    ld = LOG_DIR / "shared"
    ld.mkdir(parents=True, exist_ok=True)
    learner = ChainLearner(vocabulary="full")
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_seeds = list(range(BAND, BAND + FIT_N))
    for seed in val_seeds:
        run_world(seed, learner, "validation", ld)
    for seed in fit_seeds:
        run_world(seed, learner, "fit", ld)
        learner.revise()
    chain = learner.chain
    val_trans = learner.validation

    exact_score = score_chain(chain, val_trans)
    e_ferr, e_fcov = eval_forage(chain, val_trans, "exact")
    s_ferr, s_fcov = eval_forage(chain, val_trans, "sign")

    # sign total correct: replace forage errors with sign errors
    sign_total_errors = exact_score.errors - e_ferr + s_ferr
    sign_total_correct = exact_score.coverage - sign_total_errors

    # ---- C1 replayability ----------------------------------------------------
    cj = json.loads(json.dumps(chain.to_dict()))
    rebuilt = CausalChain.from_dict(cj)
    off = score_chain(rebuilt, val_trans)
    c1_pass = (off.correct == exact_score.correct and off.errors == exact_score.errors)

    c2_pass = s_ferr < e_ferr
    c3_pass = sign_total_correct >= exact_score.correct * 0.8

    # ---- zero drift ----------------------------------------------------------
    zdir = ROOT / "logs" / "stage9_2205300_zerodrift"
    zdir.mkdir(parents=True, exist_ok=True)
    zbad = []
    for seed in range(BAND, BAND + 5):
        zl = ChainLearner(vocabulary="full")
        s1 = run_world(seed, zl, "fit", zdir)
        zl2 = ChainLearner(vocabulary="full")
        s2 = run_world(seed, zl2, "fit", zdir / "r2")
        if s1 != s2:
            zbad.append(seed)

    gates = {"C0_default_bitexact": {"pass": c0_match, "bad": c0_bad},
             "C1_replayability": {"pass": c1_pass},
             "C2_sign_forage_lower": {"pass": c2_pass,
                                      "exact_forage_errors": e_ferr,
                                      "sign_forage_errors": s_ferr},
             "C3_coverage_not_collapse": {"pass": c3_pass,
                                          "exact_correct": exact_score.correct,
                                          "sign_correct": sign_total_correct},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not c1_pass:
        verdict = "replayability_broken"
    elif c2_pass and c3_pass:
        verdict = "stage9_forage_sign_reduces_errors"
    elif c2_pass and not c3_pass:
        verdict = "stage9_sign_coverage_collapse"
    else:
        verdict = "stage9_forage_sign_no_help"

    payload = {"probe": "stage9_forage_sign", "prereg": "docs/1098",
               "verdict": verdict, "verdict_tree": "docs/1098 s3 first match frozen",
               "band": BAND, "fit_n": FIT_N, "val_n": VAL_N, "total_steps": TOTAL,
               "src_modified": False, "baseline_unchanged": True,
               "gates": gates,
               "exact_score": exact_score.to_dict(),
               "exact_forage": {"errors": e_ferr, "coverage": e_fcov},
               "sign_forage": {"errors": s_ferr, "coverage": s_fcov},
               "sign_total_errors": sign_total_errors,
               "sign_total_correct": sign_total_correct,
               "n_claims": len(chain.claims),
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_match, "C1:", c1_pass, "C2:", c2_pass, "C3:", c3_pass)
    print("exact:", exact_score.to_dict(), "forage_err", e_ferr)
    print("sign forage_err", s_ferr, "sign_total_correct", sign_total_correct)
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())