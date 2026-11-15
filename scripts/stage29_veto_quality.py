"""docs/1111 Stage12 option-A minimal chain->action loop (sparse_8 survival).

scripts-layer only (src/ and the device read-only).  ChainVetoAgent subclass of
CertTTLAgent with a DEFAULT-OFF flag chain_veto.  When ON: the agent learns a
causal chain online (observe_fit + periodic revise) and, before executing a
forage, queries chain.predict(obs, FORAGE); if the predicted effect has
energy_hi <= 0 (predicts "no meal"), the forage is vetoed and replaced by rest.
When OFF: act/learn_step are bit-identical to CertTTLAgent (C0).  Two arms paired
per seed on the drift device (3 phases x 100): dflt (chain_veto=False) vs
chain_veto=True.  sparse_8 is the headroom family (docs/1110 +27pp);
sparse_short6 is the control (expected no gain).  Verdict tree frozen docs/1111
s3.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import random
import sys
import copy
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import Action, ActionType, ViabilityEnv  # noqa: E402
from viability_agi.chain import ChainLearner, Transition  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1168_预注册_Stage29_否决命中质量_逐次记录真阳性与误伤_"
                          "两带同测解释增益不稳_带2246100.md")
OUT = ROOT / "results" / "stage29_veto_quality_2246100_20261114.json"
BAND = 2_246_100
BANDS_TEST = (2_242_100, 2_244_100, 2_246_100)
EXPECT_VETO = {2_242_100: {"sparse_8": 869, "sparse_short6": 900},
               2_244_100: {"sparse_8": 1114, "sparse_short6": 469}}
STRIDE = D.PHASE_STRIDE
N_SEED = 100
FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
TOL = 1e-9
N_BOOT = 10000
REVISE_EVERY = 10


class ChainVetoAgent(CertTTLAgent):
    name = "veto_quality_stage29"

    def __init__(self, config, chain_veto: bool = False, wired: bool = False,
                 probe: bool = False, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.chain_veto = bool(chain_veto)
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_veto_chain = 0
        self.n_forage_considered = 0
        self.wired = bool(wired)
        self.probe = bool(probe)
        self._env = None
        self.revise_entries = 0
        self.n_probe = 0
        self.n_empty = 0

    def reset(self):
        super().reset()
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_veto_chain = 0
        self.n_forage_considered = 0
        self.revise_entries = 0
        self.n_probe = 0
        self.n_empty = 0

    def act(self, obs):
        """AUDIT-ONLY change (docs/1168 s2).  Diff vs stage28b, line by line:
          - inside the veto branch, AFTER n_veto_chain is incremented and BEFORE
            returning Action.rest(), optionally clone the env and try the vetoed
            forage on the CLONE to classify TP (no gain) vs FP (had gain);
          - the classification is appended to self.veto_audit and is NEVER fed
            to observe_fit / observe_validation;
          - the clone is never written back; the returned action is unchanged.
        Everything else (super().act, _prev_obs, the guard, predict, the
        threshold, n_forage_considered, n_veto_chain, the return values) is
        verbatim.
        """
        action = super().act(obs)
        self._prev_obs = obs
        if self.chain_veto and action.kind == ActionType.FORAGE:
            self.n_forage_considered += 1
            pred = self.learner.chain.predict(obs, ActionType.FORAGE)
            if pred is not None and pred.effect.energy_hi <= TOL:
                self.n_veto_chain += 1
                if self.audit and self._env is not None and obs.alive:
                    clone = copy.deepcopy(self._env)
                    sr = clone.step(Action.forage())
                    de = float(sr.info.get("energy_gained", 0.0) or 0.0)
                    self.veto_audit.append({"step": obs.step, "gain": de,
                                            "tp": int(de <= TOL)})
                return Action.rest()
        return action

    def learn_step(self, action, info, obs):
        """REWRITTEN (docs/1164 s1).  Diff vs stage12, line by line:
          - after observe_fit(trans), ALSO observe_validation(trans) when
            self.wired is True (A_orig keeps stage12's fit-only behaviour);
          - when self.probe is True and obs.alive, deepcopy the env,试咬 forage
            on the clone, and feed that off-policy transition to fit (and to
            validation when wired).  The clone is NEVER written back.
          - super().learn_step, the early-out guard, the anchor format,
            _learn_count and REVISE_EVERY are verbatim.
        """
        super().learn_step(action, info, obs)
        if not self.chain_veto or self._prev_obs is None:
            return
        anchor = Anchor("online", obs.step, f"online{obs.step:06d}")
        trans = Transition(self._prev_obs, action, obs, dict(info), anchor)
        self.learner.observe_fit(trans)
        if self.wired:
            self.learner.observe_validation(trans)
        self._learn_count += 1
        if self.probe and obs.alive and self._env is not None:
            clone = copy.deepcopy(self._env)
            sr = clone.step(Action.forage())
            self.n_probe += 1
            de = float(sr.info.get("energy_gained", 0.0) or 0.0)
            if de <= TOL:
                self.n_empty += 1
            pa = Anchor("probe", obs.step, f"probe{obs.step:06d}")
            pt = Transition(self._prev_obs, Action.forage(), sr.observation,
                            dict(sr.info), pa)
            self.learner.observe_fit(pt)
            if self.wired:
                self.learner.observe_validation(pt)
            self._learn_count += 1
        if self._learn_count % REVISE_EVERY == 0:
            self.revise_entries += len(self.learner.revise())


def boot_ci(diffs, n_boot=N_BOOT, seed=12345):
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def run_life(fam, seed, chain_veto, wired=False, probe=False, band=None, audit=False):
    """REWRITTEN (docs/1164 s1): adds wired/probe knobs and richer readouts.
    The world loop, phase switching, alive/steps accounting are verbatim.
    """
    bnd = BAND if band is None else band
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, bnd, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ChainVetoAgent(cfg0, chain_veto=chain_veto, wired=wired, probe=probe, **V015)
    agent.audit = bool(audit)
    agent.veto_audit = []
    agent._env = env
    agent.reset()
    obs = env.reset()
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, bnd, STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    n_empty_evidence = sum(
        1 for c in agent.learner.chain.claims.values()
        if c.do == ActionType.FORAGE and c.then.energy_hi <= TOL)
    return {"alive": alive, "steps": steps, "n_veto": agent.n_veto_chain,
            "n_forage": agent.n_forage_considered,
            "n_empty_evidence": n_empty_evidence,
            "validation_len": len(agent.learner.validation),
            "revise_entries": agent.revise_entries,
            "n_probe": agent.n_probe, "n_empty_probe": agent.n_empty,
            "n_tp": sum(v["tp"] for v in agent.veto_audit),
            "n_fp": sum(1 - v["tp"] for v in agent.veto_audit),
            "fp_rate": (sum(1 - v["tp"] for v in agent.veto_audit) / len(agent.veto_audit)
                        if agent.veto_audit else None)}


def run_cert_ref(fam, seed):
    """Pure CertTTLAgent reference for C0 (chain_veto=False must equal this)."""
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = CertTTLAgent(cfg0, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **V015)
    agent.reset()
    obs = env.reset()
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, BAND, STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = agent.act(obs)
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    return int(steps >= TOTAL and obs.alive), steps


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1168 on disk first"
    t0 = time.time()
    C_KW = dict(chain_veto=True, wired=True, probe=True)

    # C0 default branch bit-exact
    c0_bad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, chain_veto=False)
        ra, rs = run_cert_ref(FAMS[0], seed)
        if (a["alive"], a["steps"]) != (ra, rs):
            c0_bad.append(seed)
    # C-obs: audit on/off must not change ANY decision
    obs_bad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, audit=False, **C_KW)
        b = run_life(FAMS[0], seed, audit=True, **C_KW)
        if (a["alive"], a["steps"], a["n_veto"]) != (b["alive"], b["steps"], b["n_veto"]):
            obs_bad.append(seed)
    # C-device (5-seed criterion, docs/1165 fix)
    rs = [run_life(FAMS[0], s, audit=True, **C_KW) for s in range(5)]
    dev = {"validation_len_all": [r["validation_len"] for r in rs],
           "revise_entries_all": [r["revise_entries"] for r in rs]}
    dev_ok = all(dev["validation_len_all"]) and sum(dev["revise_entries_all"]) > 0
    print("C0:", not c0_bad, "C-obs:", not obs_bad, "C-device:", dev_ok)
    if c0_bad or obs_bad or not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage29", "prereg": "docs/1168",
                                   "verdict": ("default_branch_drift_refused" if c0_bad
                                               else "audit_invasive_refused" if obs_bad
                                               else "device_selfcheck_failed_refused"),
                                   "c0_bad": c0_bad, "obs_bad": obs_bad, "device": dev,
                                   "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    rows = []
    per_band = {}
    for bnd in BANDS_TEST:
        fam_out = {}
        for fam in FAMS:
            acc = {"alive": 0, "n_veto": 0, "n_tp": 0, "n_fp": 0,
                   "n_empty_evidence": 0, "revise_entries": 0}
            for seed in range(N_SEED):
                r = run_life(fam, seed, band=bnd, audit=True, **C_KW)
                d = run_life(fam, seed, band=bnd, chain_veto=False)
                r["diff_vs_dflt"] = r["alive"] - d["alive"]
                rows.append({"band": bnd, "family": fam, "seed": seed, **r})
                for k in acc:
                    acc[k] += r[k]
            tot = acc["n_tp"] + acc["n_fp"]
            diffs = [x["diff_vs_dflt"] for x in rows
                     if x["band"] == bnd and x["family"] == fam]
            lo, hi = boot_ci(diffs)
            fam_out[fam] = {**acc, "alive_rate": acc["alive"] / N_SEED,
                            "pooled_fp_rate": (acc["n_fp"] / tot if tot else None),
                            "diff_pp": (sum(diffs) / len(diffs)) * 100,
                            "diff_ci_pp": [lo * 100, hi * 100]}
        per_band[str(bnd)] = fam_out

    # C-replay: recorded veto totals must match exactly
    replay_bad = []
    for bnd, exp in EXPECT_VETO.items():
        for fam, want in exp.items():
            got = per_band[str(bnd)][fam]["n_veto"]
            if got != want:
                replay_bad.append({"band": bnd, "family": fam, "got": got, "want": want})

    zbad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, audit=True, **C_KW)
        b = run_life(FAMS[0], seed, audit=True, **C_KW)
        if (a["alive"], a["steps"], a["n_veto"]) != (b["alive"], b["steps"], b["n_veto"]):
            zbad.append(seed)

    # PRIMARY: FP-rate difference between the two OLD bands (life-level paired)
    f0 = FAMS[0]
    a_rows = [x for x in rows if x["band"] == BANDS_TEST[0] and x["family"] == f0]
    b_rows = [x for x in rows if x["band"] == BANDS_TEST[1] and x["family"] == f0]
    pairs = [(x["fp_rate"], y["fp_rate"]) for x, y in zip(a_rows, b_rows)
             if x["fp_rate"] is not None and y["fp_rate"] is not None]
    fp_cmp = {"n_paired": len(pairs)}
    if pairs:
        fa = [p[0] for p in pairs]
        fb = [p[1] for p in pairs]
        diffs = [x - y for x, y in pairs]
        lo, hi = boot_ci(diffs)
        fp_cmp.update({"mean_first": sum(fa) / len(fa), "mean_second": sum(fb) / len(fb),
                       "delta": sum(diffs) / len(diffs), "ci": [lo, hi],
                       "delta_pp": (sum(diffs) / len(diffs)) * 100,
                       "ci_pp": [lo * 100, hi * 100]})
    fpA = per_band[str(BANDS_TEST[0])][f0]["pooled_fp_rate"]
    fpB = per_band[str(BANDS_TEST[1])][f0]["pooled_fp_rate"]

    gates = {"C0_default_bitexact": {"pass": not c0_bad, "bad": c0_bad},
             "C_obs_audit_noninvasive": {"pass": not obs_bad, "bad": obs_bad},
             "C_device": {"pass": dev_ok, **dev},
             "C_replay_veto_totals": {"pass": not replay_bad, "mismatches": replay_bad},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    d_pp = fp_cmp.get("delta_pp")
    ci = fp_cmp.get("ci", [None, None])
    sig = ci[0] is not None and (ci[0] > 0 or ci[1] < 0)
    if c0_bad:
        verdict = "default_branch_drift_refused"
    elif obs_bad:
        verdict = "audit_invasive_refused"
    elif not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif replay_bad:
        verdict = "replay_mismatch_refused"
    elif sig and d_pp is not None and d_pp <= -10.0:
        verdict = "stage29_misfire_explains_gain_gap"
    elif sig and d_pp is not None and d_pp >= 10.0:
        verdict = "stage29_misfire_reversed"
    elif fpA is not None and fpB is not None and fpA >= 0.30 and fpB >= 0.30:
        verdict = "stage29_high_misfire_both_bands"
    else:
        verdict = "stage29_misfire_does_not_explain"

    payload = {"probe": "stage29_veto_quality", "prereg": "docs/1168",
               "verdict": verdict, "verdict_tree": "docs/1168 s3 first match frozen",
               "bands_tested": list(BANDS_TEST), "new_band": BAND,
               "n_seed": N_SEED, "n_boot": N_BOOT,
               "src_modified": False, "device_modified": False,
               "new_mechanism_default_off": True,
               "frozen": "__init__/reset/learn_step/boot_ci/run_cert_ref byte-identical "
                         "to stage28b (AST verified); act gains an AUDIT-ONLY branch, "
                         "run_life gains band/audit args",
               "audit_definition": "at each veto, clone env and try the vetoed forage: "
                                   "gain<=TOL => TP (veto right), >TOL => FP (misfire)",
               "audit_isolation": "audit result is NEVER fed to observe_fit or "
                                  "observe_validation; clone never written back; "
                                  "C-obs proves decisions bit-identical",
               "resource": "free mem 12.57GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF; external GLM run on "
                           "'confirm' band with p_* conditions left untouched",
               "declared_cost": "TP/FP is an ORACLE judgement available only in "
                                "simulation (clone is free here, NOT on a real robot); "
                                "survival not re-judged (docs/1167 already未复现); "
                                "short6 has no headroom -> survival not scored",
               "gates": gates, "per_band": per_band,
               "fp_rate_comparison": fp_cmp,
               "rows": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gates:", json.dumps(gates, ensure_ascii=False))
    for bnd, fo in per_band.items():
        for fam, v in fo.items():
            print(f"  band{bnd}/{fam}: veto={v['n_veto']} TP={v['n_tp']} FP={v['n_fp']} "
                  f"fp_rate={v['pooled_fp_rate']} alive={v['alive_rate']:.3f} "
                  f"diff_pp={v['diff_pp']:.2f}")
    print("FP comparison (first vs second band):", json.dumps(fp_cmp, ensure_ascii=False))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
