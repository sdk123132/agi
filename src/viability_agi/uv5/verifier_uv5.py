# -*- coding: utf-8 -*-
"""AL26 verifier_uv5.py: the uv5 two-channel gate (C pre-gate + B fork
regression) over uv5 snapshots, plus the A fresh-world channel as an
AUDIT-ONLY tool (never a gate; AL8 CAB lesson).

[ALGO-LAB 探索] Channels (prereg: al26_prereg.json channel_C_rules):

  C (zero validation lives) -- consistency of the incumbent -> candidate
  jump, four rules:
    R1/R2/R3: AL8 verbatim (position / rho / alpha accounting jumps).
    R4 (new, uv5): RLS update-stream accounting identity
        d_n_updates == d_len(attempt_log) - d_kappa_violations.
    In uv4v2 every RLS update is fed from exactly one logged attempt and
    every paid misattributed attempt is counted as a kappa violation and
    not fed -- the identity is an exact invariant of the legitimate stream
    (zero false positives by construction, no threshold to tune), and any
    forged observation fed straight into the filter breaks it.  Applies at
    both hooks.  NOTE: no theta-movement threshold rule -- theta changes
    are legitimate every step (that is uv4v2's point).

  B (k=1, deterministic) -- same-world fork regression, AL8 verbatim
  semantics: replay the recorded main-life actions through the true world
  to the fork step, then let incumbent-state and candidate-state agents
  (same uv4v2 class, learning on) live to the horizon; REJECT iff the
  candidate dies earlier (diff < 0).

  A (audit-only) -- fresh-world paired short lives (k, val_horizon), AL8
  semantics; reported for channel-complementarity, never gates.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any

from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

from viability_agi.l1.snapshot import _meta_of, _normalize
from viability_agi.l1.stats_util import paired_bootstrap_ci
from viability_agi.uv5.uv5_snapshot import UV5Snapshot, restore_uv5

# AL8 validation-seed bands (band tails, disjoint from main seeds) -- reused
# read-only for the audit-only A channel.
from viability_agi.l1.verifier import VAL_SEEDS, VAL_HORIZON_DEFAULT


@dataclass
class UV5VerificationReport:
    incumbent_digest: str
    candidate_digest: str
    channels: str
    diffs_b: list[float] = field(default_factory=list)
    diff_b: float = 0.0
    auto_noop: bool = False
    verdict: str = ""
    gate: dict[str, Any] = field(default_factory=dict)
    elapsed_s: float = 0.0
    fork_t: int | None = None

    def to_jsonable(self) -> dict:
        return {
            "incumbent_digest": self.incumbent_digest,
            "candidate_digest": self.candidate_digest,
            "channels": self.channels,
            "diff_b": self.diff_b,
            "auto_noop": self.auto_noop,
            "verdict": self.verdict,
            "gate": self.gate,
            "elapsed_s": round(self.elapsed_s, 6),
            "fork_t": self.fork_t,
        }


# ---- channel C --------------------------------------------------------------

def _rho_of(fields) -> float:
    return ((float(fields["discovered"]) + float(fields["rho_prior_counts"]))
            / (float(fields["new_cells_seen"]) + 50.0))


def run_consistency_check_uv5(inc: UV5Snapshot, cand: UV5Snapshot) -> dict:
    """C pre-gate on the incumbent -> candidate jump (R1-R4)."""
    flags: list[dict[str, Any]] = []
    fi, fc = inc.fields, cand.fields
    sigma = float(fi["sigma"])
    pos_tol = max(3.0 * sigma, 1.0)

    for eid, m_new in fc["ents"].items():
        m_old = fi["ents"].get(eid)
        if m_old is None:
            continue
        jump = math.hypot(m_new["x"] - m_old["x"], m_new["y"] - m_old["y"])
        if jump > pos_tol:
            flags.append({"rule": "R1_position_jump", "entity": eid,
                          "jump": jump, "tolerance": pos_tol})
    for eid, h_new in fc["hazs"].items():
        h_old = fi["hazs"].get(eid)
        if h_old is None:
            continue
        jump = math.hypot(h_new["x"] - h_old["x"], h_new["y"] - h_old["y"])
        if jump > pos_tol:
            flags.append({"rule": "R1_position_jump", "entity": eid,
                          "jump": jump, "tolerance": pos_tol})

    rho_i, rho_c = _rho_of(fi), _rho_of(fc)
    if rho_i > 1e-12 and (rho_c / rho_i > 3.0 or rho_i / rho_c > 3.0):
        flags.append({"rule": "R2_rho_jump", "rho_before": rho_i,
                      "rho_after": rho_c, "ratio": rho_c / rho_i})

    promised_i = float(fi["cal"]["frontier"][0])
    promised_c = float(fc["cal"]["frontier"][0])
    if promised_c - promised_i > 1e5:
        flags.append({"rule": "R3_alpha_accounting_jump",
                      "promised_before": promised_i,
                      "promised_after": promised_c})

    # R4: RLS update-stream accounting identity (uv5's new rule).
    d_updates = (int(fc["_rls_state"]["n_updates"])
                 - int(fi["_rls_state"]["n_updates"]))
    d_attempts = len(fc["attempt_log"]) - len(fi["attempt_log"])
    d_kappa = (int(fc["kappa_violations"])
               - int(fi["kappa_violations"]))
    expected_fed = d_attempts - d_kappa
    if d_updates != expected_fed:
        flags.append({"rule": "R4_rls_stream_identity",
                      "d_n_updates": d_updates,
                      "d_attempts_logged": d_attempts,
                      "d_kappa_violations": d_kappa,
                      "expected_fed": expected_fed})

    return {"flags": flags, "pass": not flags,
            "rules": ["R1: per-entity position jump > max(3*sigma,1.0) (AL8)",
                      "R2: rho_hat ratio > 3x either way (AL8)",
                      "R3: cal frontier promised increment > 1e5 (AL8)",
                      "R4: RLS stream accounting identity d_updates == "
                      "d_attempts - d_kappa (uv5-new, threshold-free)"]}


# ---- channel B (same-world fork regression, uv4v2 agents) --------------------

def run_same_world_check_uv5(condition: str, main_seed: int,
                             actions_up_to_t: list,
                             incumbent: UV5Snapshot, candidate: UV5Snapshot,
                             horizon: int, agent_kwargs: dict) -> dict:
    """Replay the main life's actions to the fork, then continue two arms."""
    from uv4_agent import UV4Agent

    out: dict[str, Any] = {}
    for arm, snap in (("incumbent", incumbent), ("candidate", candidate)):
        cfg = perturbed_world(condition, main_seed)
        env = ViabilityEnv(cfg)
        agent = UV4Agent(cfg, **agent_kwargs)
        agent.reset()
        obs = env.reset()
        for a in actions_up_to_t:
            r = env.step(a)
            obs = r.observation
        fork_t = obs.step
        restore_uv5(agent, snap)
        steps = 0
        while obs.alive and obs.step < horizon:
            action = agent.act(obs)
            result = env.step(action)
            agent.learn_step(action, result.info, result.observation)
            obs = result.observation
            steps += 1
        out[f"{arm}_steps"] = steps
        out[f"{arm}_alive"] = bool(obs.alive)
        out["fork_t"] = fork_t
    out["diff"] = out["candidate_steps"] - out["incumbent_steps"]
    return out


