"""docs/1415/1416: contract tests for the CERTIFICATION-ENABLED path.

Why this file exists (docs/1415 s4):
  The existing 9 contract tests all passed while every certify_constraint=True
  agent was broken. Reason: they only exercise the DEFAULT branch
  (certify_constraint=False), which returns early in _perceive before touching
  any certification state, or they call internal helpers directly.
  => "default branch is bit-identical" being green does NOT imply the enabled
     branch can even start. This file closes that coverage gap.

Contracts:
  1. CertTTLAgent(certify_constraint=True) initialises certification state
  2. HazardFlagAgent() (certify_constraint defaults True) can run a action loop
  3. the six-flag R5c configuration can run a action loop
  4. cert_delta is readable after construction (lazy property needs self.r)
  5. certification actually fires (non-zero denominator, patch 2)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pytest  # noqa: E402

from cert_ttl_agent import CertTTLAgent  # noqa: E402
from hazard_flag_agent import HazardFlagAgent  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

V015 = dict(plan=True, marginal_pricing=True, frontier_pick="cells",
            harvest_first=True)
R5C = dict(p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
           v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest")


def _run(agent, cfg, n=150):
    env = ViabilityEnv(cfg)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(n):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return steps


def test_cert_ttl_enabled_initialises_state():
    cfg = perturbed_world("clean", 5400000)
    ag = CertTTLAgent(cfg, certify_constraint=True, cert_ttl=3, **V015)
    for attr in ("c_last_vis", "c_regions", "c_regions_in", "cert_claims",
                 "n_cert_in", "n_cert_out", "r"):
        assert hasattr(ag, attr), f"certification state '{attr}' missing"


def test_cert_delta_readable_after_construction():
    cfg = perturbed_world("clean", 5400000)
    ag = CertTTLAgent(cfg, certify_constraint=True, cert_ttl=3, **V015)
    d = ag.cert_delta          # must not raise; needs self.r
    assert d >= 0.0


def test_cert_ttl_enabled_runs_action_loop():
    cfg = perturbed_world("clean", 5400000)
    ag = CertTTLAgent(cfg, certify_constraint=True, cert_ttl=3, **V015)
    assert _run(ag, cfg) > 0


def test_hazard_flag_default_runs_action_loop():
    # HazardFlagAgent defaults certify_constraint=True
    cfg = perturbed_world("clean", 5400000)
    ag = HazardFlagAgent(cfg, **V015)
    assert _run(ag, cfg) > 0


def test_r5c_six_flags_runs_action_loop():
    cfg = perturbed_world("clean", 5400000)
    ag = HazardFlagAgent(cfg, **R5C, **V015)
    assert _run(ag, cfg) > 0


def test_certification_branch_actually_fires():
    """Non-zero denominator (institutional patch 2): a green smoke test that
    never enters the certification branch would be worthless."""
    cfg = perturbed_world("clean", 5400000)
    ag = CertTTLAgent(cfg, certify_constraint=True, cert_ttl=3, **V015)
    _run(ag, cfg, n=300)
    assert len(ag.cert_claims) > 0, "certification branch never entered"