"""Contract tests for v0.4 mechanism edges.

Two things are pinned here that the interval representation could not express:

  * the min-deletion soundness theorem, clause by clause (docs/948 §2.3);
  * cross-action parameter identifiability -- the fact that refutes docs/946's
    general claim. docs/946 is right that MOVE alone cannot split passive from
    move_cost; it is wrong that passive observation cannot, because SENSE carries
    no gain term and pins passive on its own.
"""

from __future__ import annotations

import os
import sys
from dataclasses import replace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.chain import (  # noqa: E402
    Anchor, Mechanism, MechLearner, Param, ParamStore, Transition,
)
from viability_agi.chain.mechanism import (  # noqa: E402
    combine, evaluate, gate_edges, holds, resource_gate, width,
)
from viability_agi.environment import (  # noqa: E402
    Action, ActionType, Observation, ObservedEntity,
)


def obs(energy=50.0, integrity=60.0, position=(0.0, 0.0), resources=(), hazards=(), t=0):
    return Observation(position=position, energy=energy, integrity=integrity, step=t,
                       alive=True, visible_resources=tuple(resources),
                       visible_hazards=tuple(hazards))


def food(x, y, remaining=25.0, eid="food-0"):
    return ObservedEntity(eid, "resource", x, y, remaining)


def anch(n):
    return Anchor(log="t.jsonl", step=n, record_hash=f"{n:064x}")


def ev(pre, kind, d_energy, d_integrity=0.0, n=0, info=None, dx=0.0, dy=0.0):
    post = replace(pre, energy=max(0.0, pre.energy + d_energy),
                   integrity=max(0.0, pre.integrity + d_integrity), step=pre.step + 1)
    return Transition(pre=pre, action=Action(kind, dx, dy), post=post,
                      info=dict(info or {}), anchor=anch(n))


# -- counted brackets ----------------------------------------------------
def test_tighten_intersects_and_records_the_anchor_that_moved_a_bound():
    s = ParamStore([Param("p")])
    s.tighten("p", lo=1.0, anchor=anch(1))
    s.tighten("p", lo=0.5, anchor=anch(2))
    p = s.get("p")
    assert p.lo == 1.0 and p.lo_anchor.step == 1, "a weaker inequality must not move the anchor"
    s.tighten("p", hi=3.0, anchor=anch(3))
    s.tighten("p", hi=9.0, anchor=anch(4))
    assert s.get("p").hi == 3.0 and s.get("p").hi_anchor.step == 3


def test_contradictory_forcings_give_an_empty_bracket_which_refutes_the_form():
    s = ParamStore([Param("p")])
    s.tighten("p", lo=5.0, hi=5.0, anchor=anch(1))
    s.tighten("p", lo=2.0, hi=2.0, anchor=anch(2))
    p = s.get("p")
    assert p.lo > p.hi, "the intersection is empty"
    assert p.identified and not p.pinned


def test_put_overwrites_a_derived_quantity_while_tighten_never_widens():
    s = ParamStore([Param("edge", 1.0, 1.0)])
    s.tighten("edge", lo=0.5, hi=1.5)
    assert (s.get("edge").lo, s.get("edge").hi) == (1.0, 1.0)
    s.put(Param("edge", 0.5, 1.5))
    assert (s.get("edge").lo, s.get("edge").hi) == (0.5, 1.5)


def test_only_a_lower_bound_is_reported_as_unidentified_not_as_a_point():
    p = Param("cap", lo=25.0)
    assert not p.identified and not p.pinned
    assert p.value() == 25.0


# -- the min-deletion theorem, clause by clause --------------------------
def test_min_deletion_of_a_nonneg_term_is_a_sound_upper_bound():
    """g = min(A,B,C); delete C -> u = min(A,B) >= g, so [0,u] contains the truth."""
    terms = {"A": (3.0, 3.0), "B": (7.0, 7.0), "C": (5.0, 5.0)}
    g = combine("min", list(terms.values()))
    u = combine("min", [terms["A"], terms["B"]])
    assert g == (3.0, 3.0) and u == (3.0, 3.0)
    assert u[1] >= g[1] and 0.0 <= g[0]


