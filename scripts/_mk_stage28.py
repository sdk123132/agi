"""Build stage28_veto_rewired.py from stage12_chain_veto_loop.py.

docs/1164: re-examine the docs/1112 "selection-bias deadlock" verdict.  Reading
stage12:83-92 shows learn_step feeds ONLY observe_fit, never observe_validation,
so revise() early-exits (learn.py:314-316) and the chain freezes on its first
evidence -- which is a SUCCESSFUL forage, making the veto condition永假.
The zero-veto reading is therefore a DEVICE DEFECT, not causal evidence.

Three orthogonal conditions (all with chain_veto=True):
  A_orig        : fit only          (verbatim 1112 device)
  B_wired       : fit + validation  (ONLY the wiring fixed)
  C_wired_probe : fit + validation + off-policy clone probe

Frozen byte-identical (AST): act (the veto logic), boot_ci, run_cert_ref.
learn_step / run_life change (wiring + probe) and are documented line by line.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage12_chain_veto_loop.py"
DST = ROOT / "scripts" / "stage28_veto_rewired.py"

OLD_LEARN = '''    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if not self.chain_veto or self._prev_obs is None:
            return
        anchor = Anchor("online", obs.step, f"online{obs.step:06d}")
        trans = Transition(self._prev_obs, action, obs, dict(info), anchor)
        self.learner.observe_fit(trans)
        self._learn_count += 1
        if self._learn_count % REVISE_EVERY == 0:
            self.learner.revise()
'''

NEW_LEARN = '''    def learn_step(self, action, info, obs):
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
'''

OLD_RUNLIFE = '''def run_life(fam, seed, chain_veto):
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
'''

NEW_RUNLIFE = '''def run_life(fam, seed, chain_veto, wired=False, probe=False):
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
'''

REPS = [
    ('PREREG = ROOT / "docs" / ("1111_预注册_Stage12_选项A最小闭环_链预测否决forage_sparse8存活_"\n'
     '                          "带2208100.md")',
     'PREREG = ROOT / "docs" / ("1164_预注册_Stage28_修复接线重检决策层死锁_1112惰性实为装置缺陷_"\n'
     '                          "三条件正交_带2242100.md")'),
    ('OUT = ROOT / "results" / "stage12_chain_veto_2208100_20261113.json"',
     'OUT = ROOT / "results" / "stage28_veto_rewired_2242100_20261114.json"'),
    ('BAND = 2_208_100', 'BAND = 2_242_100'),
    ('    name = "chain_veto_stage12"', '    name = "veto_rewired_stage28"'),
    ('import time\nfrom pathlib import Path', 'import copy\nimport time\nfrom pathlib import Path'),
    ('    def __init__(self, config, chain_veto: bool = False, **kw):',
     '    def __init__(self, config, chain_veto: bool = False, wired: bool = False,\n'
     '                 probe: bool = False, **kw):'),
    ('        self.n_forage_considered = 0\n\n    def reset(self):',
     '        self.n_forage_considered = 0\n        self.wired = bool(wired)\n'
     '        self.probe = bool(probe)\n        self._env = None\n'
     '        self.revise_entries = 0\n        self.n_probe = 0\n        self.n_empty = 0\n\n'
     '    def reset(self):'),
    ('        self.n_forage_considered = 0\n\n    def act(self, obs):',
     '        self.n_forage_considered = 0\n        self.revise_entries = 0\n'
     '        self.n_probe = 0\n        self.n_empty = 0\n\n    def act(self, obs):'),
    (OLD_LEARN, NEW_LEARN),
    (OLD_RUNLIFE, NEW_RUNLIFE),
]

NEW_MAIN = '''def main():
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
    # C-device: wired arms must actually run the revision loop
    dev = {}
    for arm in ("B_wired", "C_wired_probe"):
        r = run_life(FAMS[0], 0, **ARMS[arm])
        dev[arm] = {"validation_len": r["validation_len"],
                    "revise_entries": r["revise_entries"]}
    dev_ok = all(v["validation_len"] > 0 and v["revise_entries"] > 0 for v in dev.values())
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

    if c0_bad:
        verdict = "default_branch_drift_refused"
    elif not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif probe_bad:
        verdict = "probe_invasive_refused"
    elif a_veto != 0:
        verdict = "orig_reproduction_failed_refused"
    elif bc_veto > 0 and bc_empty > 0:
        verdict = "stage28_inertness_was_device_defect"
    elif bc_rev > 0:
        verdict = "stage28_deadlock_survives_repair"
    else:
        verdict = "stage28_inconclusive_mechanism"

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

    payload = {"probe": "stage28_veto_rewired", "prereg": "docs/1164",
               "verdict": verdict, "verdict_tree": "docs/1164 s2 first match frozen",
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
    print("\\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0
'''


def bodies(text):
    tree = ast.parse(text)
    lines = text.splitlines()
    return {n.name: "\n".join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def main():
    src = SRC.read_text(encoding="utf-8")
    new = src
    for old, rep in REPS:
        if new.count(old) != 1:
            print(f"ABORT: anchor count={new.count(old)} for {old[:60]!r}")
            return 2
        new = new.replace(old, rep)
    head = new[:new.index("def main():")]
    new = head.rstrip() + "\n\n\n" + NEW_MAIN + '''

if __name__ == "__main__":
    raise SystemExit(main())
'''
    FROZEN = ["act", "boot_ci", "run_cert_ref"]
    b_old, b_new = bodies(src), bodies(new)
    bad = [f for f in FROZEN if b_old.get(f) != b_new.get(f)]
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    for f in ("learn_step", "run_life"):
        if b_old.get(f) == b_new.get(f):
            print(f"ABORT: {f} was supposed to be rewritten")
            return 4
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(FROZEN))
    print("OK rewritten (documented): learn_step, run_life")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())