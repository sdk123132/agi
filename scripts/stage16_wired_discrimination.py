"""docs/1128 Stage16: discrimination test on FIXED wiring (fit + validation).

scripts-layer only (src/ and the device read-only).

Root cause fixed here (docs/1127): ChainLearner.revise() early-returns and clears
pending candidates when self.validation is empty.  Stage13/13b never called
observe_validation, so no widen/split was ever scored.  This script feeds BOTH
observe_fit and observe_validation.

C-device self-check gate runs FIRST on one smoke life and REFUSES the full run
unless (a) validation is non-empty and (b) at least one revise() returns a
non-empty journal.

New criterion (replaces the flawed "any negative claim" metric, docs/1126):
only lives with BOTH positive-gain and empty forage evidence are eligible; among
those, discrimination requires positive edges AND negative edges whose `when`
is NON-EMPTY (conditional split), not a single interval widened across zero.

Two arms differ ONLY in feed order (real_first vs probe_first) to control the
first-step ordering effect.  Off-policy forage runs in a deepcopy clone, so body
trajectories must be bit-identical (C0).

Honest cost declared in the prereg: validation here is SAME-LIFE history, not an
independent held-out world; scores are therefore optimistic.  This run asks
whether the mechanism can occur at all, not whether it generalises.
Verdict tree frozen in docs/1128 s3.  Refuses overwrite.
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

PREREG = ROOT / "docs" / ("1128_预注册_Stage16_修复接线判别实验_装置自检门_条件分裂判据_"
                          "带2216100.md")
OUT = ROOT / "results" / "stage16_wired_discrimination_2216100_20261113.json"
BAND = 2_216_100
STRIDE = D.PHASE_STRIDE
N_SEED = 40
FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
TTL = 3
V015 = D.V015
TOL = 1e-9
REVISE_EVERY = 10


class WiredAgent(CertTTLAgent):
    name = "wired_stage16"

    def __init__(self, config, probe_first: bool = False, **kw):
        super().__init__(config, certify_constraint=True, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        self.probe_first = bool(probe_first)
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._count = 0
        self.n_probe = 0
        self.n_probe_empty = 0
        self.n_probe_pos = 0
        self.n_real_forage = 0
        self.n_real_forage_pos = 0
        self.revise_entries = 0
        self._pending_probe = None

    def reset(self):
        super().reset()
        self.learner = ChainLearner(vocabulary="full")
        self._prev_obs = None
        self._count = 0
        self.n_probe = 0
        self.n_probe_empty = 0
        self.n_probe_pos = 0
        self.n_real_forage = 0
        self.n_real_forage_pos = 0
        self.revise_entries = 0
        self._pending_probe = None

    def act(self, obs):
        self._prev_obs = obs
        return super().act(obs)

    def _feed(self, pre, action, post, info, tag, step):
        anchor = Anchor(tag, step, f"{tag}{step:06d}")
        trans = Transition(pre, action, post, dict(info), anchor)
        self.learner.observe_fit(trans)          # FIXED wiring: both
        self.learner.observe_validation(trans)
        self._count += 1
        if self._count % REVISE_EVERY == 0:
            self.revise_entries += len(self.learner.revise())

    def stage_probe(self, env, obs, step):
        clone = copy.deepcopy(env)
        sr = clone.step(Action.forage())
        self.n_probe += 1
        de = float(sr.info.get("energy_gained", 0.0) or 0.0)
        if de <= TOL:
            self.n_probe_empty += 1
        else:
            self.n_probe_pos += 1
        self._pending_probe = (obs, sr.observation, sr.info, step)

    def flush_probe(self):
        if self._pending_probe is not None:
            pre, post, info, step = self._pending_probe
            self._feed(pre, Action.forage(), post, info, "off", step)
            self._pending_probe = None

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        if self._prev_obs is None:
            return
        if action.kind == ActionType.FORAGE:
            self.n_real_forage += 1
            if float(info.get("energy_gained", 0.0) or 0.0) > TOL:
                self.n_real_forage_pos += 1
        if self.probe_first:
            self.flush_probe()
            self._feed(self._prev_obs, action, obs, info, "on", obs.step)
        else:
            self._feed(self._prev_obs, action, obs, info, "on", obs.step)
            self.flush_probe()


def run_life(fam, seed, probe_first):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg0)
    agent = WiredAgent(cfg0, probe_first=probe_first, **V015)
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
        agent.stage_probe(env, obs, step + 1)
        sr = env.step(a)
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    agent.flush_probe()
    agent.revise_entries += len(agent.learner.revise())

    edges = []
    for c in agent.learner.chain.claims.values():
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
    has_pos_ev = (agent.n_probe_pos + agent.n_real_forage_pos) > 0
    has_empty_ev = agent.n_probe_empty > 0
    eligible = has_pos_ev and has_empty_ev
    jk = {}
    for e in agent.learner.journal:
        jk[e["kind"]] = jk.get(e["kind"], 0) + 1
    return {"family": fam, "seed": seed, "probe_first": probe_first,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "n_probe": agent.n_probe, "n_probe_empty": agent.n_probe_empty,
            "n_probe_pos": agent.n_probe_pos,
            "n_real_forage": agent.n_real_forage,
            "n_real_forage_pos": agent.n_real_forage_pos,
            "eligible": eligible,
            "validation_len": len(agent.learner.validation),
            "revise_entries": agent.revise_entries, "journal_kinds": jk,
            "n_pos_edges": len(pos), "n_neg_edges": len(neg),
            "n_split_neg": len(split_neg), "n_span_edges": len(span),
            "discriminates": bool(pos and split_neg),
            "edges": edges}


def selfcheck():
    r = run_life(FAMS[0], 0, False)
    ok = (r["validation_len"] > 0) and (r["revise_entries"] > 0)
    return ok, {"validation_len": r["validation_len"],
                "revise_entries": r["revise_entries"],
                "journal_kinds": r["journal_kinds"], "steps": r["steps"]}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1128 on disk first"
    t0 = time.time()

    dev_ok, dev_info = selfcheck()
    print("C-device selfcheck:", dev_ok, dev_info)
    if not dev_ok:
        payload = {"probe": "stage16_wired", "prereg": "docs/1128",
                   "verdict": "device_selfcheck_failed_refused",
                   "device_selfcheck": dev_info, "full_run_executed": False,
                   "src_modified": False, "elapsed_s": round(time.time() - t0, 2)}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: device_selfcheck_failed_refused (full run refused)")
        return 3

    per_arm = {}
    rows = []
    c0_bad = []
    for fam in FAMS:
        for seed in range(N_SEED):
            ra = run_life(fam, seed, False)
            rb = run_life(fam, seed, True)
            if (ra["alive"], ra["steps"]) != (rb["alive"], rb["steps"]):
                c0_bad.append({"family": fam, "seed": seed})
            rows.append({"real_first": ra, "probe_first": rb})
    for arm in ("real_first", "probe_first"):
        rs = [r[arm] for r in rows]
        el = [r for r in rs if r["eligible"]]
        disc = [r for r in el if r["discriminates"]]
        posneg = [r for r in el if r["n_pos_edges"] > 0 and r["n_neg_edges"] > 0]
        per_arm[arm] = {"n_lives": len(rs), "n_eligible": len(el),
                        "n_discriminates": len(disc),
                        "disc_share": (len(disc) / len(el)) if el else None,
                        "n_pos_and_neg_any": len(posneg),
                        "split_neg_total": sum(r["n_split_neg"] for r in el),
                        "span_edges_total": sum(r["n_span_edges"] for r in el),
                        "by_family": {}}
        for fam in FAMS:
            fr = [r for r in el if r["family"] == fam]
            fd = [r for r in fr if r["discriminates"]]
            per_arm[arm]["by_family"][fam] = {
                "n_eligible": len(fr), "n_discriminates": len(fd),
                "disc_share": (len(fd) / len(fr)) if fr else None}

    c0_pass = not c0_bad
    tot_el = sum(per_arm[a]["n_eligible"] for a in per_arm)
    c2_pass = tot_el > 0
    c1p_pass = any(per_arm[a]["n_discriminates"] > 0 for a in per_arm)
    any_posneg = any(per_arm[a]["n_pos_and_neg_any"] > 0 for a in per_arm)

    zbad = []
    for seed in range(5):
        r1 = run_life(FAMS[0], seed, False)
        r2 = run_life(FAMS[0], seed, False)
        if (r1["alive"], r1["steps"], r1["n_split_neg"], r1["n_pos_edges"]) != \
           (r2["alive"], r2["steps"], r2["n_split_neg"], r2["n_pos_edges"]):
            zbad.append(seed)

    gates = {"C_device_selfcheck": {"pass": dev_ok, **dev_info},
             "C0_noninvasive": {"pass": c0_pass, "bad": c0_bad[:5],
                                "n_pairs": len(rows)},
             "C1prime_conditional_split": {"pass": c1p_pass,
                                           "real_first": per_arm["real_first"]["n_discriminates"],
                                           "probe_first": per_arm["probe_first"]["n_discriminates"]},
             "C2_eligible_exists": {"pass": c2_pass, "total_eligible": tot_el},
             "G_zero_drift": {"pass": not zbad, "n": 5, "mismatch": zbad}}

    if not c0_pass:
        verdict = "probe_invasive_refuted"
    elif not c2_pass:
        verdict = "no_eligible_lives_zero_information"
    elif c1p_pass:
        verdict = "stage16_conditional_split_observed"
    elif any_posneg:
        verdict = "stage16_no_conditional_split"
    else:
        verdict = "stage16_no_discrimination"

    payload = {"probe": "stage16_wired_discrimination", "prereg": "docs/1128",
               "verdict": verdict, "verdict_tree": "docs/1128 s3 first match frozen",
               "band": BAND, "stride": STRIDE, "n_seed": N_SEED,
               "total_steps": TOTAL, "src_modified": False,
               "device_modified": False, "baseline_unchanged": True,
               "full_run_executed": True,
               "wiring_fix": "observe_fit + observe_validation both fed (docs/1127)",
               "honest_cost": "validation is SAME-LIFE history, not independent "
                              "held-out worlds; scores optimistic; mechanism "
                              "existence only, not generalisation",
               "gates": gates, "per_arm": per_arm, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("C0:", c0_pass, "C1':", c1p_pass, "C2:", c2_pass, "zero_drift:", not zbad)
    for arm, st in per_arm.items():
        print(f"{arm}: eligible {st['n_eligible']}/{st['n_lives']}, "
              f"discriminates {st['n_discriminates']} "
              f"(share {st['disc_share']}), split_neg {st['split_neg_total']}, "
              f"span {st['span_edges_total']}")
        print("   by_family:", st["by_family"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())