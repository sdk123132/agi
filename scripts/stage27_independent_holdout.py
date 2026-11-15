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
from viability_agi.chain.types import Anchor  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402
import multitrig1039_device as D  # noqa: E402

PREREG = ROOT / "docs" / ("1162_预注册_Stage27_留出样本独立化_每学习命独立采集_"
                          "直测共享是否压窄CI_带2240100.md")
OUT = ROOT / "results" / "stage27_independent_holdout_2240100_20261114.json"
BAND = 2_240_100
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
CONDS = ("S600", "H600S", "H600I")
IND_HOLDOUT_N = 6
IND_SEED0 = 200
PP_TH = 0.15
REL_TH = 0.20
DC_TH = 1.0


class LifeAgent(CertTTLAgent):
    name = "independent_holdout_stage27"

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

    def act(self, obs):
        self._prev = obs
        return super().act(obs)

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

class DiagLearner(ChainLearner):
    """OBSERVE-ONLY wrapper (docs/1153 s2): record rank components per candidate.

    It calls the original revise() unchanged and only READS what that call
    already computed.  It never touches self.chain, self._pending decisions, or
    the returned entries.  Gate C-obs verifies edges are bit-identical to the
    unwrapped learner.
    """

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.comp_rows = []

    def revise(self):
        # snapshot pending BEFORE super() clears it (learn.py:368)
        pending = list(self._pending)
        kinds = {}
        for c in pending:
            kinds[id(c)] = c.kind
        n_before = len(self.journal)
        entries = super().revise()
        # entries returned by this call are exactly the new journal tail
        for e in entries:
            if e.get("proposed") is None or e.get("incumbent") is None:
                continue
            inc, pro = e["incumbent"], e["proposed"]
            desc = e.get("candidate", "")
            kind = "split" if desc.startswith("split") else (
                "widen" if desc.startswith("widen") else "other")
            self.comp_rows.append({
                "kind": kind,
                "accepted": e.get("kind") == "accept",
                "val_len": e.get("validation_transitions"),
                "d_correct": pro["correct"] - inc["correct"],
                "d_errors": pro["errors"] - inc["errors"],
                "d_coverage": pro["coverage"] - inc["coverage"],
                "d_width": round(pro["width"] - inc["width"], 6),
                "inc_correct": inc["correct"], "inc_errors": inc["errors"],
            })
        return entries


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1162 on disk first"
    t0 = time.time()

    lsc = DiagLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"],
           "comp_rows": len(lsc.comp_rows)}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage27", "prereg": "docs/1162",
                                   "verdict": "device_selfcheck_failed_refused",
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    leak_total = 0
    rows = []
    meta = {}
    val_short = []
    for fam in FAMS:
        # shared holdout pool (the 1154/1158 design)
        ho_anchors = set()
        lho = ChainLearner(vocabulary="full")
        for k in range(HOLDOUT_N):
            r = run_life(fam, HOLDOUT_SEED0 + k, lho, "holdout")
            ho_anchors |= set(r["anchors"])
        shared_tape = list(lho.validation)
        # independent holdout pools: one FRESH sample per learn life
        ind_tapes, ind_anchors = {}, {}
        for seed in range(LEARN_N):
            li = ChainLearner(vocabulary="full")
            anch = set()
            for k in range(IND_HOLDOUT_N):
                hs = IND_SEED0 + seed * IND_HOLDOUT_N + k
                r = run_life(fam, hs, li, "holdout")
                anch |= set(r["anchors"])
            ind_tapes[seed] = list(li.validation)
            ind_anchors[seed] = anch
        meta[fam] = {"shared_pool": len(shared_tape),
                     "ind_pool_min": min(len(t) for t in ind_tapes.values()),
                     "ind_pool_max": max(len(t) for t in ind_tapes.values()),
                     "ind_holdout_lives_per_learn": IND_HOLDOUT_N}
        for seed in range(LEARN_N):
            rec = {"family": fam, "seed": seed}
            for cond in CONDS:
                l = DiagLearner(vocabulary="full")
                if cond == "S600":
                    r = run_life(fam, seed, l, "self600")
                else:
                    tape = shared_tape if cond == "H600S" else ind_tapes[seed]
                    anch = ho_anchors if cond == "H600S" else ind_anchors[seed]
                    for tr in tape[:VAL_CAP_MED]:
                        l.observe_validation(tr)
                    r = run_life(fam, seed, l, "learn")
                    leak_total += len(anch & set(r["anchors"]))
                s = summarize(r)
                if cond != "S600" and s["validation_len"] < VAL_CAP_MED:
                    val_short.append({"family": fam, "seed": seed, "cond": cond,
                                      "validation_len": s["validation_len"]})
                comps = l.comp_rows
                sp = [c for c in comps if c["kind"] == "split"]
                s["n_split"] = len(sp)
                s["n_split_accept"] = sum(1 for c in sp if c["accepted"])
                s["accept_rate"] = (s["n_split_accept"] / len(sp)) if sp else None
                s["split_mean_d_correct"] = (sum(c["d_correct"] for c in sp) / len(sp)
                                             if sp else None)
                s["comps"] = comps
                rec[cond] = s
            rows.append(rec)

    def block(rs):
        el = [r for r in rs if all(r[c]["eligible"] for c in CONDS)]
        out = {"n_paired_eligible": len(el)}
        for c in CONDS:
            sp_tot = sum(r[c]["n_split"] for r in el)
            acc_tot = sum(r[c]["n_split_accept"] for r in el)
            acc = [x for r in el for x in r[c]["comps"]
                   if x["kind"] == "split" and x["accepted"]]
            rol = [x for r in el for x in r[c]["comps"]
                   if x["kind"] == "split" and not x["accepted"]]
            out[c] = {"n_split_total": sp_tot, "n_split_accept": acc_tot,
                      "pooled_accept_rate": (acc_tot / sp_tot if sp_tot else None),
                      "D_mean": (sum(r[c]["D_cond_edges"] for r in el) / len(el)
                                 if el else None),
                      "val_len_min": min((r[c]["validation_len"] for r in el), default=None),
                      "accepted_mean_d_correct": (sum(x["d_correct"] for x in acc) / len(acc)
                                                  if acc else None),
                      "rolledback_mean_d_correct": (sum(x["d_correct"] for x in rol) / len(rol)
                                                    if rol else None)}
        pr = [r for r in el if all(r[c]["n_split"] > 0 for c in CONDS)]
        out["n_paired_with_split"] = len(pr)

        def cmp(a, b, key, th, rel):
            return endpoint([r[a][key] for r in pr], [r[b][key] for r in pr], th, rel)

        out["A_S_vs_independent"] = cmp("S600", "H600I", "accept_rate", REL_TH, True)
        out["B_S_vs_shared"] = cmp("S600", "H600S", "accept_rate", REL_TH, True)
        out["A_mean_d_correct"] = cmp("S600", "H600I", "split_mean_d_correct", DC_TH, False)
        out["B_mean_d_correct"] = cmp("S600", "H600S", "split_mean_d_correct", DC_TH, False)
        wa = out["A_S_vs_independent"]["ci"]
        wb = out["B_S_vs_shared"]["ci"]
        out["ci_width_A"] = (wa[1] - wa[0]) if None not in wa else None
        out["ci_width_B"] = (wb[1] - wb[0]) if None not in wb else None
        out["ci_width_ratio_A_over_B"] = (out["ci_width_A"] / out["ci_width_B"]
                                          if out["ci_width_B"] else None)
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

    obs_bad = []
    for seed in range(5):
        l1 = DiagLearner(vocabulary="full")
        a = run_life(FAMS[0], seed, l1, "self600")
        l2 = ChainLearner(vocabulary="full")
        b = run_life(FAMS[0], seed, l2, "self600")
        if (a["alive"], a["steps"], a["edges"]) != (b["alive"], b["steps"], b["edges"]):
            obs_bad.append(seed)
    zbad = []
    for seed in range(5):
        l1 = DiagLearner(vocabulary="full")
        r1 = run_life(FAMS[0], seed, l1, "self600")
        l2 = DiagLearner(vocabulary="full")
        r2 = run_life(FAMS[0], seed, l2, "self600")
        if (r1["alive"], r1["steps"], r1["edges"]) != (r2["alive"], r2["steps"], r2["edges"]):
            zbad.append(seed)

    sp_ok = all(pooled[c]["n_split_total"] >= 30 for c in CONDS)
    gates = {"C_device": {"pass": dev_ok, **dev},
             "C_leak": {"pass": leak_total == 0, "leak_total": leak_total},
             "C_obs_noninvasive": {"pass": not obs_bad, "bad": obs_bad},
             "C_val_cap_reached": {"pass": not val_short, "n_short": len(val_short),
                                   "examples": val_short[:5]},
             "C_split_present": {"pass": sp_ok},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    A, B = pooled["A_S_vs_independent"], pooled["B_S_vs_shared"]
    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refused"
    elif obs_bad:
        verdict = "observation_invasive_refused"
    elif val_short:
        verdict = "validation_cap_not_reached_refused"
    elif not sp_ok:
        verdict = "no_split_candidates_zero_information"
    elif A["ok"] and A["delta"] > 0:
        verdict = "stage27_independent_holdout_replicated"
    elif A["ok"] and A["delta"] < 0:
        verdict = "stage27_direction_reversed"
    elif A["ci"][0] is not None and (A["ci"][0] > 0 or A["ci"][1] < 0):
        verdict = "stage27_gap_significant_but_small"
    elif B["ok"]:
        verdict = "stage27_gap_depends_on_shared_sample"
    else:
        verdict = "stage27_not_replicated_under_independence"

    payload = {"probe": "stage27_independent_holdout", "prereg": "docs/1162",
               "verdict": verdict, "verdict_tree": "docs/1162 s3 first match frozen",
               "band": BAND, "learn_n": LEARN_N, "holdout_n_shared": HOLDOUT_N,
               "holdout_n_independent_per_learn": IND_HOLDOUT_N,
               "independent_seed_range": [IND_SEED0, IND_SEED0 + LEARN_N * IND_HOLDOUT_N - 1],
               "n_boot": N_BOOT, "rel_threshold": REL_TH, "dc_threshold": DC_TH,
               "conditions": CONDS,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "act/_feed/learn_step/run_life/classify/boot_rate/"
                                   "boot_delta/summarize/endpoint/revise byte-identical "
                                   "to stage26b (AST verified by _mk_stage27.py)",
               "question": "does SHARING the holdout sample narrow the CI? (declared cost "
                           "for ten rounds, never tested until now)",
               "primary_endpoint": "life-level split ACCEPT RATE, relative 20% threshold "
                                   "(SAME as docs/1158, not newly invented)",
               "ci_width_ratio": "width(S vs independent) / width(S vs shared); >1 means "
                                 "independence widens the CI, i.e. the shared CI was narrow",
               "resource": "free mem 12.26GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "single band; independent pools use 6 lives vs shared 10 "
                                "(both capped at 600 transitions, C-val enforced); "
                                "this is a WITHIN-BAND three-condition contrast, NOT a "
                                "third independent band; two bands established != causality",
               "gates": gates, "holdout_meta": meta,
               "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C-leak:", leak_total == 0, "C-obs:", not obs_bad, "C-val:", not val_short,
          "split_ok:", sp_ok, "zero:", not zbad)
    print("meta:", json.dumps(meta, ensure_ascii=False))
    print("paired eligible:", pooled["n_paired_eligible"],
          "with split:", pooled["n_paired_with_split"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: split={v['n_split_total']} accept={v['n_split_accept']} "
              f"pooled_rate={v['pooled_accept_rate']} D_mean={v['D_mean']} "
              f"val_min={v['val_len_min']}")
    print("  A (S vs INDEPENDENT):", A)
    print("  B (S vs SHARED):", B)
    print("  CI width A/B/ratio:", pooled["ci_width_A"], pooled["ci_width_B"],
          pooled["ci_width_ratio_A_over_B"])
    print("  A mean_d_correct:", pooled["A_mean_d_correct"])
    print("  B mean_d_correct:", pooled["B_mean_d_correct"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
