"""docs/1137 Stage20: polarity-neutral criterion (weak/strong) with chain scope
FIXED to per-life; the ONLY variable is the validation source.

scripts-layer only (src/ and the device read-only).

Fixes the two confounds found in docs/1132:
  1. criterion was polarity-dependent (root sign is set by the first evidence,
     so "root negative + conditional positive" -- the mirror image -- was scored
     as failure).  Now:
       weak   = an unconditional root edge and a conditional edge of OPPOSITE sign
       strong = BOTH a positive and a negative edge carrying non-empty `when`
     Intervals widened across zero never count for either level.
  2. chain scope changed between Stage16 (per-life) and Stage17 (per-family).
     Here BOTH arms use a fresh learner per learn life (per-life scope).

Arms:
  self_val    : the learn life feeds BOTH fit and validation (same-life scoring).
  holdout_val : 10 holdout lives (seeds 100..109) feed validation ONLY; the learn
                life feeds fit ONLY.  Holdout transitions are collected once per
                family and replayed into each fresh learner (declared cost: the
                holdout sample is shared across learn lives, so arm-H CI may be
                narrow; chain scope is still strictly per-life).

Difference criterion replaces the old ">0": |delta| >= 0.15 AND bootstrap CI
excluding zero.  Verdict tree frozen docs/1137 s3.  Refuses overwrite.
"""
from __future__ import annotations

import copy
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
from viability_agi.chain.chain import CausalChain  # noqa: E402
from cert_ttl_agent import CONTRA_CLIP  # noqa: E402
from viability_agi.chain.types import Anchor  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1188_预注册_Stage32b_处置有害独立带复现_关闭路线前的硬规则3要求_"
                          "机制冻结_带2256100.md")
OUT = ROOT / "results" / "stage32b_disposal_replicate_2256100_20261114.json"
BAND = 2_256_100
K_RESET = 2
W_WINDOW = 20
R_COOL = 30
STRIDE = D.PHASE_STRIDE
LEARN_N = 20
HOLDOUT_N = 10
HOLDOUT_SEED0 = 100
FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
TOL = 1e-9
REVISE_EVERY = 10
N_BOOT = 10000
DELTA_PP = 0.15
VAL_CAP_SMALL = 150
VAL_CAP_MED = 600
D_REL_TH = 0.20
CONDS = ("A_noreset", "B_fullreset", "C_selective", "D_oracle_selective")


class LifeAgent(CertTTLAgent):
    name = "disposal_replicate_stage32b"

    def __init__(self, config, learner, mode, seed, probe=True, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.learner = learner
        self.mode = mode            # 'self' | 'holdout' | 'learn'
        self.seed = seed
        self.probe = bool(probe)
        self._prev = None
        self._count = 0
        self.n_probe = self.n_empty = self.n_pos = self.n_real_pos = 0
        self.revise_entries = 0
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
        self.selective_invalidate = False   # NEW flag, DEFAULT OFF
        self.n_invalidated = 0
        self.n_retained_at_trigger = 0
        self.n_trigger = 0

    def act(self, obs):
        self._prev = obs
        return super().act(obs)

    def note_contradictions(self, obs):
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

    def invalidate_stale(self, change_step):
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

    def _feed(self, pre, action, post, info, tag, step):
        """REWRITTEN (docs/1151 s1): only the validation-set size is manipulated.

        Diff vs stage20, line by line:
          - `elif self.mode == "self":`  ->  `elif self.mode in ("self", "self150", "self600"):`
          - the unconditional `observe_validation(tr)` in that branch becomes
            conditional on the S150 cap; self/self600 keep it unconditional.
          - NOTHING else changes: observe_fit, _count, REVISE_EVERY, the holdout
            branch and the learn branch are verbatim.
        """
        key = f"{self.mode}:{self.seed}:{tag}:{step}"
        self.anchors.add(key)
        tr = Transition(pre, action, post, dict(info), Anchor(key, step, key))
        if self.mode == "holdout":
            self.learner.observe_validation(tr)
        elif self.mode in ("self", "self150", "self600"):
            self.learner.observe_fit(tr)
            if self.mode != "self150" or len(self.learner.validation) < VAL_CAP_SMALL:
                self.learner.observe_validation(tr)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())
        else:  # learn (holdout arm)
            self.learner.observe_fit(tr)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if self._prev is None:
            return
        if action.kind == ActionType.FORAGE and \
                float(info.get("energy_gained", 0.0) or 0.0) > TOL:
            self.n_real_pos += 1
        self._feed(self._prev, action, obs, info, "on", obs.step)
        if self.probe and obs.alive:
            clone = copy.deepcopy(self._env)
            sr = clone.step(Action.forage())
            self.n_probe += 1
            de = float(sr.info.get("energy_gained", 0.0) or 0.0)
            if de <= TOL:
                self.n_empty += 1
            else:
                self.n_pos += 1
            self._feed(self._prev, Action.forage(), sr.observation, sr.info,
                       "off", obs.step)


def run_life(fam, seed, learner, mode, probe=True, collect=False):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    ag = LifeAgent(cfg0, learner, mode, seed, probe=probe, **V015)
    ag._env = env
    ag.reset()
    obs = env.reset()
    steps = 0
    tape = []
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, BAND, STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = ag.act(obs)
        sr = env.step(a)
        before = len(ag.anchors)
        ag.learn_step(a, sr.info, sr.observation)
        if collect:
            tape.append(("step", a, sr, obs))
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    if mode != "holdout":
        ag.revise_entries += len(learner.revise())
    edges = [{"id": c.id, "when": list(c.when),
              "lo": round(c.then.energy_lo, 3), "hi": round(c.then.energy_hi, 3),
              "support": len(c.support), "refutations": len(c.refutations)}
             for c in learner.chain.claims.values() if c.do == ActionType.FORAGE]
    return {"family": fam, "seed": seed, "mode": mode,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "n_probe": ag.n_probe, "n_empty": ag.n_empty, "n_pos": ag.n_pos,
            "n_real_pos": ag.n_real_pos,
            "eligible": (ag.n_pos + ag.n_real_pos) > 0 and ag.n_empty > 0,
            "revise_entries": ag.revise_entries,
            "validation_len": len(learner.validation),
            "edges": edges, "anchors": sorted(ag.anchors)}