def test_min_deletion_still_answers_when_the_deleted_term_was_the_binding_one():
    terms = {"A": (9.0, 9.0), "B": (8.0, 8.0), "C": (2.0, 2.0)}
    g = combine("min", list(terms.values()))
    u = combine("min", [terms["A"], terms["B"]])
    assert g == (2.0, 2.0) and u == (8.0, 8.0)
    assert u[1] >= g[1], "the bound loosens but never excludes the truth"


def test_deleting_a_min_term_from_a_mechanism_keeps_a_form():
    m = Mechanism("m", ActionType.FORAGE, "energy", "min",
                  ("const", "headroom", "rem_nearest"))
    reduced = m.delete_term("rem_nearest")
    assert reduced is not None and reduced.terms == ("const", "headroom")
    assert reduced.op == "min"


def test_deleting_an_unknown_sign_sum_term_must_abstain():
    m = Mechanism("m", ActionType.FORAGE, "energy", "sum", ("const", "headroom"))
    assert m.delete_term("const") is None, "an unknown-sign sum term cannot be bounded"


def test_deleting_a_known_sign_sum_term_is_allowed():
    m = Mechanism("m", ActionType.MOVE, "energy", "sum", ("move_cost", "headroom"))
    assert m.delete_term("headroom") is not None
    assert m.delete_term("move_cost") is not None


def test_deleting_the_last_term_abstains_rather_than_emitting_zero():
    m = Mechanism("m", ActionType.FORAGE, "energy", "min", ("rem_nearest",))
    assert m.delete_term("rem_nearest") is None


def test_deleting_an_absent_term_is_the_identity():
    m = Mechanism("m", ActionType.MOVE, "energy", "sum", ("move_cost",))
    assert m.delete_term("headroom") is m


# -- the three-way sensor gate -------------------------------------------
def _gate_params(hit, miss):
    s = ParamStore([Param("passive", 1.0, 1.0), Param("max_energy", 100.0, 100.0),
                    Param("gate_hit_edge", hit, hit), Param("gate_miss_edge", miss, miss)])
    return s


def test_gate_is_three_way_not_two_way():
    s = _gate_params(0.6, 1.4)
    assert resource_gate(obs(resources=[food(0.3, 0.0)]), s) == "hit"
    assert resource_gate(obs(resources=[food(2.0, 0.0)]), s) == "miss"
    assert resource_gate(obs(resources=[food(1.0, 0.0)]), s) == "ambiguous"


def test_gate_hit_side_is_strict_so_a_counted_miss_is_never_called_a_hit():
    s = _gate_params(0.6673, 1.4426)
    assert resource_gate(obs(resources=[food(0.6673, 0.0)]), s) != "hit"


def test_no_visible_resource_is_a_certain_miss():
    assert resource_gate(obs(), _gate_params(0.6, 1.4)) == "miss"


def test_ambiguous_gate_emits_an_interval_that_contains_both_outcomes():
    s = ParamStore([Param("passive", 1.0, 1.0), Param("max_energy", 100.0, 100.0),
                    Param("forage_cap", 25.0), Param("gate_hit_edge", 0.6, 0.6),
                    Param("gate_miss_edge", 1.4, 1.4)])
    m = Mechanism("m", ActionType.FORAGE, "energy", "min", ("rem_nearest",), gate="resource")
    pre = obs(energy=50.0, resources=[food(1.0, 0.0)])
    lo, hi = evaluate(m, pre, Action.forage(), s)
    assert lo == 49.0, "a miss is still possible"
    assert hi == 74.0, "a full bite is still possible"
    assert hi > lo


# -- cross-action identifiability (the docs/946 correction) --------------
def test_sense_alone_pins_passive_and_then_move_pins_move_cost_separately():
    learner = MechLearner()
    for i in range(4):
        learner.observe_fit(ev(obs(energy=50.0 - i), ActionType.SENSE, -1.0, n=i))
    assert learner.params.get("passive").pinned
    assert learner.params.get("passive").lo == pytest.approx(1.0)
    for i in range(4):
        learner.observe_fit(ev(obs(energy=40.0 - i), ActionType.MOVE, -2.5, n=10 + i))
    for i in range(4):
        learner.observe_validation(ev(obs(energy=30.0 - i), ActionType.MOVE, -2.5, n=30 + i))
        learner.observe_validation(ev(obs(energy=70.0 - i), ActionType.SENSE, -1.0, n=40 + i))
    learner.revise()
    assert learner.params.get("move_cost").pinned
    assert learner.params.get("move_cost").lo == pytest.approx(1.5)


