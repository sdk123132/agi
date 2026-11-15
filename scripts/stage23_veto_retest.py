"""docs/1209: Stage23 three-arm veto retest (open-IN survival effect).

Mechanically reuses the BB night-build device (inbox/glm_bb_veto_demo_20261114.py):
BaseAgent (no chain/no veto) + VetoAgent (freeze/freeze_d2/chain_rest/chain),
Stage16 dual-feed wiring + W5 runtime predicate injection (src/ untouched) +
G0 prefix-consistency gate + zero-drift self-check + paired readouts.

Changes vs BB demo: new independent bands 2258000/2258100 (grep-verified free),
primary endpoint sparse_8 single family, frozen verdict tree (V1/V2/V3/V4) with
paired bootstrap CI, affinity 0xFFFF (front 16 cores, NOT the demo's back-16).

Run: .venv/Scripts/python.exe scripts/stage23_veto_retest.py --band 2258000
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import copy
import io
import json
import math
import random
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import Action, ActionType, ViabilityEnv  # noqa: E402
from viability_agi.chain import ChainLearner  # noqa: E402
from viability_agi.chain import predicates as P  # noqa: E402
from viability_agi.chain.types import Anchor, Claim, Effect, Transition  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
V015 = D.V015
TTL = 3
TOL = 1e-9
REVISE_EVERY = 10
N_SEED = 40
PRIMARY = "sparse_8"

# ---- W5 runtime predicate injection (src/ untouched) -----------------------
_CERT_CTX: dict[int, str] = {}

def set_cert(obs, want):
    if want is None:
        _CERT_CTX.pop(obs.step, None)
    else:
        _CERT_CTX[obs.step] = want

def clear_cert():
    _CERT_CTX.clear()

def _mk_cert_pred(want):
    def test(obs):
        return _CERT_CTX.get(obs.step, "amb") == want
    return test

P.REGISTRY["认证IN"] = _mk_cert_pred("in")
P.REGISTRY["认证OUT"] = _mk_cert_pred("out")
if ("认证IN", "认证OUT") not in P.EXCLUSIVE:
    P.EXCLUSIVE = P.EXCLUSIVE + (("认证IN", "认证OUT"),)
P.ENTAILS["认证IN"] = ("有粮可见",)
P.ENTAILS["认证OUT"] = ("有粮可见",)
VOCAB_CERT = tuple(sorted(set(P.VOCABULARIES["full"]) | {"认证IN", "认证OUT"}))


class BaseAgent(CertTTLAgent):
    name = "bb_base"
    def __init__(self, config, **kw):
        self.steps_log = []
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
    def reset(self):
        super().reset()
        self.steps_log = []


class VetoAgent(CertTTLAgent):
    name = "bb_veto"
    def __init__(self, config, veto_mode="chain", **kw):
        self.veto_mode = veto_mode
        self.learner = None
        self._prev_obs = None
        self._count = 0
        self._pending_probe = None
        self.steps_log = []
        self.veto_events = []
        self.n_error_veto = 0
        self.n_veto = 0
        self.n_forage_considered = 0
        self.cert_atoms_used = {"认证IN": 0, "认证OUT": 0}
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)

    def _frozen_edge(self):
        if self.veto_mode == "freeze":
            return Claim(id="F01", when=("粮远于1",), do=ActionType.FORAGE,
                         then=Effect(-1.0, -1.0, 0.0, 0.0),
                         origin="frozen:负条件边机制演示(W5形状)")
        if self.veto_mode == "freeze_d2":
            return Claim(id="F01", when=("粮远于2",), do=ActionType.FORAGE,
                         then=Effect(-1.0, -1.0, 0.0, 0.0),
                         origin="frozen:负条件边余量版(粮远于2)")
        return None

    def reset(self):
        super().reset()
        self.learner = ChainLearner(vocabulary=VOCAB_CERT)
        frozen = self._frozen_edge()
        if frozen is not None:
            self.learner.chain.add(frozen)
        self._prev_obs = None
        self._count = 0
        self._pending_probe = None
        self.steps_log = []
        self.veto_events = []
        self.n_error_veto = 0
        self.n_veto = 0
        self.n_forage_considered = 0
        clear_cert()

    def _cert_claim_now(self, obs, planned):
        p = tuple(obs.position)
        if planned is not None:
            eid, claim = planned["eid"], planned["claim"]
        else:
            vis = list(obs.visible_resources)
            if not vis:
                return None
            near = min(vis, key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
            eid, claim = near.entity_id, self._claim(near.entity_id, p)
        return claim

    def act(self, obs):
        n0 = len(self.cert_claims)
        action = super().act(obs)
        planned = self.cert_claims[-1] if len(self.cert_claims) > n0 else None
        claim = self._cert_claim_now(obs, planned)
        set_cert(obs, None if claim is None else ("in" if claim == "in" else "out"))
        if claim == "in":
            self.cert_atoms_used["认证IN"] += 1
        elif claim is not None:
            self.cert_atoms_used["认证OUT"] += 1
        self._prev_obs = obs
        if action.kind == ActionType.FORAGE:
            self.n_forage_considered += 1
            pred = self.learner.chain.predict(obs, ActionType.FORAGE)
            if pred is not None and pred.effect.energy_hi <= TOL:
                ev = {"step": obs.step, "claim": claim,
                      "when": list(self.learner.chain.claims[pred.claim_id].when),
                      "edge_id": pred.claim_id,
                      "pred_hi": round(pred.effect.energy_hi, 6),
                      "pre_energy": round(obs.energy, 6),
                      "replacement": None, "probe_gain": None}
                rep = Action.rest() if self.veto_mode == "chain_rest" else self._replace_move_food(obs)
                ev["replacement"] = rep.kind.value
                self.n_veto += 1
                self.veto_events.append(ev)
                return rep
        return action

    def _replace_move_food(self, obs):
        vis = list(obs.visible_resources)
        if not vis:
            return Action.rest()
        p = tuple(obs.position)
        near = min(vis, key=lambda e: math.hypot(e.x - p[0], e.y - p[1]))
        return self._move_toward(p, near.x, near.y)

    def _feed(self, pre, action, post, info, tag, step):
        anchor = Anchor(tag, step, f"{tag}{step:06d}")
        trans = Transition(pre, action, post, dict(info), anchor)
        self.learner.observe_fit(trans)
        self.learner.observe_validation(trans)
        self._count += 1
        if self._count % REVISE_EVERY == 0:
            self.learner.revise()

    def stage_probe(self, env, obs, step):
        is_veto_step = bool(self.veto_events and self.veto_events[-1]["step"] == obs.step
                            and self.veto_events[-1]["probe_gain"] is None)
        if self.veto_mode in ("freeze", "freeze_d2"):
            if not is_veto_step:
                return
            clone = copy.deepcopy(env)
            sr = clone.step(Action.forage())
            gain = float(sr.info.get("energy_gained", 0.0) or 0.0)
            self.veto_events[-1]["probe_gain"] = round(gain, 6)
            if gain > TOL:
                self.n_error_veto += 1
            return
        clone = copy.deepcopy(env)
        sr = clone.step(Action.forage())
        gain = float(sr.info.get("energy_gained", 0.0) or 0.0)
        if is_veto_step:
            self.veto_events[-1]["probe_gain"] = round(gain, 6)
            if gain > TOL:
                self.n_error_veto += 1
        self._pending_probe = (obs, sr.observation, sr.info, step)

    def flush_probe(self):
        if self._pending_probe is not None:
            pre, post, info, step = self._pending_probe
            self._feed(pre, Action.forage(), post, info, "off", step)
            self._pending_probe = None

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if self._prev_obs is None or self.veto_mode in ("freeze", "freeze_d2"):
            return
        self._feed(self._prev_obs, action, obs, info, "on", obs.step)
        self.flush_probe()


def run_life(arm, fam, seed, band):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, band, D.PHASE_STRIDE))
    env = ViabilityEnv(cfg0)
    agent = BaseAgent(cfg0, **V015) if arm == "base" else VetoAgent(cfg0, veto_mode=arm, **V015)
    agent.reset()
    obs = env.reset()
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, band, D.PHASE_STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        if arm != "base":
            agent.stage_probe(env, obs, step + 1)
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if arm != "base":
            rec = agent.steps_log[-1] if agent.steps_log and agent.steps_log[-1]["step"] == obs.step - 1 else None
            if rec is None:
                rec = {"step": obs.step - 1, "act": a.kind.value, "e1": None, "x": None, "y": None}
                agent.steps_log.append(rec)
            rec["e1"] = round(obs.energy, 6)
            rec["x"] = round(obs.position[0], 6)
            rec["y"] = round(obs.position[1], 6)
        else:
            agent.steps_log.append({"step": obs.step - 1, "act": a.kind.value,
                                    "e1": round(obs.energy, 6),
                                    "x": round(obs.position[0], 6),
                                    "y": round(obs.position[1], 6)})
        if sr.done:
            break
    if arm != "base" and agent.veto_mode not in ("freeze", "freeze_d2"):
        agent.flush_probe()
        agent.learner.revise()
    alive = int(steps >= TOTAL and obs.alive)
    out = {"arm": arm, "family": fam, "seed": seed, "band": band,
           "alive": alive, "steps": steps,
           "energy_end": round(obs.energy, 6), "integrity_end": round(obs.integrity, 6),
           "steps_log": agent.steps_log}
    if arm != "base":
        out["n_veto"] = agent.n_veto
        out["n_error_veto"] = agent.n_error_veto
        out["veto_events"] = agent.veto_events
        edges = []
        for c in agent.learner.chain.claims.values():
            if c.do != ActionType.FORAGE:
                continue
            edges.append({"id": c.id, "when": list(c.when),
                          "lo": round(c.then.energy_lo, 3), "hi": round(c.then.energy_hi, 3),
                          "active": c.active, "support": len(c.support),
                          "refutations": len(c.refutations), "origin": c.origin})
        out["edges"] = edges
        out["neg_cond_edges_live"] = [e for e in edges if e["active"] and e["hi"] <= TOL and e["when"]]
        out["neg_root_edges_live"] = [e for e in edges if e["active"] and e["hi"] <= TOL and not e["when"]]
        out["journal_accepts"] = sum(1 for j in agent.learner.journal if j["kind"] == "accept")
        out["journal_rollbacks"] = sum(1 for j in agent.learner.journal if j["kind"] == "rollback")
        if arm in ("chain", "chain_rest"):
            out["cert_atoms_used"] = dict(agent.cert_atoms_used)
    return out


def boot_ci_paired(deltas, n_boot=2000, seed=1209):
    if not deltas:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(deltas)
    means = sorted(sum(deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def verdict_band(d_alive, ci, flips, a_neg_ok, a_feed_ok):
    if not (a_neg_ok and a_feed_ok):
        return "V4_floor_device_defect"
    lo, hi = ci
    if d_alive >= 4 and lo > 0 and flips >= 3:
        return "V1_open_IN_survival_gain"
    if d_alive <= -4 and hi < 0:
        return "V2_open_IN_harmful"
    return "V3_no_difference_indeterminate"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    band = args.band
    t0 = time.time()
    arms = ("freeze", "freeze_d2", "chain_rest", "chain")

    base = {}
    for fam in FAMS:
        for seed in range(N_SEED):
            base[(fam, seed)] = run_life("base", fam, seed, band)
    vet = {a: {} for a in arms}
    for arm in arms:
        for fam in FAMS:
            for seed in range(N_SEED):
                vet[arm][(fam, seed)] = run_life(arm, fam, seed, band)
        print(f"arm {arm}: done", flush=True)

    # G0 prefix gate
    g0_bad = []
    for arm in arms:
        for key, b in base.items():
            v = vet[arm][key]
            bl, vl = b["steps_log"], v["steps_log"]
            kk = 0
            fv = v["veto_events"][0]["step"] if v["veto_events"] else None
            while kk < min(len(bl), len(vl)):
                if bl[kk] != vl[kk]:
                    break
                kk += 1
            if fv is not None:
                if kk != fv:
                    g0_bad.append({"arm": arm, "key": list(key), "prefix": kk, "first_veto": fv})
            elif kk != min(len(bl), len(vl)) and v["steps"] != b["steps"]:
                g0_bad.append({"arm": arm, "key": list(key), "prefix": kk, "first_veto": None})

    # zero drift
    zbad = []
    for arm in ("chain", "freeze", "freeze_d2"):
        for fam, seed in ((FAMS[0], 0), (FAMS[1], 5)):
            r1 = run_life(arm, fam, seed, band)
            r2 = run_life(arm, fam, seed, band)
            if json.dumps(r1, sort_keys=True) != json.dumps(r2, sort_keys=True):
                zbad.append({"arm": arm, "family": fam, "seed": seed})

    # paired readouts per family per arm
    paired = {}
    for arm in arms:
        for fam in FAMS:
            deltas = []
            d_alive = flips = veto_total = error_total = 0
            for seed in range(N_SEED):
                b = base[(fam, seed)]; v = vet[arm][(fam, seed)]
                deltas.append(v["alive"] - b["alive"])
                d_alive += v["alive"] - b["alive"]
                flips += (1 if v["alive"] and not b["alive"] else 0)
                veto_total += len(v["veto_events"])
                error_total += v["n_error_veto"]
            ci = boot_ci_paired(deltas)
            paired[f"{arm}|{fam}"] = {
                "d_alive": d_alive, "flips": flips, "ci": [round(ci[0], 4), round(ci[1], 4)],
                "veto_total": veto_total, "error_veto_total": error_total,
                "veto_error_rate": round(error_total / veto_total, 4) if veto_total else None,
                "steps_delta_mean": round(sum(vet[arm][(fam, s)]["steps"] - base[(fam, s)]["steps"]
                                              for s in range(N_SEED)) / N_SEED, 4),
            }

    # device self-checks (chain arm, primary family)
    chain_neg = sum(len(vet["chain"][(PRIMARY, s)]["neg_cond_edges_live"]) +
                    len(vet["chain"][(PRIMARY, s)]["neg_root_edges_live"]) for s in range(N_SEED))
    chain_feed = sum(vet["chain"][(PRIMARY, s)]["journal_accepts"] +
                     vet["chain"][(PRIMARY, s)]["journal_rollbacks"] for s in range(N_SEED))
    a_neg_ok = chain_neg > 0
    a_feed_ok = chain_feed > 0

    # verdict tree on primary family for chain & chain_rest
    verdicts = {}
    for arm in ("chain", "chain_rest"):
        p = paired[f"{arm}|{PRIMARY}"]
        verdicts[arm] = verdict_band(p["d_alive"], p["ci"], p["flips"], a_neg_ok, a_feed_ok)

    payload = {
        "band": band, "primary_family": PRIMARY, "n_seed": N_SEED,
        "g0_prefix": {"pass": not g0_bad, "bad": g0_bad[:10], "n_checked": len(arms) * len(base)},
        "zero_drift": {"pass": not zbad, "bad": zbad},
        "device_selfcheck": {"chain_neg_edges_primary": chain_neg, "chain_feed_primary": chain_feed,
                             "A_neg_ok": a_neg_ok, "A_feed_ok": a_feed_ok},
        "paired": paired, "verdicts_primary": verdicts,
        "elapsed_s": round(time.time() - t0, 1),
    }
    dst = ROOT / f"results/stage23_veto_retest_{band}_20261114.json"
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"band={band} G0={'PASS' if not g0_bad else 'FAIL'} zero_drift={'PASS' if not zbad else 'FAIL'}")
    print(f"  A_neg_ok={a_neg_ok}(neg={chain_neg}) A_feed_ok={a_feed_ok}(feed={chain_feed})")
    for arm in ("chain", "chain_rest"):
        p = paired[f"{arm}|{PRIMARY}"]
        print(f"  {arm}|{PRIMARY}: d_alive={p['d_alive']} flips={p['flips']} CI={p['ci']} "
              f"err_rate={p['veto_error_rate']} -> {verdicts[arm]}")
    print(f"elapsed {payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())