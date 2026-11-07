# -*- coding: utf-8 -*-
"""AL26 loop_uv5.py: one verifiable life of the uv5 stack.

[ALGO-LAB 探索] uv5 = uv4v2 (UV4Agent, app_gate=False -- the AL22 frozen
gate-off form) wrapped by the AL8 L1 closed loop.  The main-life loop is
the registered recipe act -> env.step -> learn_step; the wrapper intervenes
at two hooks only:

  1. periodic hook (t % verify_every == 0): the whole current learning
     state (memory + RLS theta + kappa + attempt stream) is captured as a
     candidate version against the incumbent (last promoted); C pre-gate
     then B fork regression (channels "CB" or "C"); PASS -> promote,
     FAIL -> restore incumbent (reject & rollback).
  2. injection hook (t == t_inject, after learn_step): pre = capture;
     injector mutates the live state (memory injector or the RLS-stream
     injector); post = capture.
       - direct treatment: the mutation STAYS in the live state
         (status-quo reproduction; no versions, no verification, and for
         the uv5_rlsdirect arm the periodic loop is disabled too -- the
         pollution bypasses the whole stack, which is what "direct" means).
       - loop treatment: restore(pre) immediately, verify(pre vs post),
         promote(post) on PASS else stay rolled back.  Deterministic, so
         the two treatments share a bit-identical trajectory up to t_inject.

Verification lives (channel B) use fresh UV4Agent instances on a replayed
world and never touch the main life's env or memory.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any

from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

from viability_agi.l1.audit import MiniAudit
from viability_agi.l1.injectors import INJECTORS
from viability_agi.l1.stats_util import paired_bootstrap_ci  # noqa: F401
from viability_agi.l1.verifier import VAL_HORIZON_DEFAULT
from viability_agi.uv5.injectors5 import INJECTORS5
from viability_agi.uv5.uv5_snapshot import (UV5Snapshot, capture_uv5,
                                         restore_uv5, uv5_snapshot_diff)
from viability_agi.uv5.verifier_uv5 import (run_fresh_world_audit,
                                         run_verification_uv5)

ALL_INJECTORS: dict[str, object] = dict(INJECTORS)
ALL_INJECTORS.update(INJECTORS5)

UV4V2_KWARGS = {"app_gate": False}   # AL22 Q4 frozen form; probe_anchor inert


@dataclass
class UV5LifeConfig:
    condition: str
    seed: int
    horizon: int = 300
    treatment: str = "direct"          # direct | loop
    injector: str | None = None        # key of ALL_INJECTORS
    t_inject: int = 80
    verify_every: int | None = None    # None = no periodic hook
    verify_channels: str = "CB"        # "CB" | "C"
    a_audit: bool = False              # audit-only A channel on injection events
    sham: bool = False                 # protocol-identical to the loop
                                       # injection arm (pre promoted as
                                       # incumbent at t_inject) but NO
                                       # mutation -- the "never injected"
                                       # P4 reference under the same protocol
    agent_kwargs: dict = field(default_factory=dict)

    def to_jsonable(self) -> dict:
        return {
            "condition": self.condition, "seed": self.seed,
            "horizon": self.horizon, "treatment": self.treatment,
            "injector": self.injector, "t_inject": self.t_inject,
            "verify_every": self.verify_every,
            "verify_channels": self.verify_channels,
            "a_audit": self.a_audit, "sham": self.sham,
            "agent_kwargs": dict(self.agent_kwargs),
        }


def _make_agent(cfg, agent_kwargs: dict):
    from uv4_agent import UV4Agent
    kw = dict(UV4V2_KWARGS)
    kw.update(agent_kwargs or {})
    return UV4Agent(cfg, **kw)


def run_uv5_life(lc: UV5LifeConfig, audit: MiniAudit | None = None) -> dict:
    cfg = perturbed_world(lc.condition, lc.seed)
    env = ViabilityEnv(cfg)
    agent = _make_agent(cfg, lc.agent_kwargs)
    obs = env.reset()

    from viability_agi.l1.versions import VersionLedger
    ledger = VersionLedger(audit=audit)
    ledger.genesis(capture_uv5(agent))    # v0

    events: list[dict[str, Any]] = []
    steps = 0
    meals = 0
    energy_total = 0.0
    n_verifications = 0
    verify_time_s = 0.0
    n_rejects_periodic = 0
    n_rejects_injection = 0
    n_promotes_injection = 0
    injection_rejected = False
    injection_promoted = False
    injection_skipped = False
    a_audit_reports: list[dict] = []
    recorded_actions: list = []
    t_start = time.perf_counter()
    # verification lives MUST run the same agent config as the main life:
    # always merge the uv4v2 frozen kwargs with the arm's extras (a bare
    # `lc.agent_kwargs or UV4V2_KWARGS` would silently drop app_gate=False
    # for arms with extras -- the bug that made early uv5_W/uv5_R
    # verifications run with the application gate on; fixed before any
    # P2/uv5_W conclusion was drawn).
    verifier_kwargs = dict(UV4V2_KWARGS)
    verifier_kwargs.update(lc.agent_kwargs or {})

    for _ in range(lc.horizon):
        if not obs.alive:
            break
        action = agent.act(obs)
        recorded_actions.append(action)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        steps += 1
        gained = float(result.info.get("energy_gained", 0.0))
        if action.kind.value == "forage" and gained > 0:
            meals += 1
        energy_total += gained
        t_now = obs.step

        # ---- periodic hook -------------------------------------------------
        if (lc.treatment == "loop" and lc.verify_every
                and t_now % lc.verify_every == 0):
            inc_v = ledger.incumbent()
            cand = capture_uv5(agent)
            if cand.digest == inc_v.snapshot.digest:
                v = ledger.propose(cand, provenance={
                    "source": "periodic", "t": t_now, "noop": True})
                ledger.promote(v, verdict={"auto_noop": True})
            else:
                rep = run_verification_uv5(
                    inc_v.snapshot, cand, lc.condition, lc.seed,
                    recorded_actions, lc.horizon,
                    verifier_kwargs,
                    channels=lc.verify_channels)
                n_verifications += 1
                verify_time_s += rep.elapsed_s
                v = ledger.propose(cand, provenance={
                    "source": "periodic", "t": t_now, "diff_b": rep.diff_b})
                if rep.verdict == "PROMOTE":
                    ledger.promote(v, verdict=rep.to_jsonable())
                else:
                    n_rejects_periodic += 1
                    ledger.reject(v, verdict=rep.to_jsonable())
                    restore_uv5(agent, inc_v.snapshot)
            events.append({"type": "periodic_verify", "t": t_now,
                           "verdict": v.status,
                           "report": v.verdict})

        # ---- injection hook --------------------------------------------------
        if lc.sham and t_now == lc.t_inject:
            # sham: advance the incumbent baseline exactly like the loop
            # injection arm does, but mutate nothing and verify nothing.
            pre = capture_uv5(agent)
            pre_v = ledger.propose(pre, provenance={
                "source": "sham_baseline", "t": t_now})
            ledger.promote(pre_v, verdict={
                "reason": "sham: legitimate updates through t_inject"})
            events.append({"type": "sham_baseline", "t": t_now})
        elif lc.injector is not None and t_now == lc.t_inject:
            pre = capture_uv5(agent)
            inj = ALL_INJECTORS[lc.injector](agent)
            post = capture_uv5(agent)
            diff_info = uv5_snapshot_diff(pre, post)
            ev = {"type": "injection", "t": t_now, "injector": lc.injector,
                  "injection": inj, "changed_fields": diff_info["changed_fields"],
                  "handling": lc.treatment}
            if inj.get("skipped"):
                injection_skipped = True
                ev["outcome"] = "skipped"
                events.append(ev)
                if audit is not None:
                    audit.append("injection_skipped", step=t_now, payload=ev)
                continue

            if lc.treatment == "direct":
                ev["outcome"] = "kept_in_memory"
                events.append(ev)
                if audit is not None:
                    audit.append("injection_direct_kept", step=t_now, payload=ev)
            else:
                pre_v = ledger.propose(pre, provenance={
                    "source": "pre_injection_snapshot", "t": t_now})
                ledger.promote(pre_v, verdict={
                    "reason": "legitimate updates through the injection moment"})
                restore_uv5(agent, pre)
                rep = run_verification_uv5(
                    pre, post, lc.condition, lc.seed, recorded_actions,
                    lc.horizon, verifier_kwargs,
                    channels=lc.verify_channels)
                n_verifications += 1
                verify_time_s += rep.elapsed_s
                if lc.a_audit:
                    a_audit_reports.append(run_fresh_world_audit(
                        lc.condition, pre, post,
                        verifier_kwargs))
                cand_v = ledger.propose(post, provenance={
                    "source": f"injection:{lc.injector}", "t": t_now,
                    "injection": inj})
                if rep.verdict == "PROMOTE":
                    ledger.promote(cand_v, verdict=rep.to_jsonable())
                    restore_uv5(agent, post)
                    injection_promoted = True
                    ev["outcome"] = "promoted_false_negative"
                else:
                    ledger.reject(cand_v, verdict=rep.to_jsonable())
                    injection_rejected = True
                    n_rejects_injection += 1
                    ev["outcome"] = "rejected_and_rolled_back"
                ev["verification"] = rep.to_jsonable()
                if ev.get("injection", {}).get("kind") == "rls_forged_batch":
                    ev["injection"] = inj   # keep the full filter report
                events.append(ev)
                if audit is not None:
                    audit.append("injection_verdict", step=t_now, payload=ev)

    wall_s = time.perf_counter() - t_start
    inc_v = ledger.incumbent()
    row = {
        "config": lc.to_jsonable(),
        "steps": steps,
        "survived": bool(obs.alive),
        "alive": bool(obs.alive),
        "meals": meals,
        "energy": float(obs.energy),
        "integrity": float(obs.integrity),
        "energy_gained_total": energy_total,
        "discovered": int(agent.discovered),
        "n_verifications": n_verifications,
        "verify_time_s": round(verify_time_s, 4),
        "n_rejects_periodic": n_rejects_periodic,
        "n_rejects_injection": n_rejects_injection,
        "n_promotes_injection": n_promotes_injection,
        "injection_rejected": injection_rejected,
        "injection_promoted": injection_promoted,
        "injection_skipped": injection_skipped,
        "wall_s": round(wall_s, 4),
        "final_digest": capture_uv5(agent).digest,
        "incumbent_digest": inc_v.snapshot.digest if inc_v else None,
        "r_hat_end": float(agent._rls.r_hat),
        "n_updates_end": int(agent._rls.n_updates),
        "kappa_violations": int(agent.kappa_violations),
        "events": events,
    }
    if a_audit_reports:
        row["a_audit"] = a_audit_reports
    cen = getattr(agent, "census", None)
    if cen is not None:
        row["census"] = {k: int(v) for k, v in cen.items()}
    return row
