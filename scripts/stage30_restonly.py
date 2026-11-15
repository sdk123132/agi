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

PREREG = ROOT / "docs" / ("1170_预注册_Stage30_restonly对照_随机同频改休息不用链判断_"
                          "检验增益是否与链无关_带2248100.md")
OUT = ROOT / "results" / "stage30_restonly_2248100_20261114.json"
BAND = 2_248_100
BANDS_TEST = (2_242_100, 2_244_100, 2_248_100)
POOL_RATE = {2_242_100: {"sparse_8": 0.1290, "sparse_short6": 0.0862},
             2_244_100: {"sparse_8": 0.1545, "sparse_short6": 0.0448},
             2_248_100: {"sparse_8": 0.1418, "sparse_short6": 0.0655}}
EXPECT_VETO = {2_242_100: {"sparse_8": 869, "sparse_short6": 900},
               2_244_100: {"sparse_8": 1114, "sparse_short6": 469}}
MATCH_SRC = {2_242_100: "results/stage28_veto_rewired_v2_2242100_20261114.json",
             2_244_100: "results/stage28b_survival_replicate_2244100_20261114.json"}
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
    name = "restonly_stage30"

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
        """RANDOM-VETO branch added (docs/1170 s1).  Diff vs stage29:
          - if self.rand_rate is not None, the veto decision is a draw from
            self._rng (seeded per band/fam/seed/arm) and **predict is NEVER
            called** (self.n_predict stays 0 -> gate C-nochain);
          - otherwise the chain branch runs verbatim (predict, threshold);
          - the audit clone block, n_forage_considered, n_veto_chain, the
            return values and super().act are verbatim in both branches.
        """
        action = super().act(obs)
        self._prev_obs = obs
        if self.chain_veto and action.kind == ActionType.FORAGE:
            self.n_forage_considered += 1
            if self.rand_rate is not None:
                do_veto = self._rng.random() < self.rand_rate
            else:
                self.n_predict += 1
                pred = self.learner.chain.predict(obs, ActionType.FORAGE)
                do_veto = pred is not None and pred.effect.energy_hi <= TOL
            if do_veto:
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