def classify(edges):
    pos_root = any((not e["when"]) and e["lo"] > TOL for e in edges)
    neg_root = any((not e["when"]) and e["hi"] <= TOL for e in edges)
    pos_cond = any(e["when"] and e["lo"] > TOL for e in edges)
    neg_cond = any(e["when"] and e["hi"] <= TOL for e in edges)
    weak = bool((neg_root and pos_cond) or (pos_root and neg_cond))
    strong = bool(pos_cond and neg_cond)
    return weak, strong


def boot_rate(flags, seed=12345):
    n = len(flags)
    if n == 0:
        return (None, None, None)
    rng = random.Random(seed)
    means = []
    for _ in range(N_BOOT):
        s = sum(flags[rng.randrange(n)] for _ in range(n))
        means.append(s / n)
    means.sort()
    return (sum(flags) / n, means[int(0.025 * N_BOOT)], means[int(0.975 * N_BOOT)])


def boot_delta(fa, fb, seed=54321):
    n = min(len(fa), len(fb))
    if n == 0:
        return (None, None, None)
    rng = random.Random(seed)
    ds = []
    for _ in range(N_BOOT):
        idx = [rng.randrange(n) for _ in range(n)]
        ds.append(sum(fa[i] for i in idx) / n - sum(fb[i] for i in idx) / n)
    ds.sort()
    d = sum(fa[:n]) / n - sum(fb[:n]) / n
    return (d, ds[int(0.025 * N_BOOT)], ds[int(0.975 * N_BOOT)])

def summarize(r):
    """Pure read of a run_life result: endpoints for docs/1151 s2."""
    edges = r["edges"]
    cond = [e for e in edges if e["when"]]
    weak, strong = classify(edges)
    return {"eligible": r["eligible"], "steps": r["steps"],
            "n_fit_fed": r["steps"] + r["n_probe"],
            "D_cond_edges": len(cond),
            "n_edges": len(edges),
            "weak": int(weak), "strong": int(strong),
            "validation_len": r["validation_len"],
            "revise_entries": r["revise_entries"]}


def endpoint(fa, fb, th, rel):
    """Paired bootstrap; rel=True uses a relative-magnitude threshold."""
    pairs = [(a, b) for a, b in zip(fa, fb) if a is not None and b is not None]
    if not pairs:
        return {"n_paired": 0, "delta": None, "ci": [None, None], "ok": False}
    xa = [float(a) for a, _ in pairs]
    xb = [float(b) for _, b in pairs]
    d, lo, hi = boot_delta(xa, xb)
    ma, mb = sum(xa) / len(xa), sum(xb) / len(xb)
    sig = (lo is not None and (lo > 0 or hi < 0))
    mag = (ma > 0 and abs(d) / ma >= th) if rel else (abs(d) >= th)
    return {"n_paired": len(pairs), "mean_a": ma, "mean_b": mb, "delta": d,
            "rel": (d / ma if ma > 0 else None), "ci": [lo, hi],
            "ok": bool(sig and mag)}


def main():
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
                           ("B_minus_A", "B_fullreset", "A_noreset"),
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

    # docs/1188 s2: E1 = B_fullreset - A ; E2 = C_selective - A
    def sig_any(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return bool(d["ok"] or s["ok"])
    e1_harm, e2_harm = worse("B_minus_A"), worse("C_minus_A")
    e1_pos, e2_pos = better("B_minus_A"), better("C_minus_A")
    e1_sig, e2_sig = sig_any("B_minus_A"), sig_any("C_minus_A")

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
    elif e1_harm and e2_harm:
        verdict = "stage32b_disposal_harm_replicated"
    elif e1_harm or e2_harm:
        verdict = "stage32b_partial_harm_replicated"
    elif e1_pos or e2_pos:
        verdict = "stage32b_direction_reversed"
    elif not e1_sig and not e2_sig:
        verdict = "stage32b_harm_not_replicated"
    else:
        verdict = "stage32b_mixed_or_small"

    payload = {"probe": "stage32b_disposal_replicate", "prereg": "docs/1188",
               "verdict": verdict, "verdict_tree": "docs/1188 s2 first match frozen",
               "first_band": 2254100,
               "replication_note": "PURE replication: only the seed band changed; "
                                   "10 mechanism functions byte-identical to stage32 "
                                   "(AST verified); NO parameter tuned",
               "why": "closing a route on a SINGLE-BAND negative is the same discipline "
                      "error as claiming success on a single-band positive (hard rule 3)",
               "endpoints": {"E1": "B_fullreset - A_noreset (Stage31 claim)",
                             "E2": "C_selective - A_noreset (Stage32 claim)"},
               "first_band_readings": {"E1_D": -4.875, "E2_D": -4.34375,
                                       "E1_strong_pp": -59.375, "E2_strong_pp": -43.75},
               "replication_flags": {"E1_harm": e1_harm, "E2_harm": e2_harm,
                                     "E1_positive": e1_pos, "E2_positive": e2_pos,
                                     "E1_significant": e1_sig, "E2_significant": e2_sig},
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
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
