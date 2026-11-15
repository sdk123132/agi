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

PREREG = ROOT / "docs" / ("1111_预注册_Stage12_选项A最小闭环_链预测否决forage_sparse8存活_"
                          "带2208100.md")
OUT = ROOT / "results" / "stage12_chain_veto_2208100_20261113.json"
BAND = 2_208_100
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
    name = "chain_veto_stage12"

    def __init__(self, config, chain_veto: bool = False, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.chain_veto = bool(chain_veto)
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_veto_chain = 0
        self.n_forage_considered = 0

    def reset(self):
        super().reset()
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_veto_chain = 0
        self.n_forage_considered = 0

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
        super().learn_step(action, info, obs)
        if not self.chain_veto or self._prev_obs is None:
            return
        anchor = Anchor("online", obs.step, f"online{obs.step:06d}")
        trans = Transition(self._prev_obs, action, obs, dict(info), anchor)
        self.learner.observe_fit(trans)
        self._learn_count += 1
        if self._learn_count % REVISE_EVERY == 0:
            self.learner.revise()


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


def run_life(fam, seed, chain_veto):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ChainVetoAgent(cfg0, chain_veto=chain_veto, **V015)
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
    return alive, steps, agent.n_veto_chain, agent.n_forage_considered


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
    assert PREREG.exists(), "hard rule 2: docs/1111 on disk first"
    t0 = time.time()

    # ---- C0 default branch bitexact (chain_veto=False == CertTTLAgent) -------
    c0_bad = []
    for seed in range(20):
        a1, s1, _, _ = run_life(FAMS[0], seed, False)
        a2, s2 = run_cert_ref(FAMS[0], seed)
        if (a1, s1) != (a2, s2):
            c0_bad.append(seed)
    c0_pass = not c0_bad

    # ---- two-arm paired survival ---------------------------------------------
    per_fam = {}
    rows = []
    for fam in FAMS:
        diffs = []
        veto_alive = dflt_alive = 0
        veto_total = forage_total = 0
        for seed in range(N_SEED):
            ad, sd, _, _ = run_life(fam, seed, False)
            av, sv, nv, nf = run_life(fam, seed, True)
            d = av - ad
            diffs.append(d)
            veto_alive += av
            dflt_alive += ad
            veto_total += nv
            forage_total += nf
            rows.append({"family": fam, "seed": seed,
                         "dflt_alive": ad, "dflt_steps": sd,
                         "veto_alive": av, "veto_steps": sv,
                         "n_veto": nv, "n_forage": nf, "diff": d})
        mean_d = sum(diffs) / len(diffs)
        lo, hi = boot_ci(diffs)
        per_fam[fam] = {"n": N_SEED,
                        "dflt_rate": dflt_alive / N_SEED,
                        "veto_rate": veto_alive / N_SEED,
                        "mean_diff": mean_d, "ci_lo": lo, "ci_hi": hi,
                        "veto_total": veto_total, "forage_total": forage_total}

    s8 = per_fam["sparse_8"]
    c1_pass = (s8["mean_diff"] > 0) and (s8["ci_lo"] > 0)

    # ---- zero drift (chain_veto=True rerun 5 seeds) --------------------------
    zbad = []
    for seed in range(5):
        a1, s1, _, _ = run_life(FAMS[0], seed, True)
        a2, s2, _, _ = run_life(FAMS[0], seed, True)
        if (a1, s1) != (a2, s2):
            zbad.append(seed)

    gates = {"C0_default_bitexact": {"pass": c0_pass, "bad": c0_bad},
             "C1_sparse8_improves": {"pass": c1_pass,
                                     "mean_diff": s8["mean_diff"],
                                     "ci_lo": s8["ci_lo"], "ci_hi": s8["ci_hi"]},
             "C2_short6_control": {"mean_diff": per_fam["sparse_short6"]["mean_diff"],
                                   "ci_lo": per_fam["sparse_short6"]["ci_lo"],
                                   "ci_hi": per_fam["sparse_short6"]["ci_hi"]},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    if not c0_pass:
        verdict = "default_branch_drift_refuted"
    elif c1_pass:
        verdict = "stage12_chain_veto_helps_sparse8"
    elif s8["mean_diff"] > 0:
        verdict = "stage12_chain_veto_thin"
    else:
        verdict = "stage12_chain_veto_no_help"

    payload = {"probe": "stage12_chain_veto", "prereg": "docs/1111",
               "verdict": verdict, "verdict_tree": "docs/1111 s3 first match frozen",
               "band": BAND, "stride": STRIDE, "n_seed": N_SEED, "n_boot": N_BOOT,
               "total_steps": TOTAL, "src_modified": False, "device_modified": False,
               "baseline_unchanged": True, "chain_veto_default": False,
               "gates": gates, "per_family": per_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_pass, "C1:", c1_pass, "zero_drift:", not zbad)
    for fam, st in per_fam.items():
        print(f"{fam}: dflt {st['dflt_rate']:.3f} veto {st['veto_rate']:.3f} "
              f"diff {st['mean_diff']:+.3f} CI[{st['ci_lo']:+.3f},{st['ci_hi']:+.3f}] "
              f"veto {st['veto_total']}/{st['forage_total']}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())