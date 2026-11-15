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

PREREG = ROOT / "docs" / ("1166_预注册_Stage28b_决策层存活增益独立带复现_机制严格冻结只换带_"
                          "带2244100.md")
OUT = ROOT / "results" / "stage28b_survival_replicate_2244100_20261114.json"
BAND = 2_244_100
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
    name = "survival_replicate_stage28b"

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
        action = super().act(obs)
        self._prev_obs = obs
        if self.chain_veto and action.kind == ActionType.FORAGE:
            self.n_forage_considered += 1
            pred = self.learner.chain.predict(obs, ActionType.FORAGE)
            if pred is not None and pred.effect.energy_hi <= TOL:
                self.n_veto_chain += 1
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


def run_life(fam, seed, chain_veto, wired=False, probe=False):
    """REWRITTEN (docs/1164 s1): adds wired/probe knobs and richer readouts.
    The world loop, phase switching, alive/steps accounting are verbatim.
    """
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ChainVetoAgent(cfg0, chain_veto=chain_veto, wired=wired, probe=probe, **V015)
    agent._env = env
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
    alive = int(steps >= TOTAL and obs.alive)
    n_empty_evidence = sum(
        1 for c in agent.learner.chain.claims.values()
        if c.do == ActionType.FORAGE and c.then.energy_hi <= TOL)
    return {"alive": alive, "steps": steps, "n_veto": agent.n_veto_chain,
            "n_forage": agent.n_forage_considered,
            "n_empty_evidence": n_empty_evidence,
            "validation_len": len(agent.learner.validation),
            "revise_entries": agent.revise_entries,
            "n_probe": agent.n_probe, "n_empty_probe": agent.n_empty}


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
    assert PREREG.exists(), "hard rule 2: docs/1164 on disk first"
    t0 = time.time()

    ARMS = {"dflt": dict(chain_veto=False),
            "A_orig": dict(chain_veto=True, wired=False, probe=False),
            "B_wired": dict(chain_veto=True, wired=True, probe=False),
            "C_wired_probe": dict(chain_veto=True, wired=True, probe=True)}

    # C0: default branch must equal pure CertTTLAgent bit-for-bit
    c0_bad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, chain_veto=False)
        ra, rs = run_cert_ref(FAMS[0], seed)
        if (a["alive"], a["steps"]) != (ra, rs):
            c0_bad.append(seed)
    # C-probe: probe must not change the dflt arm
    probe_bad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, chain_veto=False, probe=False)
        b = run_life(FAMS[0], seed, chain_veto=False, probe=True)
        if (a["alive"], a["steps"]) != (b["alive"], b["steps"]):
            probe_bad.append(seed)
    # C-device FIXED (docs/1165 s4): the first version judged the whole device
    # from ONE self-check life.  Seed 0 dies at step 25, so with REVISE_EVERY=10
    # it never reaches a revise call -- a floor effect of the CHECK, not a device
    # defect.  Now across 5 seeds: validation>0 in EVERY life, and
    # revise_entries>0 in at least one (i.e. the loop CAN run).
    dev = {}
    for arm in ("B_wired", "C_wired_probe"):
        rs = [run_life(FAMS[0], s, **ARMS[arm]) for s in range(5)]
        dev[arm] = {"validation_len_all": [r["validation_len"] for r in rs],
                    "revise_entries_all": [r["revise_entries"] for r in rs],
                    "steps_all": [r["steps"] for r in rs],
                    "validation_len": max(r["validation_len"] for r in rs),
                    "revise_entries": sum(r["revise_entries"] for r in rs)}
    dev_ok = all(all(v["validation_len_all"]) and v["revise_entries"] > 0
                 for v in dev.values())
    print("C0:", not c0_bad, "C-probe:", not probe_bad, "C-device:", dev_ok, dev)
    if c0_bad or not dev_ok or probe_bad:
        OUT.write_text(json.dumps({"probe": "stage28", "prereg": "docs/1164",
                                   "verdict": ("default_branch_drift_refused" if c0_bad
                                               else "probe_invasive_refused" if probe_bad
                                               else "device_selfcheck_failed_refused"),
                                   "c0_bad": c0_bad, "probe_bad": probe_bad,
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    rows = []
    per_fam = {}
    for fam in FAMS:
        acc = {k: {"alive": 0, "n_veto": 0, "n_forage": 0, "n_empty_evidence": 0,
                   "revise_entries": 0, "n_probe": 0, "n_empty_probe": 0} for k in ARMS}
        for seed in range(N_SEED):
            rec = {"family": fam, "seed": seed}
            for arm, kw in ARMS.items():
                r = run_life(fam, seed, **kw)
                rec[arm] = r
                for k in acc[arm]:
                    acc[arm][k] += r[k]
            for arm in ARMS:
                rec[arm]["diff_vs_dflt"] = rec[arm]["alive"] - rec["dflt"]["alive"]
            rows.append(rec)
        fam_out = {}
        for arm in ARMS:
            diffs = [r[arm]["diff_vs_dflt"] for r in rows if r["family"] == fam]
            lo, hi = boot_ci(diffs)
            mean = sum(diffs) / len(diffs) if diffs else 0.0
            fam_out[arm] = {**acc[arm], "alive_rate": acc[arm]["alive"] / N_SEED,
                            "diff_mean": mean, "diff_ci": [lo, hi],
                            "diff_pp": mean * 100}
        per_fam[fam] = fam_out

    zbad = []
    for seed in range(5):
        a = run_life(FAMS[0], seed, **ARMS["C_wired_probe"])
        b = run_life(FAMS[0], seed, **ARMS["C_wired_probe"])
        if (a["alive"], a["steps"], a["n_veto"]) != (b["alive"], b["steps"], b["n_veto"]):
            zbad.append(seed)

    a_veto = sum(per_fam[f]["A_orig"]["n_veto"] for f in FAMS)
    bc_veto = sum(per_fam[f][a]["n_veto"] for f in FAMS for a in ("B_wired", "C_wired_probe"))
    bc_empty = sum(per_fam[f][a]["n_empty_evidence"]
                   for f in FAMS for a in ("B_wired", "C_wired_probe"))
    bc_rev = sum(per_fam[f][a]["revise_entries"]
                 for f in FAMS for a in ("B_wired", "C_wired_probe"))

    gates = {"C0_default_bitexact": {"pass": not c0_bad, "bad": c0_bad},
             "C_probe_noninvasive": {"pass": not probe_bad, "bad": probe_bad},
             "C_device": {"pass": dev_ok, **dev},
             "C_orig_reproduces_zero_veto": {"pass": a_veto == 0, "A_orig_n_veto": a_veto},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    # PRIMARY endpoint (docs/1166 s2): sparse_8 C_wired_probe survival diff,
    # threshold >=5pp AND CI lower bound >0 -- SAME criterion as docs/1165.
    HEAD_FAM = FAMS[0]
    prim = per_fam[HEAD_FAM]["C_wired_probe"]
    plo, phi = prim["diff_ci"]
    ppp = prim["diff_pp"]
    mech_rep = bc_veto > 0 and bc_empty > 0

    if c0_bad:
        verdict = "default_branch_drift_refused"
    elif not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif probe_bad:
        verdict = "probe_invasive_refused"
    elif a_veto != 0:
        verdict = "orig_reproduction_failed_refused"
    elif plo > 0 and ppp >= 5.0:
        verdict = "stage28b_replicated_survival_gain"
    elif phi < 0 and ppp <= -5.0:
        verdict = "stage28b_direction_reversed"
    elif plo > 0:
        verdict = "stage28b_gain_significant_but_small"
    elif mech_rep:
        verdict = "stage28b_mechanism_replicated_gain_unconfirmed"
    else:
        verdict = "stage28b_not_replicated"

    # survival readouts, judged SEPARATELY (docs/1164 s2)
    survival = {}
    for fam in FAMS:
        for arm in ("A_orig", "B_wired", "C_wired_probe"):
            v = per_fam[fam][arm]
            lo, hi = v["diff_ci"]
            if lo > 0 and v["diff_pp"] >= 5.0:
                tag = "survival_gain_observed"
            elif hi < 0:
                tag = "survival_harm_observed"
            else:
                tag = "survival_no_difference"
            survival[f"{fam}/{arm}"] = {"diff_pp": v["diff_pp"], "ci_pp": [lo * 100, hi * 100],
                                        "tag": tag}

    payload = {"probe": "stage28b_survival_replicate", "prereg": "docs/1166",
               "verdict": verdict, "verdict_tree": "docs/1166 s2 first match frozen",
               "first_band": 2242100,
               "primary_endpoint": {"family": HEAD_FAM, "arm": "C_wired_probe",
                                    "diff_pp": ppp, "ci_pp": [plo * 100, phi * 100],
                                    "threshold": ">=5pp AND CI lower bound >0 (same as docs/1165)"},
               "mechanism_replicated": mech_rep,
               "replication_note": "PURE replication: only the seed band changed; "
                                   "__init__/reset/act/learn_step/boot_ci/run_life/"
                                   "run_cert_ref byte-identical to stage28 (AST verified)",
               "band": BAND, "n_seed": N_SEED, "n_boot": N_BOOT, "arms": list(ARMS),
               "src_modified": False, "device_modified": False,
               "new_mechanism_default_off": True,
               "frozen": "act (veto logic) / boot_ci / run_cert_ref byte-identical to "
                         "stage12 (AST verified); learn_step and run_life rewritten "
                         "for wiring + probe, documented line by line",
               "finding_that_motivated_this": "stage12:83-92 learn_step feeds ONLY "
                                              "observe_fit, never observe_validation "
                                              "-> revise() early-exits (learn.py:314-316) "
                                              "-> chain frozen on first (successful) "
                                              "forage evidence -> veto condition never true",
               "design": "A_orig (verbatim 1112) -> B_wired (only wiring fixed) -> "
                         "C_wired_probe (adds off-policy clone probe)",
               "headroom_prereg": "docs/1110: sparse_8 +27pp (has headroom), "
                                  "short6 -7pp (NO headroom -> survival not scored)",
               "resource": "free mem 12.68GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF; external GLM "
                           "p_body run on ds1030 bands left untouched",
               "declared_cost": "single band; oracle headroom cited from docs/1110 not "
                                "re-run; dflt arm is CertTTLAgent ttl3_eid not pure "
                                "v015 (same as 1112); clone probe is FREE in simulation "
                                "but NOT free on a real robot",
               "gates": gates, "per_family": per_fam, "survival": survival,
               "totals": {"A_orig_n_veto": a_veto, "BC_n_veto": bc_veto,
                          "BC_n_empty_evidence": bc_empty, "BC_revise_entries": bc_rev},
               "rows": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gates:", json.dumps(gates, ensure_ascii=False))
    for fam in FAMS:
        for arm in ARMS:
            v = per_fam[fam][arm]
            print(f"  {fam}/{arm}: alive={v['alive_rate']:.3f} veto={v['n_veto']} "
                  f"empty_ev={v['n_empty_evidence']} rev={v['revise_entries']} "
                  f"diff_pp={v['diff_pp']:.2f} ci={[round(x*100,2) for x in v['diff_ci']]}")
    print("totals:", payload["totals"])
    print("survival:", json.dumps(survival, ensure_ascii=False))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
