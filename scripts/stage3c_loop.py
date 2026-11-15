"""docs/1078 Stage3c minimal prototype: certification chain -> ChainLearner loop.

scripts-layer only (src/ read-only).  Runs CertTTLAgent (ttl3_eid, the sound config
established in docs/1075) on static make_world lives, feeds each step's transition
(with hash-chain record_hash anchor) into a ChainLearner whose vocabulary includes
the spatial certification predicates 认证IN/认证OUT (stage3c_predicates).  fit worlds
induce, validation worlds judge, revise() accepts/rolls back.  Verifies the four
gaps (docs/1057 s6.2): C1 hash-chain anchors replay, C2 spatial predicate integrated,
C3 fit/val split, C6 serialization rejudge; plus C4 accept+rollback, C5 shuffle
control, C0 default-bitexact, zero-drift.  Verdict tree frozen in docs/1078 s3.
Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import math
import random
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import stage3c_predicates as SP  # noqa: E402
from viability_agi.chain import (  # noqa: E402
    ChainLearner, ChainObserver, Transition, score_chain,
)
from viability_agi.chain import predicates as P  # noqa: E402
from viability_agi.environment import ActionType, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1078_预注册_Stage3c_认证链接回ChainLearner闭环最小原型_"
                          "带2203100_四件验证.md")
OUT = ROOT / "results" / "stage3c_loop_2203100_20261113.json"
LOG_DIR = ROOT / "logs" / "stage3c_2203100"
BAND = 2_203_100
FIT_N = 60
VAL_N = 40
HORIZON = 100
V015 = D.V015


class CertAgent(CertTTLAgent):
    """CertTTLAgent with a name attribute for run_episode logging."""
    name = "cert_ttl3_stage3c"

    def __init__(self, config, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=3, invalidate_scope="eid", **kw)
        self.last_cert_claim = "amb"
        self.last_cert_obs_id = None

    def act(self, obs):
        action = super().act(obs)
        # record the agent's certification claim about the nearest visible resource
        claim = "amb"
        if obs.visible_resources:
            p = tuple(obs.position)
            near = min(obs.visible_resources,
                       key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
            claim = self._claim(near.entity_id, p)
        self.last_cert_claim = claim
        self.last_cert_obs_id = id(obs)
        SP.set_cert(obs, claim)
        return action


class CertObserver:
    """Wrap ChainObserver; inject the agent's certification context per step."""

    def __init__(self, learner, log_path, role):
        self.inner = ChainObserver(learner, log_path, role=role)
        self.role = role

    def on_reset(self, **kw):
        self.inner.on_reset(**kw)

    def on_step(self, *, controller, previous, action, current, info,
                source_record, segment_index=0, step_in_life=0):
        # the agent already set SP.set_cert(previous, claim) in act(); ensure it
        claim = getattr(controller, "last_cert_claim", "amb")
        SP.set_cert(previous, claim)
        self.inner.on_step(controller=controller, previous=previous, action=action,
                           current=current, info=info, source_record=source_record,
                           segment_index=segment_index, step_in_life=step_in_life)


def run_world(seed, learner, role, log_dir=None):
    log_path = (log_dir or LOG_DIR) / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    cfg = make_world(seed)
    agent = CertAgent(cfg, **V015)
    agent.reset()
    observer = CertObserver(learner, log_path, role)
    result = run_episode(ViabilityEnv(cfg), agent, horizon=HORIZON, log=log,
                         transition_observer=observer)
    return log_path, result


