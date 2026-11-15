"""docs/1122 Stage13: decisive test of the selection-bias diagnosis (docs/1112).

scripts-layer only (src/ and the device read-only).  ProbeAgent subclasses
CertTTLAgent with a DEFAULT-OFF flag chain_probe.  Both arms run the SAME policy
on the SAME lives; the ONLY difference is the evidence fed to the online chain:

  observe arm : chain learns only from the transitions the policy actually took.
  probe arm   : additionally, at every step the agent executes a forage inside a
                DEEP COPY of the environment (off-policy) and feeds that
                transition to the chain.  The real environment is untouched, so
                the body trajectory must be bit-identical (gate C0).

If the selection-bias diagnosis is right, injecting off-policy empty-spot forage
evidence alone should make the chain induce "no meal" claims (energy_hi <= 0),
which never appeared in docs/1112.  If counterexample evidence exists but no
negative claim is induced, the root cause is not selection bias alone but also an
induction limitation (verdict 4, corrects docs/1112 without editing it).
Verdict tree frozen in docs/1122 s3.  Refuses overwrite.
"""
from __future__ import annotations

import copy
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

from viability_agi.environment import Action, ActionType, ViabilityEnv  # noqa: E402
from viability_agi.chain import ChainLearner, Transition  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1122_预注册_Stage13_选择偏差判决性检验_克隆环境离策觅食探针_"
                          "带2210100.md")
OUT = ROOT / "results" / "stage13_selection_bias_2210100_20261113.json"
BAND = 2_210_100
STRIDE = D.PHASE_STRIDE
N_SEED = 40
FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
TOL = 1e-9
REVISE_EVERY = 10


