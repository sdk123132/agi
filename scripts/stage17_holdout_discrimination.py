"""docs/1130 Stage17: cross-life held-out discrimination test.

scripts-layer only (src/ and the device read-only).

Stage16 (docs/1129) fed BOTH fit and validation from the SAME life, so candidates
were scored on the very distribution they were induced from (optimistic).  Here
the wiring is split into two phases per family:

  holdout phase : HOLDOUT_N lives (seeds 100..109) feed ONLY observe_validation.
  learn phase   : LEARN_N lives (seeds 0..19) feed ONLY observe_fit; revise()
                  scores candidates on the held-out lives.

Seeds are disjoint; C-leak asserts the anchor sets do not intersect.  The
criterion is unchanged from docs/1128: among eligible learn lives (both positive
and empty forage evidence), discrimination requires positive edges AND negative
edges whose `when` is NON-EMPTY (conditional split); intervals widened across
zero do NOT count.

Gates: C-device self-check, C-leak, C0 non-invasive probe, C1' conditional split,
C2 eligible exists, G zero drift.  Verdict tree frozen docs/1130 s3.
Refuses overwrite.
"""
from __future__ import annotations

import copy
import io
import json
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

PREREG = ROOT / "docs" / ("1130_预注册_Stage17_跨命留出判别_去同命自验证乐观偏差_"
                          "带2218100.md")
OUT = ROOT / "results" / "stage17_holdout_discrimination_2218100_20261113.json"
BAND = 2_218_100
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


