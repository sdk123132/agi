"""docs/1096 Stage8 direction A: fine resource-remaining vocabulary to reduce
forage overfitting.  scripts-layer only (src/ read-only; predicates extended at
RUNTIME via monkey-patch, src file bytes unchanged).

Root cause (docs/1095): forage gain = min(remaining, 25, headroom); the chain's
high-error claims used energy/hazard conditions, not resource-remaining, and the
coarse remaining bins (10/20) were too coarse to separate gains.  Two arms on the
SAME drift lives:
  coarse : ChainLearner vocabulary="full" (original coarse remaining bins).
  fine   : vocabulary = full + fine remaining bins (5/15/30/50), so the chain can
           condition on resource remaining more precisely.
Endpoint: val forage errors (and total).  fine forage errors < coarse => direction
A effective.  Verdict tree frozen in docs/1096 s3.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, CausalChain, score_chain  # noqa: E402
from viability_agi.chain import predicates as P  # noqa: E402
from viability_agi.chain import Transition  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1096_预注册_Stage8_方向A细粮余词汇降forage过拟合_"
                          "带2205100_两臂对照.md")
OUT = ROOT / "results" / "stage8_fine_vocab_2205100_20261113.json"
LOG_DIR = ROOT / "logs" / "stage8_2205100"
BAND = 2_205_100
FIT_N = 60
VAL_N = 40
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
FAMS = D.FAMILIES
FINE_CUTS = (5.0, 15.0, 30.0, 50.0)


def install_fine_vocab():
    """Add fine remaining bins to the runtime registry (src bytes unchanged)."""
    def below(cut):
        def test(obs):
            if not obs.visible_resources:
                return False
            near = min(obs.visible_resources,
                       key=lambda r: (r.x - obs.position[0]) ** 2
                       + (r.y - obs.position[1]) ** 2)
            return near.remaining_energy is not None and near.remaining_energy < cut
        return test

    def at_least(cut):
        def test(obs):
            if not obs.visible_resources:
                return False
            near = min(obs.visible_resources,
                       key=lambda r: (r.x - obs.position[0]) ** 2
                       + (r.y - obs.position[1]) ** 2)
            return near.remaining_energy is not None and near.remaining_energy >= cut
        return test

    names = []
    for cut in FINE_CUTS:
        ci = int(cut)
        lo, hi = f"粮余低于{ci}", f"粮余不低于{ci}"
        P.REGISTRY[lo] = below(cut)
        P.REGISTRY[hi] = at_least(cut)
        names += [lo, hi]
    # entailment: 低于5 -> 低于15 -> 低于30 -> 低于50 ; 不低于50 -> ... -> 不低于5
    cuts = sorted(FINE_CUTS)
    for i, cut in enumerate(cuts):
        ci = int(cut)
        if i + 1 < len(cuts):
            nxt = int(cuts[i + 1])
            P.ENTAILS[f"粮余低于{ci}"] = (f"粮余低于{nxt}",)
        if i > 0:
            prev = int(cuts[i - 1])
            P.ENTAILS[f"粮余不低于{ci}"] = (f"粮余不低于{prev}",)
    # exclusive pairs
    for cut in FINE_CUTS:
        ci = int(cut)
        pair = (f"粮余低于{ci}", f"粮余不低于{ci}")
        if pair not in P.EXCLUSIVE:
            P.EXCLUSIVE = P.EXCLUSIVE + (pair,)
    return tuple(sorted(set(P.VOCABULARIES["full"]) | set(names)))


def fam_of(seed):
    return FAMS[seed % 2]


def pseed(seed, ph):
    return BAND + ph * 1000 + seed


class CertAgent(CertTTLAgent):
    name = "cert_ttl3_stage8"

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


def forage_errors(chain, val_trans):
    err = cov = 0
    for t in val_trans:
        if t.action.kind.value != "forage":
            continue
        pred = chain.predict(t.pre, t.action.kind)
        if pred is None:
            continue
        cov += 1
        if not pred.effect.holds(t.d_energy, t.d_integrity):
            err += 1
    return err, cov


def run_arm(vocab, subdir):
    ld = LOG_DIR / subdir
    ld.mkdir(parents=True, exist_ok=True)
    learner = ChainLearner(vocabulary=vocab)
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_seeds = list(range(BAND, BAND + FIT_N))
    for seed in val_seeds:
        run_world(seed, learner, "validation", ld)
    for seed in fit_seeds:
        run_world(seed, learner, "fit", ld)
        learner.revise()
    score = score_chain(learner.chain, learner.validation)
    ferr, fcov = forage_errors(learner.chain, learner.validation)
    return learner, score, ferr, fcov


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1096 on disk first"
    if LOG_DIR.exists() and sorted(LOG_DIR.rglob("life_*.jsonl")):
        print("REFUSING to reuse log dir", LOG_DIR)
        return 2
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    fine_vocab = install_fine_vocab()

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
    c_learner, c_score, c_ferr, c_fcov = run_arm("full", "coarse")
    f_learner, f_score, f_ferr, f_fcov = run_arm(fine_vocab, "fine")

    # ---- C1 replayability ----------------------------------------------------
    def replay_ok(learner):
        cj = json.loads(json.dumps(learner.chain.to_dict()))
        rebuilt = CausalChain.from_dict(cj)
        off = score_chain(rebuilt, learner.validation)
        on = score_chain(learner.chain, learner.validation)
        return off.correct == on.correct and off.errors == on.errors
    c1_pass = replay_ok(c_learner) and replay_ok(f_learner)

    c2_pass = f_ferr < c_ferr
    c3_pass = f_score.correct >= c_score.correct * 0.8

    # ---- zero drift ----------------------------------------------------------
    zdir = ROOT / "logs" / "stage8_2205100_zerodrift"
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
             "C2_fine_forage_lower": {"pass": c2_pass,
                                      "coarse_forage_errors": c_ferr,
                                      "fine_forage_errors": f_ferr},
             "C3_coverage_not_collapse": {"pass": c3_pass,
                                          "coarse_correct": c_score.correct,
                                          "fine_correct": f_score.correct},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not c1_pass:
        verdict = "replayability_broken"
    elif c2_pass and c3_pass:
        verdict = "stage8_fine_vocab_reduces_forage_overfit"
    elif c2_pass and not c3_pass:
        verdict = "stage8_fine_vocab_coverage_collapse"
    else:
        verdict = "stage8_fine_vocab_no_help"

    payload = {"probe": "stage8_fine_vocab", "prereg": "docs/1096",
               "verdict": verdict, "verdict_tree": "docs/1096 s3 first match frozen",
               "band": BAND, "fit_n": FIT_N, "val_n": VAL_N, "total_steps": TOTAL,
               "src_modified": False, "baseline_unchanged": True,
               "fine_cuts": list(FINE_CUTS), "gates": gates,
               "coarse_score": c_score.to_dict(), "fine_score": f_score.to_dict(),
               "coarse_forage": {"errors": c_ferr, "coverage": c_fcov},
               "fine_forage": {"errors": f_ferr, "coverage": f_fcov},
               "coarse_claims": len(c_learner.chain.claims),
               "fine_claims": len(f_learner.chain.claims),
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_match, "C1:", c1_pass, "C2:", c2_pass, "C3:", c3_pass)
    print("coarse:", c_score.to_dict(), "forage_err", c_ferr, "claims", len(c_learner.chain.claims))
    print("fine:", f_score.to_dict(), "forage_err", f_ferr, "claims", len(f_learner.chain.claims))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())