class ProbeAgent(CertTTLAgent):
    name = "selection_probe_stage13"

    def __init__(self, config, chain_probe: bool = False, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.chain_probe = bool(chain_probe)
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_probe = 0
        self.n_probe_empty = 0

    def reset(self):
        super().reset()
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_probe = 0
        self.n_probe_empty = 0

    def act(self, obs):
        self._prev_obs = obs
        return super().act(obs)

    def _feed(self, pre, action, post, info, tag, step):
        anchor = Anchor(tag, step, f"{tag}{step:06d}")
        self.learner.observe_fit(Transition(pre, action, post, dict(info), anchor))
        self._learn_count += 1
        if self._learn_count % REVISE_EVERY == 0:
            self.learner.revise()

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if self._prev_obs is None:
            return
        self._feed(self._prev_obs, action, obs, info, "on", obs.step)

    def off_policy_probe(self, env, obs, step):
        """Execute a forage in a CLONE; the real env is never touched."""
        if not self.chain_probe:
            return
        clone = copy.deepcopy(env)
        sr = clone.step(Action.forage())
        self.n_probe += 1
        de = float(sr.info.get("energy_gained", 0.0) or 0.0)
        if de <= TOL:
            self.n_probe_empty += 1
        self._feed(obs, Action.forage(), sr.observation, sr.info, "off", step)


def no_meal_claims(chain):
    return [c.id for c in chain.claims.values()
            if c.do == ActionType.FORAGE and c.then.energy_hi <= TOL]


def forage_claims(chain):
    return [c for c in chain.claims.values() if c.do == ActionType.FORAGE]


def run_life(fam, seed, chain_probe):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ProbeAgent(cfg0, chain_probe=chain_probe, **V015)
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
        agent.off_policy_probe(env, obs, step + 1)   # clone only; env untouched
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    agent.learner.revise()
    fc = forage_claims(agent.learner.chain)
    nm = no_meal_claims(agent.learner.chain)
    return {"alive": alive, "steps": steps,
            "n_forage_claims": len(fc), "n_no_meal": len(nm),
            "no_meal_ids": nm[:8],
            "forage_ranges": [[round(c.then.energy_lo, 3), round(c.then.energy_hi, 3)]
                              for c in fc[:8]],
            "n_probe": agent.n_probe, "n_probe_empty": agent.n_probe_empty}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1122 on disk first"
    t0 = time.time()

    per_fam = {}
    rows = []
    c0_bad = []
    tot_nm_obs = tot_nm_probe = 0
    tot_probe = tot_empty = 0
    for fam in FAMS:
        nm_obs = nm_probe = 0
        p_probe = p_empty = 0
        for seed in range(N_SEED):
            ro = run_life(fam, seed, False)
            rp = run_life(fam, seed, True)
            if (ro["alive"], ro["steps"]) != (rp["alive"], rp["steps"]):
                c0_bad.append({"family": fam, "seed": seed,
                               "observe": [ro["alive"], ro["steps"]],
                               "probe": [rp["alive"], rp["steps"]]})
            nm_obs += ro["n_no_meal"]
            nm_probe += rp["n_no_meal"]
            p_probe += rp["n_probe"]
            p_empty += rp["n_probe_empty"]
            rows.append({"family": fam, "seed": seed, "observe": ro, "probe": rp})
        tot_nm_obs += nm_obs
        tot_nm_probe += nm_probe
        tot_probe += p_probe
        tot_empty += p_empty
        per_fam[fam] = {"n_seed": N_SEED,
                        "no_meal_claims_observe": nm_obs,
                        "no_meal_claims_probe": nm_probe,
                        "off_policy_forage": p_probe,
                        "off_policy_empty": p_empty,
                        "empty_share": (p_empty / p_probe) if p_probe else None}

    c0_pass = not c0_bad
    c2_pass = tot_empty > 0
    c1_pass = (tot_nm_probe > 0) and (tot_nm_obs == 0)

    # zero drift: rerun 5 probe lives
    zbad = []
    for seed in range(5):
        r1 = run_life(FAMS[0], seed, True)
        r2 = run_life(FAMS[0], seed, True)
        if (r1["alive"], r1["steps"], r1["n_no_meal"], r1["n_probe_empty"]) != \
           (r2["alive"], r2["steps"], r2["n_no_meal"], r2["n_probe_empty"]):
            zbad.append(seed)

    gates = {"C0_probe_noninvasive": {"pass": c0_pass, "bad": c0_bad[:5],
                                      "n_checked": len(rows)},
             "C1_no_meal_induced": {"pass": c1_pass,
                                    "observe_total": tot_nm_obs,
                                    "probe_total": tot_nm_probe},
             "C2_empty_evidence": {"pass": c2_pass, "off_policy_forage": tot_probe,
                                   "off_policy_empty": tot_empty},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    if not c0_pass:
        verdict = "probe_invasive_refuted"
    elif not c2_pass:
        verdict = "no_empty_forage_evidence"
    elif c1_pass:
        verdict = "stage13_selection_bias_confirmed"
    else:
        verdict = "stage13_induction_limit_not_only_selection"

    payload = {"probe": "stage13_selection_bias", "prereg": "docs/1122",
               "verdict": verdict, "verdict_tree": "docs/1122 s3 first match frozen",
               "band": BAND, "stride": STRIDE, "n_seed": N_SEED,
               "total_steps": TOTAL, "src_modified": False,
               "device_modified": False, "baseline_unchanged": True,
               "chain_probe_default": False,
               "gates": gates, "per_family": per_fam,
               "totals": {"no_meal_observe": tot_nm_obs, "no_meal_probe": tot_nm_probe,
                          "off_policy_forage": tot_probe, "off_policy_empty": tot_empty},
               "rows": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0 noninvasive:", c0_pass, "C1 no_meal induced:", c1_pass,
          "C2 empty evidence:", c2_pass, "zero_drift:", not zbad)
    for fam, st in per_fam.items():
        print(f"{fam}: no_meal observe {st['no_meal_claims_observe']} -> "
              f"probe {st['no_meal_claims_probe']}; off-policy forage "
              f"{st['off_policy_forage']}, empty {st['off_policy_empty']} "
              f"({(st['empty_share'] or 0):.3f})")
    print("totals:", payload["totals"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())