class HoldoutAgent(CertTTLAgent):
    """role='holdout' -> validation only; role='learn' -> fit only."""
    name = "holdout_stage17"

    def __init__(self, config, learner, role, probe=True, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.learner = learner
        self.role = role
        self.probe = bool(probe)
        self._prev_obs = None
        self._count = 0
        self.n_probe = 0
        self.n_probe_empty = 0
        self.n_probe_pos = 0
        self.n_real_forage_pos = 0
        self.revise_entries = 0
        self.anchors = set()

    def act(self, obs):
        self._prev_obs = obs
        return super().act(obs)

    def _feed(self, pre, action, post, info, tag, step, seed):
        key = f"{self.role}:{seed}:{tag}:{step}"
        self.anchors.add(key)
        anchor = Anchor(key, step, key)
        trans = Transition(pre, action, post, dict(info), anchor)
        if self.role == "holdout":
            self.learner.observe_validation(trans)
        else:
            self.learner.observe_fit(trans)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if self._prev_obs is None:
            return
        if action.kind == ActionType.FORAGE and \
                float(info.get("energy_gained", 0.0) or 0.0) > TOL:
            self.n_real_forage_pos += 1
        self._feed(self._prev_obs, action, obs, info, "on", obs.step, self._seed)
        # The real action may have killed the agent; a clone of a dead env
        # cannot be stepped.  Skip the probe on that final step.
        if self.probe and obs.alive:
            clone = copy.deepcopy(self._env)
            sr = clone.step(Action.forage())
            self.n_probe += 1
            de = float(sr.info.get("energy_gained", 0.0) or 0.0)
            if de <= TOL:
                self.n_probe_empty += 1
            else:
                self.n_probe_pos += 1
            self._feed(self._prev_obs, Action.forage(), sr.observation, sr.info,
                       "off", obs.step, self._seed)


def run_life(fam, seed, learner, role, probe=True):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = HoldoutAgent(cfg0, learner, role, probe=probe, **V015)
    agent._seed = seed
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
    if role == "learn":
        agent.revise_entries += len(learner.revise())
    edges = []
    for c in learner.chain.claims.values():
        if c.do != ActionType.FORAGE:
            continue
        edges.append({"id": c.id, "when": list(c.when),
                      "lo": round(c.then.energy_lo, 3),
                      "hi": round(c.then.energy_hi, 3),
                      "support": len(c.support),
                      "refutations": len(c.refutations),
                      "origin": c.origin})
    pos = [e for e in edges if e["hi"] > TOL]
    neg = [e for e in edges if e["hi"] <= TOL]
    split_neg = [e for e in neg if e["when"]]
    span = [e for e in edges if e["lo"] <= TOL < e["hi"]]
    eligible = (agent.n_probe_pos + agent.n_real_forage_pos) > 0 and agent.n_probe_empty > 0
    jk = {}
    for e in learner.journal:
        jk[e["kind"]] = jk.get(e["kind"], 0) + 1
    return {"family": fam, "seed": seed, "role": role,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "n_probe": agent.n_probe, "n_probe_empty": agent.n_probe_empty,
            "n_probe_pos": agent.n_probe_pos,
            "n_real_forage_pos": agent.n_real_forage_pos,
            "eligible": eligible, "revise_entries": agent.revise_entries,
            "validation_len": len(learner.validation),
            "journal_kinds": jk,
            "n_pos_edges": len(pos), "n_neg_edges": len(neg),
            "n_split_neg": len(split_neg), "n_span_edges": len(span),
            "discriminates": bool(pos and split_neg),
            "edges": edges, "anchors": sorted(agent.anchors)}


def run_family(fam):
    learner = ChainLearner(vocabulary="full")
    holdout = []
    ho_anchors = set()
    for k in range(HOLDOUT_N):
        r = run_life(fam, HOLDOUT_SEED0 + k, learner, "holdout")
        ho_anchors |= set(r["anchors"])
        holdout.append({k2: v for k2, v in r.items() if k2 != "anchors"})
    learn = []
    ln_anchors = set()
    for seed in range(LEARN_N):
        r = run_life(fam, seed, learner, "learn")
        ln_anchors |= set(r["anchors"])
        learn.append({k2: v for k2, v in r.items() if k2 != "anchors"})
    leak = sorted(ho_anchors & ln_anchors)
    return {"family": fam, "holdout": holdout, "learn": learn,
            "leak_count": len(leak), "leak_sample": leak[:5],
            "holdout_anchor_n": len(ho_anchors), "learn_anchor_n": len(ln_anchors),
            "final_validation_len": len(learner.validation),
            "final_journal_kinds": learn[-1]["journal_kinds"] if learn else {}}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1130 on disk first"
    t0 = time.time()

    # C-device self-check on one mini family run
    sc_learner = ChainLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, sc_learner, "holdout")
    sc = run_life(FAMS[0], 0, sc_learner, "learn")
    dev_ok = (sc["validation_len"] > 0) and (sc["revise_entries"] > 0)
    dev_info = {"validation_len": sc["validation_len"],
                "revise_entries": sc["revise_entries"],
                "journal_kinds": sc["journal_kinds"]}
    print("C-device:", dev_ok, dev_info)
    if not dev_ok:
        OUT.write_text(json.dumps(
            {"probe": "stage17_holdout", "prereg": "docs/1130",
             "verdict": "device_selfcheck_failed_refused",
             "device_selfcheck": dev_info, "full_run_executed": False,
             "src_modified": False, "elapsed_s": round(time.time() - t0, 2)},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("VERDICT: device_selfcheck_failed_refused")
        return 3

    fams = [run_family(f) for f in FAMS]

    # C0: probe vs no-probe on 5 learn lives (fresh learner each, holdout seeded)
    c0_bad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        run_life(FAMS[0], HOLDOUT_SEED0, l1, "holdout")
        a = run_life(FAMS[0], seed, l1, "learn", probe=True)
        l2 = ChainLearner(vocabulary="full")
        run_life(FAMS[0], HOLDOUT_SEED0, l2, "holdout", probe=False)
        b = run_life(FAMS[0], seed, l2, "learn", probe=False)
        if (a["alive"], a["steps"]) != (b["alive"], b["steps"]):
            c0_bad.append(seed)

    all_learn = [r for f in fams for r in f["learn"]]
    el = [r for r in all_learn if r["eligible"]]
    disc = [r for r in el if r["discriminates"]]
    posneg = [r for r in el if r["n_pos_edges"] > 0 and r["n_neg_edges"] > 0]
    leak_total = sum(f["leak_count"] for f in fams)

    per_fam = {}
    for f in fams:
        fe = [r for r in f["learn"] if r["eligible"]]
        fd = [r for r in fe if r["discriminates"]]
        per_fam[f["family"]] = {
            "n_learn": len(f["learn"]), "n_holdout": len(f["holdout"]),
            "n_eligible": len(fe), "n_discriminates": len(fd),
            "disc_share": (len(fd) / len(fe)) if fe else None,
            "split_neg_total": sum(r["n_split_neg"] for r in fe),
            "span_total": sum(r["n_span_edges"] for r in fe),
            "leak_count": f["leak_count"],
            "final_validation_len": f["final_validation_len"],
            "final_journal_kinds": f["final_journal_kinds"]}

    zbad = []
    for seed in range(5):
        lz = ChainLearner(vocabulary="full")
        run_life(FAMS[0], HOLDOUT_SEED0, lz, "holdout")
        r1 = run_life(FAMS[0], seed, lz, "learn")
        lz2 = ChainLearner(vocabulary="full")
        run_life(FAMS[0], HOLDOUT_SEED0, lz2, "holdout")
        r2 = run_life(FAMS[0], seed, lz2, "learn")
        if (r1["alive"], r1["steps"], r1["n_split_neg"], r1["n_pos_edges"]) != \
           (r2["alive"], r2["steps"], r2["n_split_neg"], r2["n_pos_edges"]):
            zbad.append(seed)

    gates = {"C_device_selfcheck": {"pass": dev_ok, **dev_info},
             "C_leak_holdout_disjoint": {"pass": leak_total == 0,
                                         "leak_total": leak_total},
             "C0_noninvasive": {"pass": not c0_bad, "bad": c0_bad, "n": 5},
             "C1prime_conditional_split": {"pass": len(disc) > 0,
                                           "n_discriminates": len(disc),
                                           "n_eligible": len(el)},
             "C2_eligible_exists": {"pass": len(el) > 0, "n_eligible": len(el)},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    if leak_total > 0:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif not el:
        verdict = "no_eligible_lives_zero_information"
    elif disc:
        verdict = "stage17_holdout_conditional_split_observed"
    elif posneg:
        verdict = "stage17_holdout_no_conditional_split"
    else:
        verdict = "stage17_holdout_no_discrimination"

    payload = {"probe": "stage17_holdout_discrimination", "prereg": "docs/1130",
               "verdict": verdict, "verdict_tree": "docs/1130 s3 first match frozen",
               "band": BAND, "stride": STRIDE,
               "learn_n": LEARN_N, "holdout_n": HOLDOUT_N,
               "holdout_seed0": HOLDOUT_SEED0, "total_steps": TOTAL,
               "src_modified": False, "device_modified": False,
               "baseline_unchanged": True, "full_run_executed": True,
               "wiring": "holdout lives -> observe_validation only; learn lives "
                         "-> observe_fit only; disjoint seeds",
               "gates": gates, "per_family": per_fam,
               "totals": {"n_learn": len(all_learn), "n_eligible": len(el),
                          "n_discriminates": len(disc),
                          "disc_share": (len(disc) / len(el)) if el else None,
                          "n_pos_and_neg_any": len(posneg)},
               "families": fams, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C-leak:", leak_total == 0, "C0:", not c0_bad,
          "C1':", len(disc) > 0, "C2:", len(el) > 0, "zero_drift:", not zbad)
    for fam, st in per_fam.items():
        print(f"{fam}: eligible {st['n_eligible']}/{st['n_learn']}, disc "
              f"{st['n_discriminates']} (share {st['disc_share']}), "
              f"split_neg {st['split_neg_total']}, span {st['span_total']}, "
              f"journal {st['final_journal_kinds']}")
    print("totals:", payload["totals"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())