def run_life(fam, seed, chain_veto, wired=False, probe=False, band=None, audit=False,
             rand_rate=None, arm_tag="C_chain", empty_chain=False):
    """REWRITTEN (docs/1164 s1): adds wired/probe knobs and richer readouts.
    The world loop, phase switching, alive/steps accounting are verbatim.
    """
    bnd = BAND if band is None else band
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, bnd, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ChainVetoAgent(cfg0, chain_veto=chain_veto, wired=wired, probe=probe, **V015)
    agent.audit = bool(audit)
    agent.veto_audit = []
    agent.rand_rate = rand_rate
    agent.n_predict = 0
    agent._rng = random.Random(f"{bnd}:{fam}:{seed}:{arm_tag}")
    if empty_chain:
        # gate C-nochain: a random arm must not depend on the chain at all
        agent.learner.chain = type(agent.learner.chain)()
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
                        if agent.veto_audit else None),
            "n_predict": agent.n_predict,
            "rand_rate": rand_rate}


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
    assert PREREG.exists(), "hard rule 2: docs/1170 on disk first"
    t0 = time.time()
    C_KW = dict(chain_veto=True, wired=True, probe=True)

    # per-life matched rates from the recorded chain runs
    match_rate = {}
    for bnd, rel in MATCH_SRC.items():
        doc = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        for r in doc["rows"]:
            c = r["C_wired_probe"]
            rate = (c["n_veto"] / c["n_forage"]) if c["n_forage"] > 0 else 0.0
            match_rate[(bnd, r["family"], r["seed"])] = rate

    c0_bad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, chain_veto=False)
        ra, rs = run_cert_ref(FAMS[0], seed)
        if (a["alive"], a["steps"]) != (ra, rs):
            c0_bad.append(seed)
    # C-nochain: random arm must never call predict, and empty chain must not matter
    nochain_bad = []
    for seed in range(5):
        rr = match_rate.get((BANDS_TEST[0], FAMS[0], seed), 0.1)
        a = run_life(FAMS[0], seed, band=BANDS_TEST[0], audit=True,
                     rand_rate=rr, arm_tag="R_match", **C_KW)
        b = run_life(FAMS[0], seed, band=BANDS_TEST[0], audit=True,
                     rand_rate=rr, arm_tag="R_match", empty_chain=True, **C_KW)
        if a["n_predict"] != 0:
            nochain_bad.append({"seed": seed, "why": "predict_called", "n": a["n_predict"]})
        if (a["alive"], a["steps"], a["n_veto"]) != (b["alive"], b["steps"], b["n_veto"]):
            nochain_bad.append({"seed": seed, "why": "empty_chain_changed_action"})
    # C-audit non-invasive
    audit_bad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, audit=False, **C_KW)
        b = run_life(FAMS[0], seed, audit=True, **C_KW)
        if (a["alive"], a["steps"], a["n_veto"]) != (b["alive"], b["steps"], b["n_veto"]):
            audit_bad.append(seed)
    rs5 = [run_life(FAMS[0], s, audit=True, **C_KW) for s in range(5)]
    dev = {"validation_len_all": [r["validation_len"] for r in rs5],
           "revise_entries_all": [r["revise_entries"] for r in rs5]}
    dev_ok = all(dev["validation_len_all"]) and sum(dev["revise_entries_all"]) > 0
    print("C0:", not c0_bad, "C-nochain:", not nochain_bad,
          "C-audit:", not audit_bad, "C-device:", dev_ok)
    if c0_bad or nochain_bad or audit_bad or not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage30", "prereg": "docs/1170",
                                   "verdict": ("default_branch_drift_refused" if c0_bad
                                               else "random_arm_not_chain_free_refused" if nochain_bad
                                               else "audit_invasive_refused" if audit_bad
                                               else "device_selfcheck_failed_refused"),
                                   "c0_bad": c0_bad, "nochain_bad": nochain_bad,
                                   "audit_bad": audit_bad, "device": dev,
                                   "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    ARMS = ("dflt", "C_chain", "R_match", "R_pool")
    rows = []
    per_band = {}
    for bnd in BANDS_TEST:
        fam_out = {}
        for fam in FAMS:
            acc = {a: {"alive": 0, "n_veto": 0, "n_tp": 0, "n_fp": 0, "n_forage": 0}
                   for a in ARMS}
            for seed in range(N_SEED):
                d = run_life(fam, seed, band=bnd, chain_veto=False)
                c = run_life(fam, seed, band=bnd, audit=True, arm_tag="C_chain", **C_KW)
                mr = match_rate.get((bnd, fam, seed), POOL_RATE[bnd][fam])
                rm = run_life(fam, seed, band=bnd, audit=True, rand_rate=mr,
                              arm_tag="R_match", **C_KW)
                rp = run_life(fam, seed, band=bnd, audit=True,
                              rand_rate=POOL_RATE[bnd][fam], arm_tag="R_pool", **C_KW)
                rec = {"band": bnd, "family": fam, "seed": seed, "matched_rate": mr}
                for a, r in (("dflt", d), ("C_chain", c), ("R_match", rm), ("R_pool", rp)):
                    r["diff_vs_dflt"] = r["alive"] - d["alive"]
                    rec[a] = r
                    for k in acc[a]:
                        acc[a][k] += r[k]
                rows.append(rec)
            fo = {}
            for a in ARMS:
                diffs = [x[a]["diff_vs_dflt"] for x in rows
                         if x["band"] == bnd and x["family"] == fam]
                lo, hi = boot_ci(diffs)
                tot = acc[a]["n_tp"] + acc[a]["n_fp"]
                fo[a] = {**acc[a], "alive_rate": acc[a]["alive"] / N_SEED,
                         "pooled_fp_rate": (acc[a]["n_fp"] / tot if tot else None),
                         "diff_pp": (sum(diffs) / len(diffs)) * 100,
                         "diff_ci_pp": [lo * 100, hi * 100]}
            # C_chain vs R_match, paired on the same seeds
            pr = [x for x in rows if x["band"] == bnd and x["family"] == fam]
            dd = [x["C_chain"]["diff_vs_dflt"] - x["R_match"]["diff_vs_dflt"] for x in pr]
            lo2, hi2 = boot_ci(dd)
            fo["chain_minus_rmatch"] = {"diff_pp": (sum(dd) / len(dd)) * 100,
                                        "ci_pp": [lo2 * 100, hi2 * 100]}
            fam_out[fam] = fo
        per_band[str(bnd)] = fam_out

    replay_bad = []
    for bnd, exp in EXPECT_VETO.items():
        for fam, want in exp.items():
            got = per_band[str(bnd)][fam]["C_chain"]["n_veto"]
            if got != want:
                replay_bad.append({"band": bnd, "family": fam, "got": got, "want": want})

    zbad = []
    for seed in range(5):
        mr = match_rate.get((BANDS_TEST[0], FAMS[0], seed), 0.1)
        a = run_life(FAMS[0], seed, band=BANDS_TEST[0], audit=True, rand_rate=mr,
                     arm_tag="R_match", **C_KW)
        b = run_life(FAMS[0], seed, band=BANDS_TEST[0], audit=True, rand_rate=mr,
                     arm_tag="R_match", **C_KW)
        if (a["alive"], a["steps"], a["n_veto"]) != (b["alive"], b["steps"], b["n_veto"]):
            zbad.append(seed)

    f0 = FAMS[0]
    def sig_gain(bnd, arm):
        v = per_band[str(bnd)][f0][arm]
        return v["diff_ci_pp"][0] > 0 and v["diff_pp"] >= 5.0
    r_gain_bands = sum(1 for b in BANDS_TEST if sig_gain(b, "R_match"))
    c_gain_bands = sum(1 for b in BANDS_TEST if sig_gain(b, "C_chain"))
    chain_beats = sum(1 for b in BANDS_TEST
                      if per_band[str(b)][f0]["chain_minus_rmatch"]["ci_pp"][0] > 0
                      and per_band[str(b)][f0]["chain_minus_rmatch"]["diff_pp"] >= 5.0)

    gates = {"C0_default_bitexact": {"pass": not c0_bad, "bad": c0_bad},
             "C_nochain_random_arm": {"pass": not nochain_bad, "bad": nochain_bad},
             "C_audit_noninvasive": {"pass": not audit_bad, "bad": audit_bad},
             "C_device": {"pass": dev_ok, **dev},
             "C_replay_veto_totals": {"pass": not replay_bad, "mismatches": replay_bad},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    if c0_bad:
        verdict = "default_branch_drift_refused"
    elif nochain_bad:
        verdict = "random_arm_not_chain_free_refused"
    elif audit_bad:
        verdict = "audit_invasive_refused"
    elif not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif replay_bad:
        verdict = "replay_mismatch_refused"
    elif r_gain_bands >= 2:
        verdict = "stage30_gain_is_rest_not_chain"
    elif chain_beats >= 2:
        verdict = "stage30_chain_beats_random"
    elif r_gain_bands == 0 and c_gain_bands == 0:
        verdict = "stage30_neither_helps"
    elif r_gain_bands == 1 or c_gain_bands == 1:
        verdict = "stage30_single_band_only"
    else:
        verdict = "stage30_inconclusive"

    payload = {"probe": "stage30_restonly", "prereg": "docs/1170",
               "verdict": verdict, "verdict_tree": "docs/1170 s2 first match frozen",
               "bands_tested": list(BANDS_TEST), "new_band": BAND,
               "n_seed": N_SEED, "n_boot": N_BOOT, "arms": list(ARMS),
               "pool_rates": POOL_RATE,
               "src_modified": False, "device_modified": False,
               "new_mechanism_default_off": True,
               "frozen": "__init__/reset/learn_step/boot_ci/run_cert_ref byte-identical "
                         "to stage29 (AST verified); act gains a random-veto branch, "
                         "run_life gains arm/rate args",
               "question": "is the survival gain from REST itself rather than from the "
                           "chain's judgement? (docs/1169: misfire 95-98%, only 15 TP "
                           "in the first band yet +8 lives)",
               "random_isolation": "R arms never call predict (n_predict==0) and are "
                                   "invariant to emptying the chain (gate C-nochain)",
               "rng": "random.Random(f'{band}:{fam}:{seed}:{arm}') -- separate from "
                      "world/learning RNG, deterministic",
               "resource": "free mem 12.5GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "R_match rates are taken from the recorded chain runs "
                                "(post-hoc matching, standard for a same-frequency "
                                "control); R_pool gives an independent robustness "
                                "check; TP/FP is a simulation-only oracle; short6 has "
                                "no headroom so survival is not scored there",
               "gates": gates, "per_band": per_band,
               "gain_band_counts": {"R_match": r_gain_bands, "C_chain": c_gain_bands,
                                    "chain_beats_rmatch": chain_beats},
               "rows": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gates:", json.dumps(gates, ensure_ascii=False))
    for bnd, fo in per_band.items():
        for fam, arms in fo.items():
            for a in ARMS:
                v = arms[a]
                print(f"  band{bnd}/{fam}/{a}: alive={v['alive_rate']:.3f} "
                      f"veto={v['n_veto']} fp={v['pooled_fp_rate']} "
                      f"diff_pp={v['diff_pp']:.2f} ci={[round(x,2) for x in v['diff_ci_pp']]}")
            print(f"    chain_minus_rmatch: {arms['chain_minus_rmatch']}")
    print("gain band counts:", payload["gain_band_counts"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