def shuffled_transitions(transitions, seed):
    rng = random.Random(seed)
    by_action = {}
    for t in transitions:
        by_action.setdefault(t.action.kind, []).append(t)
    out = []
    for kind in sorted(by_action, key=lambda k: k.value):
        group = by_action[kind]
        deltas = [(t.d_energy, t.d_integrity) for t in group]
        rng.shuffle(deltas)
        for t, (de, di) in zip(group, deltas):
            post = replace(t.pre, energy=max(0.0, t.pre.energy + de),
                           integrity=max(0.0, t.pre.integrity + di))
            out.append(Transition(t.pre, t.action, post, dict(t.info), t.anchor))
    return out


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1078 on disk first"
    if LOG_DIR.exists() and sorted(LOG_DIR.glob("life_*.jsonl")):
        print("REFUSING to reuse log dir", LOG_DIR)
        return 2
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    vocab = SP.vocabulary_with_cert("full")

    # ---- C0 default branch bitexact ------------------------------------------
    c0_bad = []
    for s in range(20):
        cfg = make_world(BAND + s)
        env = ViabilityEnv(cfg)
        off = CertTTLAgent(cfg, certify_constraint=False, **V015)
        off.reset()
        obs = env.reset()
        for step in range(HORIZON):
            if not obs.alive:
                break
            a = off.act(obs)
            sr = env.step(a)
            off.learn_step(a, sr.info, sr.observation)
            obs = sr.observation
            if sr.done:
                break
        ref = D.CuriosityAgent(make_world(BAND + s), **V015)
        ref.reset()
        env2 = ViabilityEnv(make_world(BAND + s))
        obs2 = env2.reset()
        for step in range(HORIZON):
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

    # ---- val first, then fit -------------------------------------------------
    learner = ChainLearner(vocabulary=vocab)
    lives = []
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_seeds = list(range(BAND, BAND + FIT_N))
    for seed in val_seeds:
        lp, res = run_world(seed, learner, "validation")
        lives.append({"seed": seed, "role": "validation", "steps": res.steps,
                      "survived": bool(res.survived), "log": str(lp)})
    for seed in fit_seeds:
        before = len(learner.evidence)
        lp, res = run_world(seed, learner, "fit")
        entries = learner.revise()
        lives.append({"seed": seed, "role": "fit", "steps": res.steps,
                      "survived": bool(res.survived), "log": str(lp),
                      "new_evidence": len(learner.evidence) - before,
                      "revisions": len(entries)})

    fit_transitions = list(learner.evidence._store.values())
    validation = learner.validation
    real_score = score_chain(learner.chain, validation)

    # ---- C3 fit/val split ----------------------------------------------------
    fit_anchors = {t.anchor.record_hash for t in fit_transitions if t.anchor}
    val_anchors = {t.anchor.record_hash for t in validation if t.anchor}
    c3_leak = fit_anchors & val_anchors
    c3_pass = not c3_leak

    # ---- C5 shuffle control --------------------------------------------------
    control = ChainLearner(vocabulary=vocab)
    for t in shuffled_transitions(fit_transitions, 20261113):
        control.observe_fit(t)
    control.validation = list(validation)
    control.revise()
    control_score = score_chain(control.chain, validation)
    c5_pass = control_score.correct < real_score.correct

    # ---- C1 hash-chain anchors ----------------------------------------------
    anchor_total, anchor_bad, replay_bad, verify_bad = 0, [], [], []
    for life in lives:
        path = Path(life["log"])
        log = JsonlEventLog(path)
        if not log.verify():
            verify_bad.append(life["seed"])
        rep = replay(path)
        if not rep["replayed"]:
            replay_bad.append(life["seed"])
        by_step = {r["step"]: r for r in log.read()}
        for claim in learner.chain.claims.values():
            for a in claim.support + claim.refutations:
                if Path(a.log).name != path.name:
                    continue
                anchor_total += 1
                rec = by_step.get(a.step)
                if rec is None or rec["record_hash"] != a.record_hash:
                    anchor_bad.append({"seed": life["seed"], "step": a.step})
    c1_pass = not anchor_bad and not replay_bad and not verify_bad

    # ---- C2 spatial predicate integrated ------------------------------------
    cert_claims = [c.id for c in learner.chain.claims.values()
                   if any(w in ("认证IN", "认证OUT") for w in c.when)]
    c2_pass = len(cert_claims) > 0

    # ---- C4 accept + rollback -----------------------------------------------
    accepts = sum(1 for j in learner.journal if j["kind"] == "accept")
    rollbacks = sum(1 for j in learner.journal if j["kind"] == "rollback")
    c4_pass = accepts >= 1 and rollbacks >= 1

    # ---- C6 serialization rejudge -------------------------------------------
    chain_json = json.loads(json.dumps(learner.chain.to_dict()))
    from viability_agi.chain import CausalChain
    rebuilt = CausalChain.from_dict(chain_json)
    offline_score = score_chain(rebuilt, validation)
    c6_pass = (offline_score.correct == real_score.correct
               and offline_score.errors == real_score.errors)

    # ---- zero drift (rerun into a SEPARATE temp log dir, never LOG_DIR) --------
    zdir = ROOT / "logs" / "stage3c_2203100_zerodrift"
    zdir.mkdir(parents=True, exist_ok=True)
    zbad = []
    for seed in fit_seeds[:5]:
        lp, res = run_world(seed, ChainLearner(vocabulary=vocab), "fit", log_dir=zdir)
        rec = next(l for l in lives if l["seed"] == seed and l["role"] == "fit")
        if res.steps != rec["steps"] or bool(res.survived) != rec["survived"]:
            zbad.append(seed)

    gates = {"C0_default_bitexact": {"pass": c0_match, "bad": c0_bad},
             "C1_hash_chain_anchor": {"pass": c1_pass, "anchor_total": anchor_total,
                                      "anchor_bad": anchor_bad[:5],
                                      "replay_bad": replay_bad[:5],
                                      "verify_bad": verify_bad[:5]},
             "C2_spatial_predicate": {"pass": c2_pass, "cert_claims": cert_claims},
             "C3_fit_val_split": {"pass": c3_pass, "leak": len(c3_leak)},
             "C4_accept_rollback": {"pass": c4_pass, "accepts": accepts,
                                    "rollbacks": rollbacks},
             "C5_shuffle_control": {"pass": c5_pass,
                                    "real_correct": real_score.correct,
                                    "control_correct": control_score.correct},
             "C6_serialization": {"pass": c6_pass,
                                  "online_correct": real_score.correct,
                                  "offline_correct": offline_score.correct},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    # ---- verdict tree (docs/1078 s3) -----------------------------------------
    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not c1_pass:
        verdict = "hash_chain_anchor_broken"
    elif not c3_pass:
        verdict = "fit_val_split_leak"
    elif not c6_pass:
        verdict = "serialization_replay_broken"
    elif not c2_pass:
        verdict = "spatial_predicate_not_integrated"
    elif c4_pass and c5_pass:
        verdict = "stage3c_loop_closed"
    elif not c4_pass:
        verdict = "stage3c_device_ready_loop_unexercised"
    elif not c5_pass:
        verdict = "control_not_discriminative"
    else:
        verdict = "stage3c_loop_closed"

    payload = {"probe": "stage3c_loop", "prereg": "docs/1078",
               "verdict": verdict, "verdict_tree": "docs/1078 s3 first match frozen",
               "band": BAND, "fit_n": FIT_N, "val_n": VAL_N, "horizon": HORIZON,
               "src_modified": False, "baseline_unchanged": True,
               "mechanism": "CertTTLAgent ttl3_eid + ChainLearner cert predicates",
               "gates": gates,
               "chain_summary": {"claims": len(learner.chain.claims),
                                 "active": len(learner.chain.active()),
                                 "journal": len(learner.journal),
                                 "real_score": real_score.to_dict(),
                                 "control_score": control_score.to_dict()},
               "lives": lives, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_match, "C1:", c1_pass, "C2:", c2_pass, "C3:", c3_pass)
    print("C4 accepts/rollbacks:", accepts, rollbacks, "C5:", c5_pass, "C6:", c6_pass)
    print("chain claims:", len(learner.chain.claims), "cert_claims:", cert_claims)
    print("real correct:", real_score.correct, "control correct:", control_score.correct)
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())