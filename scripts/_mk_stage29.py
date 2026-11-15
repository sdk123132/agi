"""Build stage29_veto_quality.py from stage28b_survival_replicate.py.

docs/1168: audit the QUALITY of each veto.  At the moment a forage is vetoed,
clone the env and try that forage on the clone: energy_gained<=TOL => true
positive (the veto was right), >TOL => misfire (a useful forage was blocked).
The audit clone is NEVER written back and its result is NEVER fed to the
learner -- gate C-obs proves decisions are bit-identical with audit on/off.

Runs the C_wired_probe arm on THREE bands (new 2246100 + replay of 2242100 and
2244100) so the TP/FP composition can be compared against the recorded veto
totals (gate C-replay).

Frozen byte-identical (AST): __init__, reset, learn_step, boot_ci, run_cert_ref.
act gains the audit branch; run_life gains a band argument and richer readouts.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage28b_survival_replicate.py"
DST = ROOT / "scripts" / "stage29_veto_quality.py"

OLD_ACT = '''    def act(self, obs):
        action = super().act(obs)
        self._prev_obs = obs
        if self.chain_veto and action.kind == ActionType.FORAGE:
            self.n_forage_considered += 1
            pred = self.learner.chain.predict(obs, ActionType.FORAGE)
            if pred is not None and pred.effect.energy_hi <= TOL:
                self.n_veto_chain += 1
                return Action.rest()
        return action
'''

NEW_ACT = '''    def act(self, obs):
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
'''

OLD_RL_HEAD = '''def run_life(fam, seed, chain_veto, wired=False, probe=False):'''
NEW_RL_HEAD = '''def run_life(fam, seed, chain_veto, wired=False, probe=False, band=None, audit=False):'''

OLD_RL_BODY = '''    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ChainVetoAgent(cfg0, chain_veto=chain_veto, wired=wired, probe=probe, **V015)
    agent._env = env'''
NEW_RL_BODY = '''    bnd = BAND if band is None else band
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, bnd, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = ChainVetoAgent(cfg0, chain_veto=chain_veto, wired=wired, probe=probe, **V015)
    agent.audit = bool(audit)
    agent.veto_audit = []
    agent._env = env'''

OLD_RL_SWITCH = '''            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, BAND, STRIDE))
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
    n_empty_evidence = sum('''
NEW_RL_SWITCH = '''            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, bnd, STRIDE))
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
    n_empty_evidence = sum('''

OLD_RL_RET = '''            "n_probe": agent.n_probe, "n_empty_probe": agent.n_empty}'''
NEW_RL_RET = '''            "n_probe": agent.n_probe, "n_empty_probe": agent.n_empty,
            "n_tp": sum(v["tp"] for v in agent.veto_audit),
            "n_fp": sum(1 - v["tp"] for v in agent.veto_audit),
            "fp_rate": (sum(1 - v["tp"] for v in agent.veto_audit) / len(agent.veto_audit)
                        if agent.veto_audit else None)}'''

REPS = [
    ('PREREG = ROOT / "docs" / ("1166_预注册_Stage28b_决策层存活增益独立带复现_机制严格冻结只换带_"\n'
     '                          "带2244100.md")',
     'PREREG = ROOT / "docs" / ("1168_预注册_Stage29_否决命中质量_逐次记录真阳性与误伤_"\n'
     '                          "两带同测解释增益不稳_带2246100.md")'),
    ('OUT = ROOT / "results" / "stage28b_survival_replicate_2244100_20261114.json"',
     'OUT = ROOT / "results" / "stage29_veto_quality_2246100_20261114.json"'),
    ('BAND = 2_244_100', 'BAND = 2_246_100\nBANDS_TEST = (2_242_100, 2_244_100, 2_246_100)\n'
     'EXPECT_VETO = {2_242_100: {"sparse_8": 869, "sparse_short6": 900},\n'
     '               2_244_100: {"sparse_8": 1114, "sparse_short6": 469}}'),
    ('    name = "survival_replicate_stage28b"', '    name = "veto_quality_stage29"'),
    (OLD_ACT, NEW_ACT),
    (OLD_RL_HEAD, NEW_RL_HEAD),
    (OLD_RL_BODY, NEW_RL_BODY),
    (OLD_RL_SWITCH, NEW_RL_SWITCH),
    (OLD_RL_RET, NEW_RL_RET),
]

NEW_MAIN = '''def main():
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
    FROZEN = ["__init__", "reset", "learn_step", "boot_ci", "run_cert_ref"]
    b_old, b_new = bodies(src), bodies(new)
    bad = [f for f in FROZEN if b_old.get(f) != b_new.get(f)]
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    for f in ("act", "run_life"):
        if b_old.get(f) == b_new.get(f):
            print(f"ABORT: {f} was supposed to change")
            return 4
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(FROZEN))
    print("OK changed (documented): act (audit-only), run_life (band/audit args)")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())