def test_move_alone_cannot_split_passive_from_move_cost_reproducing_docs_946():
    learner = MechLearner()
    for i in range(6):
        learner.observe_fit(ev(obs(energy=50.0 - i), ActionType.MOVE, -2.5, n=i))
        learner.observe_validation(ev(obs(energy=30.0 - i), ActionType.MOVE, -2.5, n=20 + i))
    learner.revise()
    assert not learner.params.get("passive").pinned, "docs/946 is right within this scope"


def test_a_shared_parameter_survives_deleting_the_mechanism_that_used_it():
    learner = MechLearner()
    for i in range(4):
        learner.observe_fit(ev(obs(energy=50.0 - i), ActionType.SENSE, -1.0, n=i))
        learner.observe_fit(ev(obs(energy=40.0 - i), ActionType.MOVE, -2.5, n=10 + i))
    learner.revise()
    before = learner.predict(obs(energy=30.0), Action.sense())
    del learner.energy[ActionType.MOVE]
    assert learner.params.get("passive").pinned, "inheritance lives in the store, not the edge"
    assert learner.predict(obs(energy=30.0), Action.sense()) == before


# -- ceiling identification ----------------------------------------------
def test_ceiling_needs_a_plateau_not_a_single_overprediction():
    learner = MechLearner()
    learner.observe_fit(ev(obs(energy=50.0), ActionType.MOVE, -2.5, n=0))
    assert not learner.params.get("max_energy").identified, "one MOVE overshoot is not a ceiling"
    learner.observe_fit(ev(obs(energy=99.0), ActionType.FORAGE, 1.0, n=1,
                           info={"consumed_resource_id": "food-0"}))
    learner.observe_fit(ev(obs(energy=98.0), ActionType.FORAGE, 2.0, n=2,
                           info={"consumed_resource_id": "food-0"}))
    ceiling = learner.params.get("max_energy")
    assert ceiling.pinned and ceiling.lo == pytest.approx(100.0)


# -- decoys and parsimony ------------------------------------------------
def test_decoy_terms_are_offered_and_not_used():
    learner = MechLearner()
    assert "粮余低于10" in learner.terms and "step奇偶" in learner.terms
    for i in range(6):
        learner.observe_fit(ev(obs(energy=50.0 - i), ActionType.SENSE, -1.0, n=i))
        learner.observe_fit(ev(obs(energy=40.0 - i), ActionType.MOVE, -2.5, n=20 + i))
        learner.observe_validation(ev(obs(energy=30.0 - i), ActionType.MOVE, -2.5, n=40 + i))
        learner.observe_validation(ev(obs(energy=70.0 - i), ActionType.SENSE, -1.0, n=60 + i))
    learner.revise()
    used = {t for m in learner.mechanisms() for t in m.terms}
    assert not (used & {"粮余低于10", "粮余低于20", "step奇偶", "integrity"})
    assert learner.accepts >= 1, "the check is vacuous unless a form was actually accepted"


# -- serialization -------------------------------------------------------
def test_learner_round_trips_through_json_without_losing_brackets_or_anchors():
    learner = MechLearner()
    for i in range(4):
        learner.observe_fit(ev(obs(energy=50.0 - i), ActionType.SENSE, -1.0, n=i))
    restored = MechLearner.from_dict(learner.to_dict())
    assert restored.params.get("passive").lo == learner.params.get("passive").lo
    assert restored.params.get("passive").lo_anchor.step == 0
    assert restored.explain() == learner.explain()


def test_prediction_is_deterministic_and_carries_no_probability():
    learner = MechLearner()
    for i in range(4):
        learner.observe_fit(ev(obs(energy=50.0 - i), ActionType.SENSE, -1.0, n=i))
    a = learner.predict(obs(energy=30.0), Action.sense())
    b = learner.predict(obs(energy=30.0), Action.sense())
    assert a == b
    assert all(isinstance(v, tuple) and len(v) == 2 for v in a.values())
    assert width(a) == 0.0