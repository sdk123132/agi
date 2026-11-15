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

PREREG = ROOT / "docs" / ("1174_预注册_Stage25b_规模效应与饱和独立带复现_判词含双向与无差异_"
                          "机制冻结_带2250100.md")
OUT = ROOT / "results" / "stage25b_dose_replicate_2250100_20261114.json"
BAND = 2_250_100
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
CONDS = ("S150", "S600", "H150", "H600")


class LifeAgent(CertTTLAgent):
    name = "dose_replicate_stage25b"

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


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1151 on disk first"
    t0 = time.time()

    lsc = ChainLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"]}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage25", "prereg": "docs/1151",
                                   "verdict": "device_selfcheck_failed_refused",
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    leak_total = 0
    rows = []
    meta = {}
    for fam in FAMS:
        ho_anchors = set()
        lho = ChainLearner(vocabulary="full")
        for k in range(HOLDOUT_N):
            r = run_life(fam, HOLDOUT_SEED0 + k, lho, "holdout")
            ho_anchors |= set(r["anchors"])
        ho_tape = list(lho.validation)
        meta[fam] = {"holdout_pool": len(ho_tape), "n_holdout": HOLDOUT_N}
        for seed in range(LEARN_N):
            rec = {"family": fam, "seed": seed}
            for cond in CONDS:
                l = ChainLearner(vocabulary="full")
                if cond == "S150":
                    r = run_life(fam, seed, l, "self150")
                elif cond == "S600":
                    r = run_life(fam, seed, l, "self600")
                else:
                    cap = VAL_CAP_SMALL if cond == "H150" else VAL_CAP_MED
                    for tr in ho_tape[:cap]:
                        l.observe_validation(tr)
                    r = run_life(fam, seed, l, "learn")
                    leak_total += len(ho_anchors & set(r["anchors"]))
                rec[cond] = summarize(r)
            rows.append(rec)

    def block(rs):
        el = [r for r in rs if all(r[c]["eligible"] for c in CONDS)]
        out = {"n_paired_eligible": len(el)}
        for c in CONDS:
            ds = [r[c]["D_cond_edges"] for r in el]
            st = [r[c]["strong"] for r in el]
            wk = [r[c]["weak"] for r in el]
            rate, rlo, rhi = boot_rate(st)
            out[c] = {"D_mean": (sum(ds) / len(ds) if ds else None),
                      "D_total": sum(ds),
                      "zero_cond_lives": sum(1 for d in ds if d == 0),
                      "strong_n": sum(st), "strong_rate": rate,
                      "strong_ci": [rlo, rhi], "weak_n": sum(wk),
                      "fit_fed_total": sum(r[c]["n_fit_fed"] for r in el),
                      "val_len_mean": (sum(r[c]["validation_len"] for r in el) / len(el)
                                       if el else None)}
        pairs = [("size_within_S", "S150", "S600"), ("size_within_H", "H150", "H600"),
                 ("source_at_150", "S150", "H150"), ("source_at_600", "S600", "H600")]
        for name, a, b in pairs:
            out[name] = {
                "D": endpoint([r[a]["D_cond_edges"] for r in el],
                              [r[b]["D_cond_edges"] for r in el], D_REL_TH, True),
                "strong": endpoint([r[a]["strong"] for r in el],
                                   [r[b]["strong"] for r in el], DELTA_PP, False)}
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

    # C-fit: the fit evidence stream must be identical across all four conditions
    fit_bad = []
    for r in rows:
        vals = {r[c]["n_fit_fed"] for c in CONDS}
        if len(vals) != 1:
            fit_bad.append({"family": r["family"], "seed": r["seed"],
                            **{c: r[c]["n_fit_fed"] for c in CONDS}})

    c0_bad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        a = run_life(FAMS[0], seed, l1, "self600", probe=True)
        l2 = ChainLearner(vocabulary="full")
        b = run_life(FAMS[0], seed, l2, "self600", probe=False)
        if (a["alive"], a["steps"]) != (b["alive"], b["steps"]):
            c0_bad.append(seed)
    zbad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        r1 = run_life(FAMS[0], seed, l1, "self600")
        l2 = ChainLearner(vocabulary="full")
        r2 = run_life(FAMS[0], seed, l2, "self600")
        if (r1["alive"], r1["steps"], r1["edges"]) != (r2["alive"], r2["steps"], r2["edges"]):
            zbad.append(seed)

    c2 = pooled["n_paired_eligible"] > 0
    gates = {"C_device": {"pass": dev_ok, **dev},
             "C_leak": {"pass": leak_total == 0, "leak_total": leak_total},
             "C0_noninvasive": {"pass": not c0_bad, "bad": c0_bad},
             "C_fit_identical": {"pass": not fit_bad, "n_bad": len(fit_bad),
                                 "examples": fit_bad[:5]},
             "C2_eligible": {"pass": c2},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    # docs/1174 s2: BOTH directions + no-difference + floor.
    # First-band direction was delta<0 (small validation set -> FEWER cond edges).
    def sig(blk):
        e = blk["D"]
        return bool(e["ok"])

    def same_dir(blk):
        e = blk["D"]
        return e["delta"] is not None and e["delta"] < 0

    def opp_dir(blk):
        e = blk["D"]
        return e["delta"] is not None and e["delta"] > 0

    S_blk, H_blk = pooled["size_within_S"], pooled["size_within_H"]
    s_sig, h_sig = sig(S_blk), sig(H_blk)
    s_same, h_same = same_dir(S_blk), same_dir(H_blk)
    s_opp, h_opp = opp_dir(S_blk), opp_dir(H_blk)

    # saturation: identical final chains between H150 and H600, per family
    sat = {}
    for fam in FAMS:
        fr = [r for r in rows if r["family"] == fam
              and all(r[c]["eligible"] for c in CONDS)]
        same = sum(1 for r in fr
                   if (r["H150"]["D_cond_edges"], r["H150"]["n_edges"], r["H150"]["strong"])
                   == (r["H600"]["D_cond_edges"], r["H600"]["n_edges"], r["H600"]["strong"]))
        floor = any(sum(1 for r in fr if r[c]["D_cond_edges"] == 0) > 0.8 * len(fr)
                    for c in ("H150", "H600")) if fr else False
        frac = (same / len(fr)) if fr else None
        tag = ("floor_warning" if floor else
               "saturation_replicated" if frac is not None and frac >= 0.8 else
               "saturation_not_replicated" if frac is not None and frac <= 0.2 else
               "saturation_partial")
        sat[fam] = {"n_paired": len(fr), "n_identical": same, "frac": frac,
                    "floor": floor, "tag": tag}

    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif fit_bad:
        verdict = "fit_stream_diverged_refused"
    elif not c2:
        verdict = "no_eligible_lives_zero_information"
    elif (s_sig and s_same) and (h_sig and h_same):
        verdict = "stage25b_size_effect_replicated"
    elif (s_sig and s_same) or (h_sig and h_same):
        verdict = "stage25b_size_effect_partial"
    elif (s_sig and s_opp) or (h_sig and h_opp):
        verdict = "stage25b_size_effect_reversed"
    elif not s_sig and not h_sig:
        verdict = "stage25b_size_effect_not_replicated"
    else:
        verdict = "stage25b_size_effect_small_or_mixed"

    payload = {"probe": "stage25b_dose_replicate", "prereg": "docs/1174",
               "verdict": verdict, "verdict_tree": "docs/1174 s2 first match frozen",
               "first_band": 2234100,
               "replication_note": "PURE replication: only the seed band changed; "
                                   "10 mechanism functions byte-identical to stage25 "
                                   "(AST verified by _mk_stage25b.py)",
               "first_band_readings": {"size_within_S_rel": -0.430,
                                       "size_within_H_rel": -0.194,
                                       "short6_saturation": "19/19 identical",
                                       "sparse8_saturation": "1/14 identical"},
               "verdict_design": "BOTH directions + no-difference + floor warning "
                                 "(lesson from four earlier criterion defects)",
               "saturation": sat,
               "band": BAND, "stride": STRIDE, "learn_n": LEARN_N,
               "holdout_n": HOLDOUT_N, "n_boot": N_BOOT,
               "val_cap_small": VAL_CAP_SMALL, "val_cap_med": VAL_CAP_MED,
               "d_rel_threshold": D_REL_TH, "strong_pp_threshold": DELTA_PP,
               "conditions": CONDS,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "__init__/act/learn_step/run_life/classify/boot_* "
                                   "byte-identical to stage20 (AST verified); "
                                   "_feed is the ONLY rewritten method (validation cap)",
               "hypothesis": "H-size (docs/1150): rank uses ABSOLUTE counts, so a larger "
                             "validation set accumulates more errors for a split child "
                             "fitted to one counterexample -> more rollbacks -> fewer "
                             "conditional edges",
               "design": "orthogonal: source fixed -> vary size; size fixed -> vary source",
               "resource": "free mem 12.38GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "holdout sample shared across learn lives (CI may be "
                                "narrow; unresolved 8 rounds); S150 freezing alters "
                                "same-life scoring timing by design; single band",
               "gates": gates, "holdout_meta": meta,
               "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C-leak:", leak_total == 0, "C0:", not c0_bad, "C-fit:", not fit_bad,
          "C2:", c2, "zero:", not zbad)
    print("paired eligible:", pooled["n_paired_eligible"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: D_mean={v['D_mean']} D_total={v['D_total']} "
              f"zero={v['zero_cond_lives']} strong={v['strong_n']} "
              f"rate={v['strong_rate']} val_len={v['val_len_mean']}")
    for k in ("size_within_S", "size_within_H", "source_at_150", "source_at_600"):
        print(f"  {k}: D={pooled[k]['D']}")
        print(f"      strong={pooled[k]['strong']}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
