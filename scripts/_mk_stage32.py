"""Build stage32_selective_invalidation.py from stage31_endogenous_reset.py.

docs/1186: Stage31 showed a monotone relation -- fewer resets, less damage
(A:0 resets D=8.00 > C:35 D=3.97 > B:52 D=1.91).  So try the middle path:
on detecting a world change, invalidate ONLY edges whose ENTIRE support
predates that change, keeping edges with any recent support.

Four conditions (only the disposal differs):
  A_noreset          : do nothing
  B_fullreset        : clear whole chain (Stage31's C, already shown harmful)
  C_selective        : drop only fully-stale edges  (NEW, default OFF)
  D_oracle_selective : same but uses the TRUE switch step (upper bound,
                       reads schedule -> NOT implementable, diagnostic only)

Gate C-noorphan enforces clearing _pending after invalidation (the exact bug
that crashed the first Stage31 run).
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage31_endogenous_reset.py"
DST = ROOT / "scripts" / "stage32_selective_invalidation.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1184_预注册_Stage31_内生矛盾信号驱动链重置_替代装置调度_"\n'
     '                          "可实现性检验_带2252100.md")',
     'PREREG = ROOT / "docs" / ("1186_预注册_Stage32_局部重估只作废支持全过期的边_对照全链清空_"\n'
     '                          "带2254100.md")'),
    ('OUT = ROOT / "results" / "stage31_endogenous_reset_v2_2252100_20261114.json"',
     'OUT = ROOT / "results" / "stage32_selective_invalidation_2254100_20261114.json"'),
    ('BAND = 2_252_100', 'BAND = 2_254_100'),
    ('    name = "endogenous_reset_stage31"', '    name = "selective_invalidation_stage32"'),
    ('CONDS = ("A_noreset", "B_schedule", "C_endogenous")',
     'CONDS = ("A_noreset", "B_fullreset", "C_selective", "D_oracle_selective")'),
    ('        self.n_schedule_reads = 0\n',
     '        self.n_schedule_reads = 0\n'
     '        self.selective_invalidate = False   # NEW flag, DEFAULT OFF\n'
     '        self.n_invalidated = 0\n'
     '        self.n_retained_at_trigger = 0\n'
     '        self.n_trigger = 0\n'),
]

OLD_RESET = '''    def maybe_endogenous_reset(self, step):
        """Reset iff >=K_RESET contradictions inside W_WINDOW, then cooldown.
        NO schedule quantity is read here (gate C-noschedule).
        """
        if not self.endogenous_reset:
            return
        if step < self._cool_until:
            return
        self._contra_steps = [s for s in self._contra_steps if s > step - W_WINDOW]
        if len(self._contra_steps) >= K_RESET:
            self.learner.chain = CausalChain()   # verbatim stage6:98
            self.learner._pending = []           # verbatim stage6:99 (MISSING in first run)
            self.n_reset += 1
            self.reset_steps.append(step)
            self._contra_steps = []
            self._cool_until = step + R_COOL
'''

NEW_RESET = '''    def invalidate_stale(self, change_step):
        """docs/1186 s1: drop ONLY edges whose ENTIRE support predates the change.
        Keeps any edge with at least one support anchor at/after change_step.
        Clears _pending afterwards (gate C-noorphan; the Stage31 first-run bug).
        """
        chain = self.learner.chain
        drop = []
        for cid, c in chain.claims.items():
            sup = [a.step for a in c.support if a is not None]
            if sup and max(sup) < change_step:
                drop.append(cid)
        for cid in drop:
            del chain.claims[cid]
        self.n_invalidated += len(drop)
        self.n_retained_at_trigger += len(chain.claims)
        self.learner._pending = []      # C-noorphan: no candidate may dangle
        self.n_reset += 1
        self.reset_steps.append(change_step)

    def maybe_endogenous_reset(self, step):
        """Trigger iff >=K_RESET contradictions inside W_WINDOW, then cooldown.
        NO schedule quantity is read here (gate C-noschedule).
        Disposal depends on the flags: full reset vs selective invalidation.
        """
        if not self.endogenous_reset:
            return
        if step < self._cool_until:
            return
        self._contra_steps = [s for s in self._contra_steps if s > step - W_WINDOW]
        if len(self._contra_steps) >= K_RESET:
            self.n_trigger += 1
            if self.selective_invalidate:
                self.invalidate_stale(step)
            else:
                self.learner.chain = CausalChain()   # verbatim stage6:98
                self.learner._pending = []           # verbatim stage6:99
                self.n_reset += 1
                self.reset_steps.append(step)
            self._contra_steps = []
            self._cool_until = step + R_COOL
'''

REPS += [(OLD_RESET, NEW_RESET)]

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1186 on disk first"
    t0 = time.time()

    def run(fam, seed, cond, probe=True):
        cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
        env = ViabilityEnv(cfg0)
        learner = ChainLearner(vocabulary="full")
        ag = LifeAgent(cfg0, learner, "self600", seed, probe=probe, **V015)
        ag.endogenous_reset = cond in ("B_fullreset", "C_selective")
        ag.selective_invalidate = (cond == "C_selective")
        ag._env = env
        ag.reset()
        obs = env.reset()
        steps = 0
        for step in range(TOTAL):
            if step > 0 and step % SP_PHASE == 0:
                D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, BAND, STRIDE))
                obs = env._observe()
                if cond == "D_oracle_selective":
                    ag.n_schedule_reads += 1
                    ag.n_trigger += 1
                    ag.invalidate_stale(step)
            if not obs.alive:
                break
            ag.note_contradictions(obs)
            a = ag.act(obs)
            sr = env.step(a)
            ag.learn_step(a, sr.info, sr.observation)
            obs = sr.observation
            steps += 1
            ag.maybe_endogenous_reset(step)
            if sr.done:
                break
        # C-noorphan: no pending candidate may point at a removed claim
        orphan = [c for c in learner._pending
                  if getattr(c, "target_id", None) is not None
                  and c.target_id not in learner.chain.claims]
        edges = [{"id": c.id, "when": list(c.when),
                  "lo": round(c.then.energy_lo, 3), "hi": round(c.then.energy_hi, 3),
                  "support": len(c.support), "refutations": len(c.refutations)}
                 for c in learner.chain.claims.values() if c.do == ActionType.FORAGE]
        weak, strong = classify(edges)
        sw = list(range(SP_PHASE, TOTAL, SP_PHASE))
        dev = [min(abs(r - s) for s in sw) for r in ag.reset_steps] if ag.reset_steps else []
        return {"alive": int(steps >= TOTAL and obs.alive), "steps": steps,
                "n_fit_fed": steps + ag.n_probe,
                "D_cond_edges": sum(1 for e in edges if e["when"]),
                "n_edges": len(edges), "weak": int(weak), "strong": int(strong),
                "eligible": (ag.n_pos + ag.n_real_pos) > 0 and ag.n_empty > 0,
                "validation_len": len(learner.validation),
                "revise_entries": ag.revise_entries,
                "n_contra": ag.n_contra, "n_trigger": ag.n_trigger,
                "n_reset": ag.n_reset, "n_invalidated": ag.n_invalidated,
                "n_retained_at_trigger": ag.n_retained_at_trigger,
                "reset_steps": ag.reset_steps, "reset_timing_dev": dev,
                "n_schedule_reads": ag.n_schedule_reads,
                "n_orphan": len(orphan), "edges": edges}

    rs5 = [run(FAMS[0], s, "C_selective") for s in range(5)]
    dev = {"validation_len_all": [r["validation_len"] for r in rs5],
           "revise_entries_all": [r["revise_entries"] for r in rs5],
           "n_contra_all": [r["n_contra"] for r in rs5],
           "n_invalidated_all": [r["n_invalidated"] for r in rs5]}
    dev_ok = all(dev["validation_len_all"]) and sum(dev["revise_entries_all"]) > 0
    c0_bad = []
    for seed in range(5):
        a = run(FAMS[0], seed, "A_noreset")
        b = run(FAMS[0], seed, "A_noreset")
        if (a["alive"], a["steps"], a["edges"]) != (b["alive"], b["steps"], b["edges"]):
            c0_bad.append(seed)
    print("C-device:", dev_ok, dev, "C0:", not c0_bad)
    if not dev_ok or c0_bad:
        OUT.write_text(json.dumps({"probe": "stage32", "prereg": "docs/1186",
                                   "verdict": ("device_selfcheck_failed_refused" if not dev_ok
                                               else "default_branch_drift_refused"),
                                   "device": dev, "c0_bad": c0_bad,
                                   "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    rows = []
    for fam in FAMS:
        for seed in range(LEARN_N):
            rec = {"family": fam, "seed": seed}
            for cond in CONDS:
                rec[cond] = run(fam, seed, cond)
            rows.append(rec)

    def block(rs):
        el = [r for r in rs if all(r[c]["eligible"] for c in CONDS)]
        out = {"n_paired_eligible": len(el)}
        for c in CONDS:
            ds = [r[c]["D_cond_edges"] for r in el]
            st = [r[c]["strong"] for r in el]
            rate, rlo, rhi = boot_rate(st)
            devs = [d for r in el for d in r[c]["reset_timing_dev"]]
            out[c] = {"D_mean": (sum(ds) / len(ds) if ds else None), "D_total": sum(ds),
                      "strong_n": sum(st), "strong_rate": rate, "strong_ci": [rlo, rhi],
                      "n_contra_total": sum(r[c]["n_contra"] for r in el),
                      "n_trigger_total": sum(r[c]["n_trigger"] for r in el),
                      "n_invalidated_total": sum(r[c]["n_invalidated"] for r in el),
                      "n_retained_total": sum(r[c]["n_retained_at_trigger"] for r in el),
                      "n_schedule_reads": sum(r[c]["n_schedule_reads"] for r in el),
                      "n_orphan_total": sum(r[c]["n_orphan"] for r in el),
                      "reset_timing_median_dev": (sorted(devs)[len(devs) // 2] if devs else None)}
        for name, a, b in (("C_minus_B", "C_selective", "B_fullreset"),
                           ("C_minus_A", "C_selective", "A_noreset"),
                           ("D_minus_C", "D_oracle_selective", "C_selective")):
            out[name + "_D"] = endpoint([r[a]["D_cond_edges"] for r in el],
                                        [r[b]["D_cond_edges"] for r in el], D_REL_TH, True)
            out[name + "_strong"] = endpoint([r[a]["strong"] for r in el],
                                             [r[b]["strong"] for r in el], DELTA_PP, False)
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

    fit_bad = [{"family": r["family"], "seed": r["seed"]}
               for r in rows if len({r[c]["n_fit_fed"] for c in CONDS}) != 1]
    nosched_bad = sum(pooled[c]["n_schedule_reads"]
                      for c in ("A_noreset", "B_fullreset", "C_selective"))
    orphan_bad = sum(pooled[c]["n_orphan_total"] for c in CONDS)
    zbad = []
    for seed in range(5):
        a = run(FAMS[0], seed, "C_selective")
        b = run(FAMS[0], seed, "C_selective")
        if (a["alive"], a["steps"], a["edges"], a["n_invalidated"]) != (
                b["alive"], b["steps"], b["edges"], b["n_invalidated"]):
            zbad.append(seed)

    gates = {"C_device": {"pass": dev_ok, **dev},
             "C0_default_bitexact": {"pass": not c0_bad, "bad": c0_bad},
             "C_fit_identical": {"pass": not fit_bad, "n_bad": len(fit_bad)},
             "C_noschedule": {"pass": nosched_bad == 0, "reads_in_A_B_C": nosched_bad},
             "C_noorphan": {"pass": orphan_bad == 0, "n_orphan": orphan_bad},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    trig = pooled["C_selective"]["n_trigger_total"]
    inval = pooled["C_selective"]["n_invalidated_total"]
    def better(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return (d["ok"] and d["delta"] > 0) or (s["ok"] and s["delta"] > 0)
    def worse(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return (d["ok"] and d["delta"] < 0) or (s["ok"] and s["delta"] < 0)

    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif c0_bad:
        verdict = "default_branch_drift_refused"
    elif fit_bad:
        verdict = "fit_stream_diverged_refused"
    elif nosched_bad:
        verdict = "implementable_arm_read_schedule_refused"
    elif orphan_bad:
        verdict = "orphan_candidate_refused"
    elif trig == 0:
        verdict = "trigger_never_fired"
    elif inval == 0:
        verdict = "no_stale_edges_found"
    elif better("C_minus_B"):
        verdict = "stage32_selective_beats_fullreset"
    elif better("C_minus_A"):
        verdict = "stage32_selective_beats_noreset"
    elif worse("C_minus_A"):
        verdict = "stage32_selective_still_harms"
    else:
        verdict = "stage32_no_difference"

    payload = {"probe": "stage32_selective_invalidation", "prereg": "docs/1186",
               "verdict": verdict, "verdict_tree": "docs/1186 s2 first match frozen",
               "band": BAND, "learn_n": LEARN_N, "conditions": CONDS,
               "k_reset": K_RESET, "w_window": W_WINDOW, "r_cool": R_COOL,
               "contra_clip": CONTRA_CLIP,
               "src_modified": False, "device_modified": False,
               "new_flag_default_off": True,
               "rule": "on trigger, drop edges whose max(support.step) < change_step; "
                       "keep edges with any recent support; clear _pending",
               "motivation": "Stage31 monotone: fewer resets -> less damage "
                             "(A0 D8.00 > C35 D3.97 > B52 D1.91); try dropping only "
                             "genuinely stale knowledge",
               "oracle_arm": "D_oracle_selective reads the true switch step -> NOT "
                             "implementable, upper-bound diagnostic only",
               "resource": "free mem 11.79GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "single band; K/W/R untuned; 'all support stale' does "
                                "NOT mean the knowledge is false (causal structure "
                                "largely persists across switches) -> C may still harm; "
                                "eid stability is a device property -> no real-world "
                                "feasibility claim; inference layer only",
               "gates": gates, "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gates:", json.dumps(gates, ensure_ascii=False))
    print("paired eligible:", pooled["n_paired_eligible"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: D={v['D_mean']} strong={v['strong_n']} rate={v['strong_rate']} "
              f"trig={v['n_trigger_total']} inval={v['n_invalidated_total']} "
              f"kept={v['n_retained_total']} sched={v['n_schedule_reads']} "
              f"dev={v['reset_timing_median_dev']}")
    for k in ("C_minus_B", "C_minus_A", "D_minus_C"):
        print(f"  {k} D:", pooled[k + "_D"])
        print(f"  {k} strong:", pooled[k + "_strong"])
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
    FROZEN = ["act", "_feed", "learn_step", "classify", "boot_rate", "boot_delta",
              "endpoint", "note_contradictions"]
    b_old, b_new = bodies(src), bodies(new)
    bad = [f for f in FROZEN if b_old.get(f) != b_new.get(f)]
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(FROZEN))
    print("OK added: invalidate_stale (clears _pending); maybe_endogenous_reset branches")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())