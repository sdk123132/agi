"""Build stage30_restonly.py from stage29_veto_quality.py.

docs/1170: the decisive control.  Replace the CHAIN-based veto with a purely
RANDOM veto at the same frequency, keeping the learning wiring and the
off-policy probe identical.  If random resting produces a similar survival
gain, the chain's contribution is refuted.

Two random rates: R_match (per-life rate matched to the chain arm) and R_pool
(fixed pooled rate) -- so "rate mismatch" cannot explain the result.

Frozen byte-identical (AST): __init__, reset, learn_step, boot_ci, run_cert_ref.
act gains the random branch; run_life gains arm/rate args and readouts.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage29_veto_quality.py"
DST = ROOT / "scripts" / "stage30_restonly.py"

OLD_ACT = '''    def act(self, obs):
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

NEW_ACT = '''    def act(self, obs):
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
'''

OLD_RL_HEAD = '''def run_life(fam, seed, chain_veto, wired=False, probe=False, band=None, audit=False):'''
NEW_RL_HEAD = '''def run_life(fam, seed, chain_veto, wired=False, probe=False, band=None, audit=False,
             rand_rate=None, arm_tag="C_chain", empty_chain=False):'''

OLD_RL_BODY = '''    agent.audit = bool(audit)
    agent.veto_audit = []
    agent._env = env'''
NEW_RL_BODY = '''    agent.audit = bool(audit)
    agent.veto_audit = []
    agent.rand_rate = rand_rate
    agent.n_predict = 0
    agent._rng = random.Random(f"{bnd}:{fam}:{seed}:{arm_tag}")
    if empty_chain:
        # gate C-nochain: a random arm must not depend on the chain at all
        agent.learner.chain = type(agent.learner.chain)()
    agent._env = env'''

OLD_RL_RET = '''            "fp_rate": (sum(1 - v["tp"] for v in agent.veto_audit) / len(agent.veto_audit)
                        if agent.veto_audit else None)}'''
NEW_RL_RET = '''            "fp_rate": (sum(1 - v["tp"] for v in agent.veto_audit) / len(agent.veto_audit)
                        if agent.veto_audit else None),
            "n_predict": agent.n_predict,
            "rand_rate": rand_rate}'''

REPS = [
    ('PREREG = ROOT / "docs" / ("1168_预注册_Stage29_否决命中质量_逐次记录真阳性与误伤_"\n'
     '                          "两带同测解释增益不稳_带2246100.md")',
     'PREREG = ROOT / "docs" / ("1170_预注册_Stage30_restonly对照_随机同频改休息不用链判断_"\n'
     '                          "检验增益是否与链无关_带2248100.md")'),
    ('OUT = ROOT / "results" / "stage29_veto_quality_2246100_20261114.json"',
     'OUT = ROOT / "results" / "stage30_restonly_2248100_20261114.json"'),
    ('BAND = 2_246_100\nBANDS_TEST = (2_242_100, 2_244_100, 2_246_100)',
     'BAND = 2_248_100\nBANDS_TEST = (2_242_100, 2_244_100, 2_248_100)\n'
     'POOL_RATE = {2_242_100: {"sparse_8": 0.1290, "sparse_short6": 0.0862},\n'
     '             2_244_100: {"sparse_8": 0.1545, "sparse_short6": 0.0448},\n'
     '             2_248_100: {"sparse_8": 0.1418, "sparse_short6": 0.0655}}'),
    ('EXPECT_VETO = {2_242_100: {"sparse_8": 869, "sparse_short6": 900},\n'
     '               2_244_100: {"sparse_8": 1114, "sparse_short6": 469}}',
     'EXPECT_VETO = {2_242_100: {"sparse_8": 869, "sparse_short6": 900},\n'
     '               2_244_100: {"sparse_8": 1114, "sparse_short6": 469}}\n'
     'MATCH_SRC = {2_242_100: "results/stage28_veto_rewired_v2_2242100_20261114.json",\n'
     '             2_244_100: "results/stage28b_survival_replicate_2244100_20261114.json"}'),
    ('    name = "veto_quality_stage29"', '    name = "restonly_stage30"'),
    (OLD_ACT, NEW_ACT),
    (OLD_RL_HEAD, NEW_RL_HEAD),
    (OLD_RL_BODY, NEW_RL_BODY),
    (OLD_RL_RET, NEW_RL_RET),
]

NEW_MAIN = '''def main():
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
    if "import random" not in new:
        new = new.replace("import copy\n", "import copy\nimport random\n", 1)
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
    print("OK changed (documented): act (random branch), run_life (arm/rate args)")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())