"""docs/1141 Stage22: polarity-neutral criterion (weak/strong) with chain scope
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
excluding zero.  Verdict tree frozen docs/1141 s3.  Refuses overwrite.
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

PREREG = ROOT / "docs" / ("1141_预注册_Stage22_候选提出与回滚计数_区分被回滚与未提出_"
                          "带2230100.md")
OUT = ROOT / "results" / "stage22_candidate_ledger_2230100_20261114.json"
BAND = 2_230_100
STRIDE = D.PHASE_STRIDE
LEARN_N = 30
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


class LifeAgent(CertTTLAgent):
    name = "candidate_ledger_stage22"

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
        key = f"{self.mode}:{self.seed}:{tag}:{step}"
        self.anchors.add(key)
        tr = Transition(pre, action, post, dict(info), Anchor(key, step, key))
        if self.mode == "holdout":
            self.learner.observe_validation(tr)
        elif self.mode == "self":
            self.learner.observe_fit(tr)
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
    jk = {}
    jr = {}
    for e in learner.journal:
        jk[e["kind"]] = jk.get(e["kind"], 0) + 1
        if e["kind"] == "rollback":
            key = str(e.get("reason", ""))[:40]
            jr[key] = jr.get(key, 0) + 1
    n_scored = jk.get("accept", 0) + jk.get("rollback", 0)
    return {"family": fam, "seed": seed, "mode": mode,
            "journal_kinds": jk, "rollback_reasons": jr,
            "n_candidates_scored": n_scored,
            "n_accept": jk.get("accept", 0), "n_rollback": jk.get("rollback", 0),
            "accept_rate": (jk.get("accept", 0) / n_scored) if n_scored else None,
            "n_refutations": len(learner.refutations),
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


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1141 on disk first"
    t0 = time.time()

    # C-device
    lsc = ChainLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"]}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage22", "prereg": "docs/1141",
                                   "verdict": "device_selfcheck_failed_refused",
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    arms = {"self_val": {}, "holdout_val": {}}
    leak_total = 0
    rows = []
    for fam in FAMS:
        # arm S: per-life learner, same-life validation
        s_rows = []
        for seed in range(LEARN_N):
            l = ChainLearner(vocabulary="full")
            s_rows.append(run_life(fam, seed, l, "self"))
        # arm H: holdout transitions collected once, replayed into fresh learner
        ho_anchors = set()
        lho = ChainLearner(vocabulary="full")
        ho_rows = []
        for k in range(HOLDOUT_N):
            r = run_life(fam, HOLDOUT_SEED0 + k, lho, "holdout")
            ho_anchors |= set(r["anchors"])
            ho_rows.append({k2: v for k2, v in r.items() if k2 != "anchors"})
        ho_tape = list(lho.validation)
        h_rows = []
        for seed in range(LEARN_N):
            l = ChainLearner(vocabulary="full")
            for tr in ho_tape:
                l.observe_validation(tr)
            r = run_life(fam, seed, l, "learn")
            leak_total += len(ho_anchors & set(r["anchors"]))
            h_rows.append({k2: v for k2, v in r.items() if k2 != "anchors"})
            rows.append({"family": fam, "seed": seed,
                         "self": {k2: v for k2, v in s_rows[seed].items() if k2 != "anchors"},
                         "holdout": {k2: v for k2, v in r.items() if k2 != "anchors"}})
        for arm, rr in (("self_val", s_rows), ("holdout_val", h_rows)):
            el = [r for r in rr if r["eligible"]]
            w = [1 if classify(r["edges"])[0] else 0 for r in el]
            s = [1 if classify(r["edges"])[1] else 0 for r in el]
            wr, wlo, whi = boot_rate(w)
            sr_, slo, shi = boot_rate(s)
            arms[arm][fam] = {"n_learn": len(rr), "n_eligible": len(el),
                              "weak_n": sum(w), "weak_rate": wr,
                              "weak_ci": [wlo, whi],
                              "strong_n": sum(s), "strong_rate": sr_,
                              "strong_ci": [slo, shi]}
        arms["self_val"].setdefault("_holdout_meta", {})[fam] = {
            "n_holdout": HOLDOUT_N, "holdout_transitions": len(ho_tape)}

    # pooled per arm
    pooled = {}
    for arm in arms:
        el_all = []
        for fam in FAMS:
            el_all += [r for r in rows
                       if r["family"] == fam]
        break
    for arm, key in (("self_val", "self"), ("holdout_val", "holdout")):
        el = [r[key] for r in rows if r[key]["eligible"]]
        w = [1 if classify(r["edges"])[0] else 0 for r in el]
        s = [1 if classify(r["edges"])[1] else 0 for r in el]
        wr, wlo, whi = boot_rate(w)
        sr_, slo, shi = boot_rate(s)
        pooled[arm] = {"n_eligible": len(el), "weak_n": sum(w), "weak_rate": wr,
                       "weak_ci": [wlo, whi], "strong_n": sum(s),
                       "strong_rate": sr_, "strong_ci": [slo, shi]}

    # deltas per family (paired by seed order)
    deltas = {}
    for fam in FAMS:
        fr = [r for r in rows if r["family"] == fam and r["self"]["eligible"]
              and r["holdout"]["eligible"]]
        ws = [1 if classify(r["self"]["edges"])[0] else 0 for r in fr]
        wh = [1 if classify(r["holdout"]["edges"])[0] else 0 for r in fr]
        d, lo, hi = boot_delta(ws, wh)
        deltas[fam] = {"n_paired": len(fr), "weak_delta": d, "weak_ci": [lo, hi],
                       "material": bool(d is not None and abs(d) >= DELTA_PP
                                        and (lo > 0 or hi < 0))}
    allp = [r for r in rows if r["self"]["eligible"] and r["holdout"]["eligible"]]
    ws = [1 if classify(r["self"]["edges"])[0] else 0 for r in allp]
    wh = [1 if classify(r["holdout"]["edges"])[0] else 0 for r in allp]
    pd, plo, phi = boot_delta(ws, wh)
    pooled_delta = {"n_paired": len(allp), "weak_delta": pd, "weak_ci": [plo, phi],
                    "material": bool(pd is not None and abs(pd) >= DELTA_PP
                                     and (plo > 0 or phi < 0))}

    # candidate ledger aggregation (docs/1141)
    ledger = {}
    for arm, key in (("self_val", "self"), ("holdout_val", "holdout")):
        rs = [r[key] for r in rows]
        el = [r[key] for r in rows if r[key]["eligible"]]
        sc = sum(r["n_candidates_scored"] for r in rs)
        ac = sum(r["n_accept"] for r in rs)
        rb = sum(r["n_rollback"] for r in rs)
        rf = sum(r["n_refutations"] for r in rs)
        reasons = {}
        for r in rs:
            for k2, v2 in r["rollback_reasons"].items():
                reasons[k2] = reasons.get(k2, 0) + v2
        ledger[arm] = {"n_lives": len(rs), "n_eligible": len(el),
                       "scored_total": sc, "accept_total": ac,
                       "rollback_total": rb, "refutations_total": rf,
                       "accept_rate": (ac / sc) if sc else None,
                       "rollback_reasons": reasons,
                       "by_family": {}}
        for fam in FAMS:
            fr = [r[key] for r in rows if r["family"] == fam]
            fsc = sum(r["n_candidates_scored"] for r in fr)
            fac = sum(r["n_accept"] for r in fr)
            ledger[arm]["by_family"][fam] = {
                "scored": fsc, "accept": fac, "rollback": fsc - fac,
                "refutations": sum(r["n_refutations"] for r in fr),
                "accept_rate": (fac / fsc) if fsc else None}
    s_sc = ledger["self_val"]["scored_total"]
    h_sc = ledger["holdout_val"]["scored_total"]
    s_ar = ledger["self_val"]["accept_rate"]
    h_ar = ledger["holdout_val"]["accept_rate"]
    scored_ratio = (h_sc / s_sc) if s_sc else None
    accept_drop = (s_ar - h_ar) if (s_ar is not None and h_ar is not None) else None
    ledger["contrast"] = {"scored_ratio_holdout_over_self": scored_ratio,
                          "accept_rate_drop": accept_drop}

    # strong endpoint deltas (docs/1141: the tested endpoint is strong)
    strong_deltas = {}
    for fam in FAMS:
        fr = [r for r in rows if r["family"] == fam and r["self"]["eligible"]
              and r["holdout"]["eligible"]]
        ss = [1 if classify(r["self"]["edges"])[1] else 0 for r in fr]
        sh = [1 if classify(r["holdout"]["edges"])[1] else 0 for r in fr]
        d, lo, hi = boot_delta(ss, sh)
        strong_deltas[fam] = {"n_paired": len(fr), "strong_delta": d,
                              "strong_ci": [lo, hi],
                              "material": bool(d is not None and abs(d) >= DELTA_PP
                                               and (lo > 0 or hi < 0))}
    sp = [r for r in rows if r["self"]["eligible"] and r["holdout"]["eligible"]]
    ss = [1 if classify(r["self"]["edges"])[1] else 0 for r in sp]
    sh = [1 if classify(r["holdout"]["edges"])[1] else 0 for r in sp]
    sd, slo, shi = boot_delta(ss, sh)
    strong_pooled_delta = {"n_paired": len(sp), "strong_delta": sd,
                           "strong_ci": [slo, shi],
                           "material": bool(sd is not None and abs(sd) >= DELTA_PP
                                            and (slo > 0 or shi < 0))}

    # C0 probe non-invasive
    c0_bad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        a = run_life(FAMS[0], seed, l1, "self", probe=True)
        l2 = ChainLearner(vocabulary="full")
        b = run_life(FAMS[0], seed, l2, "self", probe=False)
        if (a["alive"], a["steps"]) != (b["alive"], b["steps"]):
            c0_bad.append(seed)

    zbad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        r1 = run_life(FAMS[0], seed, l1, "self")
        l2 = ChainLearner(vocabulary="full")
        r2 = run_life(FAMS[0], seed, l2, "self")
        if (r1["alive"], r1["steps"], r1["edges"]) != (r2["alive"], r2["steps"], r2["edges"]):
            zbad.append(seed)

    c2 = all(pooled[a]["n_eligible"] > 0 for a in pooled)
    gates = {"C_device": {"pass": dev_ok, **dev},
             "C_leak": {"pass": leak_total == 0, "leak_total": leak_total},
             "C0_noninvasive": {"pass": not c0_bad, "bad": c0_bad},
             "C2_eligible": {"pass": c2},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif not c2:
        verdict = "no_eligible_lives_zero_information"
    elif (scored_ratio is not None and scored_ratio >= 0.8
          and accept_drop is not None and accept_drop >= 0.15):
        verdict = "stage22_rollback_dominant"
    elif scored_ratio is not None and scored_ratio < 0.5:
        verdict = "stage22_proposal_starved"
    else:
        verdict = "stage22_mixed_or_intermediate"

    payload = {"probe": "stage22_candidate_ledger", "prereg": "docs/1141",
               "verdict": verdict, "verdict_tree": "docs/1141 s3 first match frozen",
               "band": BAND, "stride": STRIDE, "learn_n": LEARN_N,
               "holdout_n": HOLDOUT_N, "n_boot": N_BOOT, "delta_pp": DELTA_PP,
               "src_modified": False, "device_modified": False,
               "scope": "per-life learner in BOTH arms (single-variable design)",
               "criterion": "polarity-neutral; weak=root vs conditional opposite "
                            "sign; strong=both signs conditional; span excluded",
               "resource": "free mem 12.66GB -> workers<=4, affinity 0xFFFF, single sequential "
                           "process, BelowNormal priority",
               "declared_cost": "holdout transitions collected once per family and "
                                "replayed into each fresh per-life learner; shared "
                                "holdout sample may narrow arm-H CI",
               "gates": gates, "per_arm_family": {a: arms[a] for a in arms},
               "pooled": pooled, "deltas_by_family": deltas,
               "pooled_delta": pooled_delta,
               "strong_deltas_by_family": strong_deltas,
               "strong_pooled_delta": strong_pooled_delta,
               "candidate_ledger": ledger,
               "tested_endpoint": "candidate ledger (docs/1141); strong/weak side evidence",
               "ledger_limits": "rollback includes region-conflict rebases; "
                                "pending-but-unscored candidates not countable",
               "learn_n_note": "30 per family (vs 20 in stage19/19b) for resolution",
               "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C-leak:", leak_total == 0, "C0:", not c0_bad, "C2:", c2, "zero:", not zbad)
    for arm in pooled:
        p = pooled[arm]
        print(f"{arm}: eligible {p['n_eligible']}, weak {p['weak_n']} "
              f"rate {p['weak_rate']} CI {p['weak_ci']}, strong {p['strong_n']} "
              f"rate {p['strong_rate']}")
    print("pooled weak delta (side evidence):", pooled_delta)
    print("LEDGER contrast:", ledger["contrast"])
    for arm in ("self_val", "holdout_val"):
        L = ledger[arm]
        print(f"  {arm}: scored {L['scored_total']} accept {L['accept_total']} "
              f"rollback {L['rollback_total']} accept_rate {L['accept_rate']} "
              f"refutations {L['refutations_total']}")
        print(f"     reasons: {L['rollback_reasons']}")
    print("STRONG pooled delta (side evidence):", strong_pooled_delta)
    for fam, d in strong_deltas.items():
        print(f"  strong {fam}: {d}")
    for fam, d in deltas.items():
        print(f"  {fam}: {d}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())