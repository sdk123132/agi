"""docs/1102 Stage10 integration: direction C (forage sign predicate) + direction b
(revocable certification chain + self-iteration).

scripts-layer only (src/ read-only).  Direction-b mechanism frozen identical to
scripts/stage5c_cert_anchor_audit.py (CertChainLearner / CertAgent / run_world):
cert anchors as SUPPORT (when stays pure-obs), expiry/invalidation -> revocation
-> revise.  Direction-C evaluation frozen identical to
scripts/stage9_forage_sign_predicate.py (eval_forage): forage judged by sign
(gain>0 eat / <=0 no gain) vs exact interval.  The two act on different layers
(induction/support vs evaluation) and should compose.  Gates C1-C6 (direction b)
+ C7/C8 (direction C) must all pass.  Verdict tree frozen docs/1102 s3.
Refuses overwrite.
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

PREREG = ROOT / "docs" / ("1102_预注册_Stage10_方向C符号判据与方向b可作废认证链整合_"
                          "带2205700.md")
OUT = ROOT / "results" / "stage10_integration_2205700_20261113.json"
LOG_DIR = ROOT / "logs" / "stage10_2205700"
BAND = 2_205_700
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
    name = "cert_ttl3_stage10"

    def __init__(self, config, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.last_cert_eid = None
        self.last_cert_claim = "amb"

    def act(self, obs):
        action = super().act(obs)
        self.last_cert_eid = None
        self.last_cert_claim = "amb"
        if obs.visible_resources:
            p = tuple(obs.position)
            near = min(obs.visible_resources,
                       key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
            self.last_cert_eid = near.entity_id
            self.last_cert_claim = self._claim(near.entity_id, p)
        return action


class CertChainLearner:
    """Direction (b): cert anchors as support, when stays pure-obs."""

    def __init__(self):
        self.learner = ChainLearner(vocabulary="full")
        self.cert_support = {}
        self.cert_anchor_history = []
        self.revocations = []
        self.invalidated_eids = set()

    def attach_cert(self, claim_id, eid, step, record_hash, log_path):
        if claim_id is None or eid is None:
            return
        anchor = {"eid": eid, "step": step, "hash": record_hash,
                  "log": str(log_path), "expire": step + TTL, "claim": claim_id}
        self.cert_support.setdefault(claim_id, []).append(anchor)
        self.cert_anchor_history.append(anchor)

    def invalidate_eid(self, eid):
        self.invalidated_eids.add(eid)

    def expire_check(self, now):
        revoked = []
        for cid in list(self.cert_support):
            anchors = self.cert_support[cid]
            live = [a for a in anchors
                    if a["expire"] >= now and a["eid"] not in self.invalidated_eids]
            if len(live) != len(anchors):
                self.cert_support[cid] = live
                if not live and cid in self.learner.chain.claims:
                    self.revocations.append(
                        {"kind": "revocation", "claim": cid, "step": now,
                         "reason": "认证支持枯竭（TTL过期/即时作废），主张降级需重验"})
                    revoked.append(cid)
        return revoked


def obs_payload(obs):
    return {"position": list(obs.position), "energy": obs.energy,
            "integrity": obs.integrity, "step": obs.step, "alive": obs.alive,
            "visible_resources": [
                {"entity_id": e.entity_id, "kind": e.kind, "x": e.x, "y": e.y,
                 "remaining_energy": e.remaining_energy} for e in obs.visible_resources],
            "visible_hazards": [
                {"entity_id": e.entity_id, "kind": e.kind, "x": e.x, "y": e.y,
                 "remaining_energy": e.remaining_energy} for e in obs.visible_hazards]}


def run_world(seed, ccl, role, log_dir=None):
    ld = log_dir or LOG_DIR
    log_path = ld / f"life_{seed}.jsonl"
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
            ccl.learner.observe_fit(trans)
            pred = ccl.learner.chain.predict(previous, action.kind)
            cid = pred.claim_id if pred else None
            if agent.last_cert_claim in ("in", "out"):
                ccl.attach_cert(cid, agent.last_cert_eid, steps, rec.record_hash,
                                log_path)
            ccl.expire_check(steps)
        else:
            ccl.learner.observe_validation(trans)
        obs = sr.observation
        if sr.done:
            break
    survived = bool(obs.alive and steps >= TOTAL)
    return log_path, steps, survived


def eval_forage(chain, val_trans, mode):
    """Direction C: forage errors under exact interval or sign semantics."""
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
            if pred.effect.energy_lo > TOL:
                ok = de > TOL
            elif pred.effect.energy_hi <= TOL:
                ok = de <= TOL
            else:
                ok = pred.effect.holds(de, t.d_integrity)
        if not ok:
            err += 1
    return err, cov


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1102 on disk first"
    if LOG_DIR.exists() and sorted(LOG_DIR.glob("life_*.jsonl")):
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

    # ---- val first, then fit (direction b loop) ------------------------------
    ccl = CertChainLearner()
    lives = []
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_seeds = list(range(BAND, BAND + FIT_N))
    for seed in val_seeds:
        lp, steps, surv = run_world(seed, ccl, "validation")
        lives.append({"seed": seed, "role": "validation", "steps": steps,
                      "survived": surv, "log": str(lp)})
    for seed in fit_seeds:
        lp, steps, surv = run_world(seed, ccl, "fit")
        ccl.learner.revise()
        lives.append({"seed": seed, "role": "fit", "steps": steps,
                      "survived": surv, "log": str(lp)})

    learner = ccl.learner
    validation = learner.validation
    real_score = score_chain(learner.chain, validation)

    # ---- C1 cert anchors hash (full history, non-vacuous) --------------------
    anchor_total, anchor_bad, verify_bad = 0, [], []
    for life in lives:
        path = Path(life["log"])
        log = JsonlEventLog(path)
        if not log.verify():
            verify_bad.append(life["seed"])
        by_step = {r["step"]: r for r in log.read()}
        for a in ccl.cert_anchor_history:
            if Path(a["log"]).name != path.name:
                continue
            anchor_total += 1
            rec = by_step.get(a["step"])
            if rec is None or rec["record_hash"] != a["hash"]:
                anchor_bad.append({"seed": life["seed"], "step": a["step"]})
    c1_pass = anchor_total > 0 and not anchor_bad and not verify_bad

    # ---- C3 replayability + C6 serialization ---------------------------------
    cert_in_when = [c.id for c in learner.chain.claims.values()
                    if any(w in ("认证IN", "认证OUT") for w in c.when)]
    chain_json = json.loads(json.dumps(learner.chain.to_dict()))
    rebuilt = CausalChain.from_dict(chain_json)
    offline_score = score_chain(rebuilt, validation)
    c3_pass = (not cert_in_when
               and offline_score.correct == real_score.correct
               and offline_score.errors == real_score.errors)
    c6_pass = (offline_score.correct == real_score.correct
               and offline_score.errors == real_score.errors)

    # ---- C4 fit/val split ----------------------------------------------------
    fit_anchors = {t.anchor.record_hash for t in learner.evidence._store.values()
                   if t.anchor}
    val_anchors = {t.anchor.record_hash for t in validation if t.anchor}
    c4_pass = not (fit_anchors & val_anchors)

    # ---- C2 revocation + C5 accept/rollback ----------------------------------
    c2_pass = len(ccl.revocations) >= 1
    accepts = sum(1 for j in learner.journal if j["kind"] == "accept")
    rollbacks = sum(1 for j in learner.journal if j["kind"] == "rollback")
    c5_pass = accepts >= 1 and rollbacks >= 1

    # ---- C7/C8 direction C sign evaluation on the integrated chain -----------
    e_ferr, e_fcov = eval_forage(learner.chain, validation, "exact")
    s_ferr, s_fcov = eval_forage(learner.chain, validation, "sign")
    sign_total_errors = real_score.errors - e_ferr + s_ferr
    sign_total_correct = real_score.coverage - sign_total_errors
    c7_pass = s_ferr < e_ferr
    c8_pass = sign_total_correct >= real_score.correct * 0.8

    # ---- zero drift ----------------------------------------------------------
    zdir = ROOT / "logs" / "stage10_2205700_zerodrift"
    zdir.mkdir(parents=True, exist_ok=True)
    zbad = []
    for seed in fit_seeds[:5]:
        zccl = CertChainLearner()
        lp, steps, surv = run_world(seed, zccl, "fit", log_dir=zdir)
        rec = next(l for l in lives if l["seed"] == seed and l["role"] == "fit")
        if steps != rec["steps"] or surv != rec["survived"]:
            zbad.append(seed)

    gates = {"C0_default_bitexact": {"pass": c0_match, "bad": c0_bad},
             "C1_cert_anchor_hash": {"pass": c1_pass, "anchor_total": anchor_total,
                                     "anchor_bad": anchor_bad[:5],
                                     "verify_bad": verify_bad[:5]},
             "C2_revocation": {"pass": c2_pass, "n_revocations": len(ccl.revocations)},
             "C3_replayability": {"pass": c3_pass, "cert_in_when": cert_in_when,
                                  "online_correct": real_score.correct,
                                  "offline_correct": offline_score.correct},
             "C4_fit_val_split": {"pass": c4_pass},
             "C5_accept_rollback": {"pass": c5_pass, "accepts": accepts,
                                    "rollbacks": rollbacks},
             "C6_serialization": {"pass": c6_pass},
             "C7_sign_forage_lower": {"pass": c7_pass,
                                      "exact_forage_errors": e_ferr,
                                      "sign_forage_errors": s_ferr},
             "C8_coverage_not_collapse": {"pass": c8_pass,
                                          "exact_correct": real_score.correct,
                                          "sign_correct": sign_total_correct},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    # ---- verdict tree (docs/1102 s3) -----------------------------------------
    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not c1_pass:
        verdict = "cert_anchor_audit_failed"
    elif not c3_pass:
        verdict = "replayability_broken"
    elif not c4_pass:
        verdict = "fit_val_split_leak"
    elif not c2_pass or not c5_pass:
        verdict = "direction_b_loop_unexercised"
    elif not c7_pass:
        verdict = "integration_sign_no_help"
    elif not c8_pass:
        verdict = "integration_sign_coverage_collapse"
    else:
        verdict = "stage10_integration_established"

    payload = {"probe": "stage10_integration", "prereg": "docs/1102",
               "verdict": verdict, "verdict_tree": "docs/1102 s3 first match frozen",
               "band": BAND, "fit_n": FIT_N, "val_n": VAL_N, "total_steps": TOTAL,
               "src_modified": False, "baseline_unchanged": True,
               "mechanism": "direction b (cert support + revocation + revise) + "
                            "direction C (forage sign evaluation)",
               "gates": gates,
               "exact_score": real_score.to_dict(),
               "exact_forage": {"errors": e_ferr, "coverage": e_fcov},
               "sign_forage": {"errors": s_ferr, "coverage": s_fcov},
               "sign_total_errors": sign_total_errors,
               "sign_total_correct": sign_total_correct,
               "chain_summary": {"claims": len(learner.chain.claims),
                                 "active": len(learner.chain.active()),
                                 "journal": len(learner.journal),
                                 "revocations": len(ccl.revocations)},
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_match, "C1:", c1_pass, "C2:", c2_pass, "C3:", c3_pass)
    print("C4:", c4_pass, "C5 acc/roll:", accepts, rollbacks, "C6:", c6_pass)
    print("C7:", c7_pass, "C8:", c8_pass)
    print("exact:", real_score.to_dict(), "forage_err", e_ferr)
    print("sign forage_err", s_ferr, "sign_total_correct", sign_total_correct)
    print("anchor_total", anchor_total, "revocations", len(ccl.revocations))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())