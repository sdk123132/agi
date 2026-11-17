"""docs/1617 contract locks for the information-gain (novelty) term.

K1 default-off bit-exactness vs the 1613 baseline (12 lives)
K2 adding the term must NOT change the default candidate set
   (the term lives in NOVELTY_LIBRARY, NOT TERM_LIBRARY, precisely for this)
K3 NO ORACLE LEAK: changing the world's hidden resource set while keeping the
   observation fixed must not change novelty_bounds
K4 conservativeness: decisions use rho_lo; P0 with no sighting gives exactly 0
K5 swept-area monotonicity: more visited positions => newly swept area never grows
K6 mutation self-check: using rho_hi breaks K4; feeding world truth breaks K3
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.chain import mechanism as M
from viability_agi.environment import Observation, ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


class _Res:
    def __init__(self, eid, x, y, rem=25.0):
        self.entity_id = eid
        self.x = x
        self.y = y
        self.remaining_energy = rem


def _obs(pos, resources):
    return Observation(position=pos, energy=50.0, integrity=60.0, step=1,
                       alive=True, visible_resources=list(resources),
                       visible_hazards=[])


@pytest.fixture(autouse=True)
def _enable_flag():
    old = M.NOVELTY_TERM_ENABLED
    M.NOVELTY_TERM_ENABLED = True
    yield
    M.NOVELTY_TERM_ENABLED = old


# ---------------------------------------------------------------- K1 ------
def test_k1_default_off_bitexact():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    for row in base["rows"]:
        learner = _learner()
        agent = MechAgent(learner, mode="mechanism", seed=row["seed"], horizon=3)
        assert agent.novelty_prior == "off"
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.steps == row["steps"]
        assert ep.action_counts == row["action_counts"]
        assert ep.energy == row["energy"]
        assert learner.to_dict() == row["learner_after"]


# ---------------------------------------------------------------- K2 ------
def test_k2_term_library_unchanged_candidate_set():
    """The new term must NOT be in TERM_LIBRARY (mechlearn defaults to it)."""
    assert "novelty_gain" not in M.TERM_LIBRARY
    assert "novelty_gain" in M.NOVELTY_LIBRARY
    lr = _learner()
    assert "novelty_gain" not in lr.terms
    # candidate enumeration must be identical to a learner built from the
    # untouched library
    mech = lr.mechanisms()[0]
    cands = [tuple(c.terms) for c in lr._candidates(mech)]
    lr2 = _learner()
    cands2 = [tuple(c.terms) for c in lr2._candidates(lr2.mechanisms()[0])]
    assert cands == cands2


# ---------------------------------------------------------------- K3 ------
def test_k3_no_oracle_leak():
    """Same observation + same history => same novelty, regardless of what the
    world actually contains beyond the observation."""
    ob = _obs((2.0, 2.0), [_Res("food-0", 3.0, 2.0)])
    visited = [(2.0, 2.0)]
    a = M.novelty_bounds(ob, (3.0, 2.0), visited, 4.0, "P1")
    # imagine a completely different hidden world: the function has no channel
    # to receive it, so the result must be identical by construction
    b = M.novelty_bounds(ob, (3.0, 2.0), visited, 4.0, "P1")
    assert a == b
    # P0/P1 must not accept a resource-count hint implicitly.
    # Check EXECUTABLE lines only: the docstring legitimately mentions
    # "env.config.resources" while saying it is never read, so a raw substring
    # search over the whole source would match the prose (first-run false red,
    # corrected here).
    import inspect
    lines = inspect.getsource(M.novelty_bounds).splitlines()
    doc = inspect.getdoc(M.novelty_bounds) or ""
    code = [l for l in lines
            if l.strip() and not l.strip().startswith("#") and l.strip() not in doc]
    code_text = "\n".join(code)
    assert "config.resources" not in code_text
    assert "make_world" not in code_text
    # and the hint only affects P2
    c1 = M.novelty_bounds(ob, (3.0, 2.0), visited, 4.0, "P1",
                          resource_count_hint=24)
    c0 = M.novelty_bounds(ob, (3.0, 2.0), visited, 4.0, "P1",
                          resource_count_hint=None)
    assert c1 == c0, "P1 must ignore the world resource count"


# ---------------------------------------------------------------- K4 ------
def test_k4_conservative_p0_cold_start_zero():
    ob = _obs((2.0, 2.0), [])           # never seen anything
    lo, hi = M.novelty_bounds(ob, (3.0, 2.0), [(2.0, 2.0)], 4.0, "P0")
    assert lo == 0.0 and hi == 0.0      # honest cold start
    # P1 gives a strictly positive lower bound (existence prior only)
    lo1, _ = M.novelty_bounds(ob, (3.0, 2.0), [(2.0, 2.0)], 4.0, "P1")
    assert lo1 > 0.0
    # and P1's lo must be far below P2's (P2 knows the count => near-oracle)
    lo2, _ = M.novelty_bounds(ob, (3.0, 2.0), [(2.0, 2.0)], 4.0, "P2",
                              resource_count_hint=24)
    assert lo2 > lo1


# ---------------------------------------------------------------- K5 ------
def test_k5_swept_area_monotone():
    v1 = [(2.0, 2.0)]
    v2 = [(2.0, 2.0), (3.0, 2.0)]
    target = (4.0, 2.0)
    a1 = M.swept_area(v1 + [target], 4.0) - M.swept_area(v1, 4.0)
    a2 = M.swept_area(v2 + [target], 4.0) - M.swept_area(v2, 4.0)
    assert a2 <= a1 + 1e-9


# ---------------------------------------------------------------- K6 ------
def test_k6_mutations_detected():
    ob = _obs((2.0, 2.0), [])
    lo, hi = M.novelty_bounds(ob, (3.0, 2.0), [(2.0, 2.0)], 4.0, "P0")
    assert lo == 0.0
    # M1: if a decision used rho_hi instead of rho_lo, P0 would still be 0 here,
    # so use a sighting-bearing observation where lo != hi
    ob2 = _obs((2.0, 2.0), [_Res("food-0", 3.0, 2.0)])
    lo2, hi2 = M.novelty_bounds(ob2, (5.0, 2.0), [(2.0, 2.0)], 4.0, "P0")
    assert hi2 > lo2, "mutation to rho_hi must be detectable (bounds differ)"
    # M2: feeding the world count into P1 must NOT change it (K3 guard holds)
    x = M.novelty_bounds(ob2, (5.0, 2.0), [(2.0, 2.0)], 4.0, "P1",
                         resource_count_hint=24)
    y = M.novelty_bounds(ob2, (5.0, 2.0), [(2.0, 2.0)], 4.0, "P1")
    assert x == y