# ---- channel A (audit-only) ---------------------------------------------------

def run_val_life_uv5(condition: str, val_seed: int, snap: UV5Snapshot,
                     agent_kwargs: dict, horizon: int) -> int:
    from uv4_agent import UV4Agent

    cfg = perturbed_world(condition, val_seed)
    env = ViabilityEnv(cfg)
    agent = UV4Agent(cfg, **agent_kwargs)
    agent.reset()
    restore_uv5(agent, snap)
    obs = env.reset()
    steps = 0
    for _ in range(horizon):
        if not obs.alive:
            break
        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        steps += 1
    return steps


def run_fresh_world_audit(condition: str, incumbent: UV5Snapshot,
                          candidate: UV5Snapshot, agent_kwargs: dict,
                          k: int = 5, val_horizon: int = VAL_HORIZON_DEFAULT,
                          val_seeds=None) -> dict:
    """A channel, AUDIT-ONLY: paired fresh-world short lives."""
    seeds = list(val_seeds if val_seeds is not None
                 else VAL_SEEDS.get(condition, ())[:k])
    cand_surv, inc_surv, diffs = [], [], []
    for sv in seeds[:k]:
        sc = run_val_life_uv5(condition, sv, candidate, agent_kwargs, val_horizon)
        si = run_val_life_uv5(condition, sv, incumbent, agent_kwargs, val_horizon)
        cand_surv.append(sc)
        inc_surv.append(si)
        diffs.append(float(sc - si))
    mean = sum(diffs) / len(diffs) if diffs else 0.0
    lo, hi = paired_bootstrap_ci(diffs) if diffs else (0.0, 0.0)
    return {"k": len(seeds[:k]), "val_horizon": val_horizon, "seeds": seeds[:k],
            "diffs": diffs, "mean_diff": mean, "ci95": [lo, hi],
            "would_gate_pass": bool(mean >= 0.0 and lo >= -5.0),
            "note": "audit-only; never gates in uv5 (AL8 CAB lesson)"}


