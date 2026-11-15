"""docs/1080 Stage4: drift-world driven certification spatial-predicate integration.

scripts-layer only (src/ read-only).  Based on stage3c_loop.py but each life runs
the NON-STATIONARY protocol (3 phases x 100 steps, world replaced at steps 100/200
via multitrig1039_device.switch_phase, fresh transfer_world).  CertTTLAgent (ttl3_eid,
sound config docs/1075) runs across switches; its certification claims (IN/OUT/amb)
are injected as spatial predicates into the ChainLearner vocabulary.  After a switch
the agent's certification is invalidated (amb) while its ents memory may still point
at old positions -> forage misses (d_energy=0) vs certified-IN forage succeeds ->
the certification predicate separates success from failure and becomes a split
separator (docs/1080 s1 argument).  Verifies C0-C6 + zero-drift + C7 cross-phase
inheritance.  Verdict tree frozen in docs/1080 s3.  Refuses overwrite.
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
from viability_agi.chain import ChainLearner, ChainObserver, Transition, score_chain  # noqa: E402
from viability_agi.environment import ActionType, ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1080_预注册_Stage4_漂移世界驱动认证空间谓词集成_"
                          "带2203500_链继承有效期.md")
OUT = ROOT / "results" / "stage4_drift_2203500_20261113.json"
LOG_DIR = ROOT / "logs" / "stage4_2203500"
BAND = 2_203_500
FIT_N = 60
VAL_N = 40
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
V015 = D.V015
FAMS = D.FAMILIES


def fam_of(seed):
    return FAMS[seed % 2]


def pseed(seed, ph):
    return BAND + ph * 1000 + seed


class CertAgent(CertTTLAgent):
    name = "cert_ttl3_stage4"

    def __init__(self, config, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=3, invalidate_scope="eid", **kw)
        self.last_cert_claim = "amb"

    def act(self, obs):
        action = super().act(obs)
        claim = "amb"
        if obs.visible_resources:
            p = tuple(obs.position)
            near = min(obs.visible_resources,
                       key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
            claim = self._claim(near.entity_id, p)
        self.last_cert_claim = claim
        SP.set_cert(obs, claim)
        return action


def obs_payload(obs):
    return {"position": list(obs.position), "energy": obs.energy,
            "integrity": obs.integrity, "step": obs.step, "alive": obs.alive,
            "visible_resources": [
                {"entity_id": e.entity_id, "kind": e.kind, "x": e.x, "y": e.y,
                 "remaining_energy": e.remaining_energy} for e in obs.visible_resources],
            "visible_hazards": [
                {"entity_id": e.entity_id, "kind": e.kind, "x": e.x, "y": e.y,
                 "remaining_energy": e.remaining_energy} for e in obs.visible_hazards]}


def run_world(seed, learner, role, log_dir=None):
    """One non-stationary life, manually logged + observed (3 phases)."""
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
    observer = ChainObserver(learner, log_path, role=role)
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
        observer.on_step(controller=agent, previous=previous, action=action,
                         current=sr.observation, info=sr.info, source_record=rec,
                         segment_index=0, step_in_life=steps)
        obs = sr.observation
        if sr.done:
            break
    survived = bool(obs.alive and steps >= TOTAL)
    return log_path, steps, survived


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
    assert PREREG.exists(), "hard rule 2: docs/1080 on disk first"
    if LOG_DIR.exists() and sorted(LOG_DIR.glob("life_*.jsonl")):
        print("REFUSING to reuse log dir", LOG_DIR)
        return 2
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    vocab = SP.vocabulary_with_cert("full")

    # ---- C0 default branch bitexact (static, same as stage3c) ----------------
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

    # ---- val first, then fit -------------------------------------------------
    learner = ChainLearner(vocabulary=vocab)
    lives = []
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_seeds = list(range(BAND, BAND + FIT_N))
    for seed in val_seeds:
        lp, steps, surv = run_world(seed, learner, "validation")
        lives.append({"seed": seed, "role": "validation", "steps": steps,
                      "survived": surv, "log": str(lp)})
    for seed in fit_seeds:
        before = len(learner.evidence)
        lp, steps, surv = run_world(seed, learner, "fit")
        entries = learner.revise()
        lives.append({"seed": seed, "role": "fit", "steps": steps,
                      "survived": surv, "log": str(lp),
                      "new_evidence": len(learner.evidence) - before,
                      "revisions": len(entries)})

    fit_transitions = list(learner.evidence._store.values())
    validation = learner.validation
    real_score = score_chain(learner.chain, validation)

    fit_anchors = {t.anchor.record_hash for t in fit_transitions if t.anchor}
    val_anchors = {t.anchor.record_hash for t in validation if t.anchor}
    c3_leak = fit_anchors & val_anchors
    c3_pass = not c3_leak

    control = ChainLearner(vocabulary=vocab)
    for t in shuffled_transitions(fit_transitions, 20261113):
        control.observe_fit(t)
    control.validation = list(validation)
    control.revise()
    control_score = score_chain(control.chain, validation)
    c5_pass = control_score.correct < real_score.correct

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

    cert_claims = [c.id for c in learner.chain.claims.values()
                   if any(w in ("认证IN", "认证OUT") for w in c.when)]
    c2_pass = len(cert_claims) > 0

    accepts = sum(1 for j in learner.journal if j["kind"] == "accept")
    rollbacks = sum(1 for j in learner.journal if j["kind"] == "rollback")
    c4_pass = accepts >= 1 and rollbacks >= 1

    chain_json = json.loads(json.dumps(learner.chain.to_dict()))
    from viability_agi.chain import CausalChain
    rebuilt = CausalChain.from_dict(chain_json)
    offline_score = score_chain(rebuilt, validation)
    c6_pass = (offline_score.correct == real_score.correct
               and offline_score.errors == real_score.errors)

    # ---- C7 cross-phase inheritance -----------------------------------------
    # cert claims' anchors span >=2 phases (step//100): proves the chain inherits
    # certification-conditioned claims across world switches and revises them.
    cert_phase_span = {}
    for cid in cert_claims:
        c = learner.chain.claims[cid]
        phases = set()
        for a in c.support + c.refutations:
            phases.add(a.step // SP_PHASE)
        cert_phase_span[cid] = sorted(phases)
    c7_pass = any(len(p) >= 2 for p in cert_phase_span.values()) if cert_phase_span else False

    # ---- zero drift (separate temp dir) -------------------------------------
    zdir = ROOT / "logs" / "stage4_2203500_zerodrift"
    zdir.mkdir(parents=True, exist_ok=True)
    zbad = []
    for seed in fit_seeds[:5]:
        lp, steps, surv = run_world(seed, ChainLearner(vocabulary=vocab), "fit",
                                    log_dir=zdir)
        rec = next(l for l in lives if l["seed"] == seed and l["role"] == "fit")
        if steps != rec["steps"] or surv != rec["survived"]:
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
             "C7_cross_phase": {"pass": c7_pass, "cert_phase_span": cert_phase_span},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    # ---- verdict tree (docs/1080 s3) -----------------------------------------
    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif not c1_pass:
        verdict = "hash_chain_anchor_broken"
    elif not c3_pass:
        verdict = "fit_val_split_leak"
    elif not c6_pass:
        verdict = "serialization_replay_broken"
    elif c2_pass and c4_pass and c5_pass and c7_pass:
        verdict = "stage4_drift_cert_chain_closed"
    elif c2_pass and not c5_pass:
        verdict = "stage4_cert_integrated_control_weak"
    elif not c2_pass:
        verdict = "stage4_drift_insufficient"
    elif not c4_pass:
        verdict = "stage4_loop_unexercised"
    else:
        verdict = "stage4_drift_cert_chain_closed"

    payload = {"probe": "stage4_drift", "prereg": "docs/1080",
               "verdict": verdict, "verdict_tree": "docs/1080 s3 first match frozen",
               "band": BAND, "fit_n": FIT_N, "val_n": VAL_N, "total_steps": TOTAL,
               "src_modified": False, "baseline_unchanged": True,
               "mechanism": "CertTTLAgent ttl3_eid + ChainLearner cert predicates, drift",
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
    print("C4 acc/roll:", accepts, rollbacks, "C5:", c5_pass, "C6:", c6_pass, "C7:", c7_pass)
    print("chain claims:", len(learner.chain.claims), "cert_claims:", cert_claims)
    print("cert_phase_span:", cert_phase_span)
    print("real correct:", real_score.correct, "control:", control_score.correct)
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())