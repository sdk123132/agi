"""docs/1127 Stage15: decisive zero-new-band test of WHY Stage13/13b chains never
grew a positive forage claim.

Hypothesis from reading src/viability_agi/chain/learn.py:311-316:

    def revise(self):
        if not self._pending or not self.validation:
            self._pending = []
            return []

Stage13/13b's ProbeAgent only ever calls observe_fit(); it NEVER calls
observe_validation().  Therefore self.validation stays empty, every revise()
clears the pending candidates and returns immediately, and NO widen/split is
ever scored.  The chain is frozen at whatever root claim the FIRST forage
observation produced (single-case extrapolation).  If true, the Stage13/13b
metric measured "was the first forage evidence positive or negative", not
"can the chain learn to discriminate".

Design (zero new band, 3 lives on the ALREADY-REGISTERED band 2212100):
  arm frozen : reproduction of Stage13b probe wiring (observe_fit only).
  arm live   : same wiring PLUS feeding the same transitions to
               observe_validation, so revise() actually scores candidates.
Both arms use the identical clone-based off-policy probe, so body trajectories
must stay bit-identical (C0).

Gates / branches (fixed before running):
  C0 non-invasive across arms.
  C1 frozen arm: journal has no accept/rollback, chain never changes.
  C2 live arm  : journal HAS accept/rollback entries (revision really runs).
  verdict revise_inert_no_validation_confirmed / revision_runs_but_no_split /
          frozen_arm_unexpectedly_revised / probe_invasive_refuted
Refuses overwrite.  src/ and the device untouched.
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

OUT = ROOT / "results" / "stage15_revise_inert_20261113.json"
BAND = 2_212_100          # already registered by docs/1124/1125; NO new band
STRIDE = D.PHASE_STRIDE
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
TOL = 1e-9
REVISE_EVERY = 10
CASES = [("sparse_8", 7), ("sparse_8", 3), ("sparse_short6", 11)]


class TraceAgent(CertTTLAgent):
    name = "revise_inert_stage15"

    def __init__(self, config, feed_validation: bool = False, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.feed_validation = bool(feed_validation)
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_probe = 0
        self.n_probe_empty = 0
        self.revise_calls = 0
        self.revise_entries = 0
        self.chain_snapshots = []

    def reset(self):
        super().reset()
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._learn_count = 0
        self.n_probe = 0
        self.n_probe_empty = 0
        self.revise_calls = 0
        self.revise_entries = 0
        self.chain_snapshots = []

    def act(self, obs):
        self._prev_obs = obs
        return super().act(obs)

    def _snapshot(self, tag):
        fc = [c for c in self.learner.chain.claims.values()
              if c.do == ActionType.FORAGE]
        self.chain_snapshots.append({
            "at": tag,
            "n_forage": len(fc),
            "ranges": [[round(c.then.energy_lo, 3), round(c.then.energy_hi, 3)]
                       for c in fc],
            "whens": [list(c.when) for c in fc],
            "origins": [c.origin[:40] for c in fc],
        })

    def _feed(self, pre, action, post, info, tag, step):
        anchor = Anchor(tag, step, f"{tag}{step:06d}")
        trans = Transition(pre, action, post, dict(info), anchor)
        self.learner.observe_fit(trans)
        if self.feed_validation:
            self.learner.observe_validation(trans)
        self._learn_count += 1
        if self._learn_count % REVISE_EVERY == 0:
            self.revise_calls += 1
            entries = self.learner.revise()
            self.revise_entries += len(entries)

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if self._prev_obs is None:
            return
        self._feed(self._prev_obs, action, obs, info, "on", obs.step)

    def off_policy_probe(self, env, obs, step):
        clone = copy.deepcopy(env)
        sr = clone.step(Action.forage())
        self.n_probe += 1
        de = float(sr.info.get("energy_gained", 0.0) or 0.0)
        if de <= TOL:
            self.n_probe_empty += 1
        self._feed(obs, Action.forage(), sr.observation, sr.info, "off", step)


def run_case(fam, seed, feed_validation):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = TraceAgent(cfg0, feed_validation=feed_validation, **V015)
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
        agent.off_policy_probe(env, obs, step + 1)
        if step == 0:
            agent._snapshot("after_first_probe")
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    agent.revise_calls += 1
    agent.revise_entries += len(agent.learner.revise())
    agent._snapshot("final")
    j = agent.learner.journal
    kinds = {}
    for e in j:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    fc = [c for c in agent.learner.chain.claims.values()
          if c.do == ActionType.FORAGE]
    return {"family": fam, "seed": seed, "feed_validation": feed_validation,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "n_probe": agent.n_probe, "n_probe_empty": agent.n_probe_empty,
            "revise_calls": agent.revise_calls,
            "revise_entries": agent.revise_entries,
            "validation_len": len(agent.learner.validation),
            "refutations": len(agent.learner.refutations),
            "journal_kinds": kinds,
            "n_forage_claims": len(fc),
            "forage_detail": [{"id": c.id, "when": list(c.when),
                               "lo": round(c.then.energy_lo, 3),
                               "hi": round(c.then.energy_hi, 3),
                               "support": len(c.support),
                               "refutations": len(c.refutations),
                               "origin": c.origin} for c in fc],
            "snapshots": agent.chain_snapshots}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    t0 = time.time()
    cases = []
    c0_bad = []
    frozen_revised = []
    live_ran = []
    live_split = []
    for fam, seed in CASES:
        rf = run_case(fam, seed, False)
        rl = run_case(fam, seed, True)
        if (rf["alive"], rf["steps"]) != (rl["alive"], rl["steps"]):
            c0_bad.append({"family": fam, "seed": seed})
        if rf["revise_entries"] > 0:
            frozen_revised.append({"family": fam, "seed": seed})
        if rl["revise_entries"] > 0:
            live_ran.append({"family": fam, "seed": seed})
        pos = [c for c in rl["forage_detail"] if c["hi"] > TOL]
        neg = [c for c in rl["forage_detail"] if c["hi"] <= TOL]
        if pos and neg:
            live_split.append({"family": fam, "seed": seed})
        cases.append({"frozen": rf, "live": rl})
        print(f"{fam}/{seed}: steps {rf['steps']} | frozen revise_entries "
              f"{rf['revise_entries']} journal {rf['journal_kinds']} "
              f"claims {rf['n_forage_claims']} | live revise_entries "
              f"{rl['revise_entries']} journal {rl['journal_kinds']} "
              f"claims {rl['n_forage_claims']} pos {len(pos)} neg {len(neg)}")

    c0_pass = not c0_bad
    c1_pass = not frozen_revised
    c2_pass = len(live_ran) > 0

    if not c0_pass:
        verdict = "probe_invasive_refuted"
    elif not c1_pass:
        verdict = "frozen_arm_unexpectedly_revised"
    elif c2_pass and live_split:
        verdict = "revise_inert_confirmed_and_live_splits"
    elif c2_pass:
        verdict = "revise_inert_no_validation_confirmed"
    else:
        verdict = "revision_inert_in_both_arms"

    payload = {"probe": "stage15_revise_inert", "doc": "docs/1127",
               "new_band_consumed": False, "band_reused": BAND,
               "n_lives": len(CASES) * 2, "src_modified": False,
               "device_modified": False,
               "hypothesis": "learn.py revise() early-returns and clears pending "
                             "when self.validation is empty; Stage13/13b never "
                             "called observe_validation, so no widen/split was "
                             "ever scored",
               "gates": {"C0_noninvasive": {"pass": c0_pass, "bad": c0_bad},
                         "C1_frozen_no_revision": {"pass": c1_pass,
                                                   "unexpected": frozen_revised},
                         "C2_live_revision_runs": {"pass": c2_pass,
                                                   "ran": live_ran}},
               "live_positive_and_negative": live_split,
               "verdict": verdict, "cases": cases,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\nC0:", c0_pass, "C1 frozen inert:", c1_pass, "C2 live runs:", c2_pass)
    print("live pos+neg cases:", live_split)
    print("VERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())