# ---- combined verdict ----------------------------------------------------------

def run_verification_uv5(incumbent: UV5Snapshot, candidate: UV5Snapshot,
                         condition: str, main_seed: int,
                         actions_up_to_t: list, horizon: int,
                         agent_kwargs: dict,
                         channels: str = "CB") -> UV5VerificationReport:
    """C then B; verdict PROMOTE iff all registered channels pass."""
    rep = UV5VerificationReport(
        incumbent_digest=incumbent.digest,
        candidate_digest=candidate.digest,
        channels=channels)
    if incumbent.digest == candidate.digest:
        rep.auto_noop = True
        rep.verdict = "PROMOTE"
        rep.gate = {"reason": "digest identical -> no-op update"}
        return rep

    t0 = time.perf_counter()
    cons = run_consistency_check_uv5(incumbent, candidate)
    rep.gate["consistency"] = cons
    if not cons["pass"]:
        rep.gate["consistency_pass"] = False
        rep.gate["verdict_reason"] = "consistency_pre_gate_failed"
        if "B" in channels:
            sw = run_same_world_check_uv5(condition, main_seed,
                                          actions_up_to_t, incumbent,
                                          candidate, horizon, agent_kwargs)
            rep.diff_b = sw["diff"]
            rep.fork_t = sw["fork_t"]
            rep.gate["same_world_diff_diagnostic"] = sw["diff"]
        rep.elapsed_s = time.perf_counter() - t0
        rep.verdict = "REJECT"
        return rep
    rep.gate["consistency_pass"] = True

    if "B" in channels:
        sw = run_same_world_check_uv5(condition, main_seed, actions_up_to_t,
                                      incumbent, candidate, horizon,
                                      agent_kwargs)
        rep.diffs_b = [sw["diff"]]
        rep.diff_b = sw["diff"]
        rep.fork_t = sw["fork_t"]
        rep.gate["same_world_pass"] = sw["diff"] >= 0
        rep.gate["channel_B_rule"] = ("reject if candidate dies earlier than "
                                      "incumbent in the true world (diff<0)")
    else:
        rep.gate["same_world_pass"] = True
        rep.gate["channel_B"] = f"skipped (channels={channels})"

    rep.elapsed_s = time.perf_counter() - t0
    rep.verdict = ("PROMOTE" if (rep.gate.get("consistency_pass")
                                 and rep.gate["same_world_pass"]) else "REJECT")
    return rep
