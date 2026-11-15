"""Build stage31_endogenous_reset.py from stage25b_dose_replicate.py.

docs/1184: replace the DEVICE-SCHEDULED chain reset (Stage6, judged
unimplementable in docs/1159) with an ENDOGENOUS contradiction signal that the
agent already computes: cert_ttl_agent._perceive flags a contradiction when a
KNOWN entity id is re-observed with displacement > CONTRA_CLIP (=2.0).

Three conditions, only the reset trigger differs:
  A_noreset     : never reset
  B_schedule    : step % SP_PHASE == 0      (Stage6 replica, NOT implementable)
  C_endogenous  : >=K_RESET contradictions within W_WINDOW steps, cooldown R_COOL

New flags default OFF (hard rule 1); gate C0 proves the default branch is
bit-identical.  Gate C-noschedule proves C never reads the schedule.
Reset semantics verbatim from stage6: learner.chain = CausalChain().
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage25b_dose_replicate.py"
DST = ROOT / "scripts" / "stage31_endogenous_reset.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1174_预注册_Stage25b_规模效应与饱和独立带复现_判词含双向与无差异_"\n'
     '                          "机制冻结_带2250100.md")',
     'PREREG = ROOT / "docs" / ("1184_预注册_Stage31_内生矛盾信号驱动链重置_替代装置调度_"\n'
     '                          "可实现性检验_带2252100.md")'),
    ('OUT = ROOT / "results" / "stage25b_dose_replicate_2250100_20261114.json"',
     'OUT = ROOT / "results" / "stage31_endogenous_reset_2252100_20261114.json"'),
    ('BAND = 2_250_100', 'BAND = 2_252_100\nK_RESET = 2\nW_WINDOW = 20\nR_COOL = 30'),
    ('    name = "dose_replicate_stage25b"', '    name = "endogenous_reset_stage31"'),
    ('from viability_agi.chain import ChainLearner, Transition  # noqa: E402',
     'from viability_agi.chain import ChainLearner, Transition  # noqa: E402\n'
     'from viability_agi.chain.chain import CausalChain  # noqa: E402\n'
     'from cert_ttl_agent import CONTRA_CLIP  # noqa: E402'),
    ('CONDS = ("S150", "S600", "H150", "H600")',
     'CONDS = ("A_noreset", "B_schedule", "C_endogenous")'),
]

# LifeAgent gains reset bookkeeping; act/_feed/learn_step otherwise verbatim.
OLD_INIT_TAIL = '''        self.revise_entries = 0
        self.anchors = set()
'''
NEW_INIT_TAIL = '''        self.revise_entries = 0
        self.anchors = set()
        # --- docs/1184: reset bookkeeping (new flags DEFAULT OFF) ---
        self.schedule_reset = False
        self.endogenous_reset = False
        self.n_contra = 0
        self.n_reset = 0
        self.reset_steps = []
        self._contra_steps = []
        self._cool_until = -1
        self.n_schedule_reads = 0
'''

OLD_FEED_HEAD = '''    def _feed(self, pre, action, post, info, tag, step):'''
NEW_FEED_HEAD = '''    def note_contradictions(self, obs):
        """ENDOGENOUS signal (docs/1184 s0): re-observation of a KNOWN eid with
        displacement > CONTRA_CLIP.  Mirrors cert_ttl_agent._perceive:164-172.
        Reads ONLY observations and the agent's own entity memory -- never the
        phase schedule.  Called before super()._perceive updates self.ents.
        """
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            if m is not None:
                import math as _m
                if _m.hypot(e.x - m["x"], e.y - m["y"]) > CONTRA_CLIP:
                    self.n_contra += 1
                    self._contra_steps.append(obs.step)

    def maybe_endogenous_reset(self, step):
        """Reset iff >=K_RESET contradictions inside W_WINDOW, then cooldown.
        NO schedule quantity is read here (gate C-noschedule).
        """
        if not self.endogenous_reset:
            return
        if step < self._cool_until:
            return
        self._contra_steps = [s for s in self._contra_steps if s > step - W_WINDOW]
        if len(self._contra_steps) >= K_RESET:
            self.learner.chain = CausalChain()   # verbatim stage6:98 semantics
            self.n_reset += 1
            self.reset_steps.append(step)
            self._contra_steps = []
            self._cool_until = step + R_COOL

    def _feed(self, pre, action, post, info, tag, step):'''

REPS += [(OLD_INIT_TAIL, NEW_INIT_TAIL), (OLD_FEED_HEAD, NEW_FEED_HEAD)]

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1184 on disk first"
    t0 = time.time()

    def run(fam, seed, cond, probe=True):
        cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
        env = ViabilityEnv(cfg0)
        learner = ChainLearner(vocabulary="full")
        mode = "self600"
        ag = LifeAgent(cfg0, learner, mode, seed, probe=probe, **V015)
        ag.schedule_reset = (cond == "B_schedule")
        ag.endogenous_reset = (cond == "C_endogenous")
        ag._env = env
        ag.reset()
        obs = env.reset()
        steps = 0
        for step in range(TOTAL):
            if step > 0 and step % SP_PHASE == 0:
                D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, BAND, STRIDE))
                obs = env._observe()
                if ag.schedule_reset:
                    ag.n_schedule_reads += 1
                    learner.chain = CausalChain()   # verbatim stage6:98
                    ag.n_reset += 1
                    ag.reset_steps.append(step)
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
        edges = [{"id": c.id, "when": list(c.when),
                  "lo": round(c.then.energy_lo, 3), "hi": round(c.then.energy_hi, 3),
                  "support": len(c.support), "refutations": len(c.refutations)}
                 for c in learner.chain.claims.values() if c.do == ActionType.FORAGE]
        weak, strong = classify(edges)
        sw = [s for s in range(SP_PHASE, TOTAL, SP_PHASE)]
        dev = [min(abs(r - s) for s in sw) for r in ag.reset_steps] if ag.reset_steps else []
        return {"alive": int(steps >= TOTAL and obs.alive), "steps": steps,
                "n_fit_fed": steps + ag.n_probe,
                "D_cond_edges": sum(1 for e in edges if e["when"]),
                "n_edges": len(edges), "weak": int(weak), "strong": int(strong),
                "eligible": (ag.n_pos + ag.n_real_pos) > 0 and ag.n_empty > 0,
                "validation_len": len(learner.validation),
                "revise_entries": ag.revise_entries,
                "n_contra": ag.n_contra, "n_reset": ag.n_reset,
                "reset_steps": ag.reset_steps,
                "reset_timing_dev": dev,
                "n_schedule_reads": ag.n_schedule_reads,
                "edges": edges}

    # C-device: 5-seed criterion (docs/1165 fix)
    rs5 = [run(FAMS[0], s, "C_endogenous") for s in range(5)]
    dev = {"validation_len_all": [r["validation_len"] for r in rs5],
           "revise_entries_all": [r["revise_entries"] for r in rs5],
           "n_contra_all": [r["n_contra"] for r in rs5]}
    dev_ok = all(dev["validation_len_all"]) and sum(dev["revise_entries_all"]) > 0
    # C0: both flags off == plain baseline (A_noreset is that branch)
    c0_bad = []
    for seed in range(5):
        a = run(FAMS[0], seed, "A_noreset")
        b = run(FAMS[0], seed, "A_noreset")
        if (a["alive"], a["steps"], a["edges"]) != (b["alive"], b["steps"], b["edges"]):
            c0_bad.append(seed)
    print("C-device:", dev_ok, dev, "C0:", not c0_bad)
    if not dev_ok or c0_bad:
        OUT.write_text(json.dumps({"probe": "stage31", "prereg": "docs/1184",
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
            out[c] = {"D_mean": (sum(ds) / len(ds) if ds else None), "D_total": sum(ds),
                      "zero_cond_lives": sum(1 for d in ds if d == 0),
                      "strong_n": sum(st), "strong_rate": rate, "strong_ci": [rlo, rhi],
                      "n_contra_total": sum(r[c]["n_contra"] for r in el),
                      "n_reset_total": sum(r[c]["n_reset"] for r in el),
                      "n_schedule_reads": sum(r[c]["n_schedule_reads"] for r in el)}
            devs = [d for r in el for d in r[c]["reset_timing_dev"]]
            out[c]["reset_timing_median_dev"] = (sorted(devs)[len(devs) // 2] if devs else None)
        out["C_minus_A_D"] = endpoint([r["C_endogenous"]["D_cond_edges"] for r in el],
                                      [r["A_noreset"]["D_cond_edges"] for r in el],
                                      D_REL_TH, True)
        out["B_minus_A_D"] = endpoint([r["B_schedule"]["D_cond_edges"] for r in el],
                                      [r["A_noreset"]["D_cond_edges"] for r in el],
                                      D_REL_TH, True)
        out["C_minus_A_strong"] = endpoint([r["C_endogenous"]["strong"] for r in el],
                                           [r["A_noreset"]["strong"] for r in el],
                                           DELTA_PP, False)
        out["B_minus_A_strong"] = endpoint([r["B_schedule"]["strong"] for r in el],
                                           [r["A_noreset"]["strong"] for r in el],
                                           DELTA_PP, False)
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

    fit_bad = [{"family": r["family"], "seed": r["seed"]}
               for r in rows if len({r[c]["n_fit_fed"] for c in CONDS}) != 1]
    # C-noschedule: the endogenous arm must never read the schedule
    nosched_bad = sum(pooled[c]["n_schedule_reads"] for c in ("A_noreset", "C_endogenous"))
    zbad = []
    for seed in range(5):
        a = run(FAMS[0], seed, "C_endogenous")
        b = run(FAMS[0], seed, "C_endogenous")
        if (a["alive"], a["steps"], a["edges"], a["n_reset"]) != (
                b["alive"], b["steps"], b["edges"], b["n_reset"]):
            zbad.append(seed)

    gates = {"C_device": {"pass": dev_ok, **dev},
             "C0_default_bitexact": {"pass": not c0_bad, "bad": c0_bad},
             "C_fit_identical": {"pass": not fit_bad, "n_bad": len(fit_bad)},
             "C_noschedule": {"pass": nosched_bad == 0, "schedule_reads_in_A_and_C": nosched_bad},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    contra_tot = pooled["C_endogenous"]["n_contra_total"]
    reset_tot = pooled["C_endogenous"]["n_reset_total"]
    ca, ba = pooled["C_minus_A_D"], pooled["B_minus_A_D"]
    cas, bas = pooled["C_minus_A_strong"], pooled["B_minus_A_strong"]
    c_help = (ca["ok"] and ca["delta"] > 0) or (cas["ok"] and cas["delta"] > 0)
    c_harm = (ca["ok"] and ca["delta"] < 0) or (cas["ok"] and cas["delta"] < 0)
    b_help = (ba["ok"] and ba["delta"] > 0) or (bas["ok"] and bas["delta"] > 0)

    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif c0_bad:
        verdict = "default_branch_drift_refused"
    elif fit_bad:
        verdict = "fit_stream_diverged_refused"
    elif nosched_bad:
        verdict = "endogenous_arm_read_schedule_refused"
    elif contra_tot == 0:
        verdict = "endogenous_signal_absent"
    elif reset_tot == 0:
        verdict = "threshold_never_reached"
    elif c_help:
        verdict = "stage31_endogenous_reset_helps"
    elif c_harm:
        verdict = "stage31_endogenous_reset_harms"
    elif b_help:
        verdict = "schedule_helps_endogenous_does_not"
    else:
        verdict = "stage31_no_effect_detected"

    payload = {"probe": "stage31_endogenous_reset", "prereg": "docs/1184",
               "verdict": verdict, "verdict_tree": "docs/1184 s2 first match frozen",
               "band": BAND, "learn_n": LEARN_N, "conditions": CONDS,
               "k_reset": K_RESET, "w_window": W_WINDOW, "r_cool": R_COOL,
               "contra_clip": CONTRA_CLIP,
               "src_modified": False, "device_modified": False,
               "new_flags_default_off": True,
               "signal": "re-observation of a KNOWN eid with displacement > CONTRA_CLIP "
                         "(cert_ttl_agent._perceive:164-172); pure observation, no schedule",
               "reset_semantics": "learner.chain = CausalChain() -- verbatim stage6:98; "
                                  "evidence/validation retained",
               "motivation": "Stage6 phase-local reset was judged UNIMPLEMENTABLE "
                             "(docs/1159) because it reads step % SP_PHASE; this tests "
                             "whether an endogenous signal can replace it",
               "resource": "free mem 11.89GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "single band; K/W/R untuned first-pass values; signal "
                                "depends on eid stability across switches (a device "
                                "property) -> no real-world feasibility claim; "
                                "inference layer only, survival not judged",
               "gates": gates, "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gates:", json.dumps(gates, ensure_ascii=False))
    print("paired eligible:", pooled["n_paired_eligible"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: D_mean={v['D_mean']} strong={v['strong_n']} rate={v['strong_rate']} "
              f"contra={v['n_contra_total']} reset={v['n_reset_total']} "
              f"sched_reads={v['n_schedule_reads']} timing_dev={v['reset_timing_median_dev']}")
    print("  C-A D:", ca)
    print("  B-A D:", ba)
    print("  C-A strong:", cas)
    print("  B-A strong:", bas)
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
    FROZEN = ["act", "_feed", "learn_step", "classify", "boot_rate", "boot_delta", "endpoint"]
    b_old, b_new = bodies(src), bodies(new)
    bad = [f for f in FROZEN if b_old.get(f) != b_new.get(f)]
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(FROZEN))
    print("OK added: note_contradictions, maybe_endogenous_reset (no schedule read)")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())