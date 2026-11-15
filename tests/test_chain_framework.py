"""Contract tests for the causal-chain framework.

These tests pin the properties that make it a causal chain rather than a lookup table:
specificity ordering, subsumption, composition through the body state, refutation by a
single concrete event, and an accept/rollback rule that uses no probability.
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
    Anchor, CausalChain, ChainAgent, ChainLearner, ChainObserver, Claim, Effect, Transition,
)
from viability_agi.environment import (  # noqa: E402
    Action, ActionType, Observation, ObservedEntity, ViabilityEnv,
)


def make_obs(energy=50.0, integrity=60.0, position=(0.0, 0.0), resources=(), hazards=()):
    return Observation(
        position=position, energy=energy, integrity=integrity, step=0, alive=True,
        visible_resources=tuple(resources), visible_hazards=tuple(hazards),
    )


def food(x, y, remaining=25.0, eid="food-0"):
    return ObservedEntity(eid, "resource", x, y, remaining)


def hazard(x, y, eid="hazard-0"):
    return ObservedEntity(eid, "hazard", x, y, None)


def step(pre, kind, d_energy, d_integrity=0.0, anchor=None):
    post = replace(pre, energy=pre.energy + d_energy, integrity=pre.integrity + d_integrity)
    return Transition(pre=pre, action=Action(kind), post=post, info={}, anchor=anchor)


def anchor(name, n):
    return Anchor(log=name, step=n, record_hash=f"{n:064x}")


# -- effects and claims --------------------------------------------------
def test_effect_is_a_crisp_interval_and_widens_only_outward():
    effect = Effect.exact(-2.5, 0.0)
    assert effect.holds(-2.5, 0.0)
    assert not effect.holds(-1.0, 0.0)
    wider = effect.widen_to(-1.0, 0.0)
    assert wider.holds(-2.5, 0.0) and wider.holds(-1.0, 0.0)
    assert wider.width > effect.width


def test_contradictory_condition_is_rejected():
    chain = CausalChain()
    bad = Claim("C01", ("有粮可见", "无粮可见"), ActionType.FORAGE, Effect.exact(-1.0, 0.0))
    with pytest.raises(ValueError):
        chain.add(bad)


def test_most_specific_claim_wins_and_is_a_child_of_the_general_one():
    general = Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0))
    specific = Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(20.0, 0.0))
    chain = CausalChain([general, specific])
    obs = make_obs(resources=[food(0.5, 0.0)])
    assert chain.predict(obs, ActionType.FORAGE).claim_id == "C02"
    assert [c.id for c in chain.parents(specific)] == ["C01"]
    assert chain.predict(make_obs(), ActionType.FORAGE).claim_id == "C01"


def test_retired_claim_stays_readable_but_stops_answering():
    claim = Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0))
    chain = CausalChain([claim])
    claim.retired_by = "C02"
    assert chain.predict(make_obs(), ActionType.FORAGE) is None
    assert "已退役" in chain.explain()


# -- derivation ----------------------------------------------------------
def test_derivation_composes_through_the_body_state():
    chain = CausalChain([
        Claim("C01", (), ActionType.MOVE, Effect.exact(-2.5, 0.0)),
        Claim("C02", ("油低于40",), ActionType.FORAGE, Effect.exact(20.0, 0.0)),
    ])
    obs = make_obs(energy=42.0)
    assert not chain.do(obs, [ActionType.FORAGE]).fully_known
    derivation = chain.do(obs, [ActionType.MOVE, ActionType.FORAGE])
    assert derivation.fully_known
    assert [s.claim_id for s in derivation.steps] == ["C01", "C02"]
    assert derivation.final_energy == pytest.approx(59.5)


def test_derivation_declares_ignorance_instead_of_guessing():
    chain = CausalChain([Claim("C01", (), ActionType.MOVE, Effect.exact(-2.5, 0.0))])
    derivation = chain.do(make_obs(), [ActionType.SENSE])
    assert not derivation.fully_known
    assert derivation.steps[0].claim_id is None
    assert "未知" in derivation.show()


def test_derivation_stops_at_predicted_death():
    chain = CausalChain([Claim("C01", (), ActionType.MOVE, Effect.exact(-2.5, 0.0))])
    derivation = chain.do(make_obs(energy=3.0), [ActionType.MOVE] * 5)
    assert not derivation.survives
    assert len(derivation.steps) == 2


# -- induction and refutation --------------------------------------------
def test_first_sighting_induces_then_one_event_refutes():
    learner = ChainLearner()
    bare = make_obs()
    assert learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 1))) is None
    assert learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 2))) is None
    refutation = learner.observe_fit(
        step(make_obs(resources=[food(0.5, 0.0)]), ActionType.FORAGE, 20.0, anchor=anchor("a", 3))
    )
    assert refutation is not None
    claim = learner.chain.claims[refutation.claim_id]
    assert len(claim.support) == 2 and len(claim.refutations) == 1
    assert "反例" in learner.chain.explain()


def test_refutation_refuses_a_vacuous_widening_and_grows_a_child_instead():
    learner = ChainLearner()
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    rich = make_obs(resources=[food(0.5, 0.0)])
    learner.observe_fit(step(rich, ActionType.FORAGE, 20.0, anchor=anchor("a", 3)))
    # -1 -> +20 spans 21 energy units: wider than one move step, so it says nothing.
    assert learner._pending and all(c.kind == "split" for c in learner._pending)
    for candidate in learner._pending:
        grown = candidate.chain.claims[candidate.new_id]
        assert len(grown.when) == 1
        assert "refine:" in grown.origin
        assert grown.then.width <= learner.max_width
        assert candidate.chain.claims["C01"].exceptions == (grown.when,)


def test_a_small_widening_is_still_allowed():
    learner = ChainLearner()
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -2.5, anchor=anchor("a", 1)))
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 2)))
    assert [c.kind for c in learner._pending] == ["widen"]
    assert learner._pending[0].chain.claims["C01"].then.width == pytest.approx(1.5)


def test_separator_excludes_support_rather_than_being_picked_at_random():
    learner = ChainLearner()
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    claim = learner.chain.claims["C01"]
    rich = make_obs(resources=[food(0.5, 0.0)])
    chosen = learner._separators(claim, step(rich, ActionType.FORAGE, 20.0))
    from viability_agi.chain import predicates
    assert chosen
    for name in chosen:
        assert predicates.holds(name, rich)
        assert not predicates.holds(name, make_obs())


def test_every_maximal_cut_separator_is_proposed_not_just_the_alphabetical_first():
    learner = ChainLearner()
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    rich = make_obs(resources=[food(0.5, 0.0)])
    learner.observe_fit(step(rich, ActionType.FORAGE, 20.0, anchor=anchor("a", 3)))
    conditions = {c.chain.claims[c.new_id].when for c in learner._pending}
    # One counterexample cannot identify its cause: "food visible" and "food within 1"
    # both exclude all the support, so both must go to the held-out worlds for judgment.
    assert ("有粮可见",) in conditions and ("粮在1内",) in conditions
    assert len({c.new_id for c in learner._pending}) == len(learner._pending)


def test_resource_remaining_bins_are_unknown_when_no_food_is_visible():
    from viability_agi.chain import predicates
    full = make_obs(resources=[food(0.5, 0.0, remaining=25.0)])
    depleted = make_obs(resources=[food(0.5, 0.0, remaining=6.0)])
    assert predicates.holds("粮余不低于20", full)
    assert not predicates.holds("粮余不低于20", depleted)
    assert predicates.holds("粮余低于10", depleted)
    assert not predicates.holds("粮余低于10", full)
    # No food is not the same as depleted food: an absent reading must not fire.
    assert not predicates.holds("粮余低于10", make_obs())
    assert not predicates.holds("粮余不低于10", make_obs())
    assert not predicates.consistent(("粮余低于10", "粮余不低于10"))
    assert not predicates.consistent(("油低于80", "油不低于80"))


# -- revision ------------------------------------------------------------
def test_revision_accepts_the_error_removing_candidate_and_rolls_back_the_other():
    learner = ChainLearner()
    bare = make_obs()
    learner.observe_fit(step(bare, ActionType.FORAGE, -2.5, anchor=anchor("a", 1)))
    learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 2)))
    learner.observe_fit(
        step(make_obs(resources=[food(0.5, 0.0)]), ActionType.FORAGE, 20.0, anchor=anchor("a", 3))
    )
    # Held-out world: no food visible, so the refining child cannot apply here.
    learner.observe_validation(step(bare, ActionType.FORAGE, -1.5))
    entries = learner.revise()
    assert entries[0]["kind"] == "accept" and entries[0]["candidate"].startswith("widen")
    assert entries[0]["proposed"]["errors"] == 0
    splits = entries[1:]
    assert splits and all(e["kind"] == "rollback" for e in splits)
    assert all(e["candidate"].startswith("split") for e in splits)
    # Rebasing: each split is applied on top of the accepted widening, so it inherits the
    # wider interval and no longer errors here. It still rolls back because it adds nothing.
    assert all(e["proposed"]["errors"] == 0 for e in splits)
    assert all(e["proposed"]["correct"] == e["incumbent"]["correct"] for e in splits)
    assert learner.chain.claims["C01"].then.holds(-1.5, 0.0)
    assert len(learner.journal) == len(entries)


def test_two_accepts_in_one_round_do_not_undo_each_other():
    learner = ChainLearner()
    bare = make_obs()
    near = make_obs(resources=[food(0.5, 0.0)])
    learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    learner.observe_fit(step(near, ActionType.FORAGE, 24.0, anchor=anchor("a", 2)))
    learner.observe_fit(step(bare, ActionType.MOVE, -2.5, anchor=anchor("a", 3)))
    learner.observe_fit(
        step(make_obs(hazards=[ObservedEntity("h0", "hazard", 0.5, 0.0)]),
             ActionType.MOVE, -2.5, -12.0, anchor=anchor("a", 4))
    )
    # Held-out worlds make both refinements worth keeping.
    learner.observe_validation(step(near, ActionType.FORAGE, 24.0))
    learner.observe_validation(
        step(make_obs(hazards=[ObservedEntity("h0", "hazard", 0.5, 0.0)]),
             ActionType.MOVE, -2.5, -12.0)
    )
    entries = learner.revise()
    assert sum(e["kind"] == "accept" for e in entries) >= 2
    # Each accepted edit must still be present: a snapshot accept would have dropped one.
    assert any(c.when for c in learner.chain.active() if c.do is ActionType.FORAGE)
    assert any(c.when for c in learner.chain.active() if c.do is ActionType.MOVE)
    for claim in learner.chain.active():
        if claim.when:
            assert any(
                set(region) <= set(claim.when)
                for parent in learner.chain.parents(claim)
                for region in parent.exceptions
            ), f"{claim.id} was accepted without carving its region out of the parent"


def test_a_carved_out_region_survives_the_deletion_of_the_child_that_recorded_it():
    learner = ChainLearner()
    bare = make_obs()
    rich = make_obs(resources=[food(0.5, 0.0)])
    learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    learner.observe_fit(step(rich, ActionType.FORAGE, 20.0, anchor=anchor("a", 2)))
    learner.observe_validation(step(rich, ActionType.FORAGE, 20.0))
    learner.revise()

    child_id = learner.chain.predict(rich, ActionType.FORAGE).claim_id
    assert child_id != "C01"
    assert learner.chain.claims["C01"].exceptions

    reduced = learner.chain.copy()
    del reduced.claims[child_id]
    # The parent was refuted here, so it must abstain rather than answer wrongly.
    assert reduced.predict(rich, ActionType.FORAGE) is None
    # Where it was never refuted it still answers: subsumption survives where it is sound.
    assert reduced.predict(bare, ActionType.FORAGE).claim_id == "C01"


def test_a_rolled_back_child_leaves_no_carve_out_behind():
    learner = ChainLearner()
    bare = make_obs()
    learner.observe_fit(step(bare, ActionType.FORAGE, -2.5, anchor=anchor("a", 1)))
    learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 2)))
    learner.observe_fit(
        step(make_obs(resources=[food(0.5, 0.0)]), ActionType.FORAGE, 20.0, anchor=anchor("a", 3))
    )
    learner.observe_validation(step(bare, ActionType.FORAGE, -1.5))
    learner.revise()
    assert learner.chain.claims["C01"].exceptions == ()
    assert len(learner.chain.claims) == 1


def test_root_claim_is_written_as_a_default_not_a_universal_law():
    learner = ChainLearner()
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    claim = learner.chain.claims["C01"]
    assert "缺省" in claim.sentence() and "无条件" not in claim.sentence()
    assert "单例外推" in claim.origin


def test_uncarved_parent_child_disagreement_is_reported_then_cleared():
    parent = Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0))
    child = Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(24.0, 0.0))
    chain = CausalChain([parent, child])
    conflicts = chain.contradictions()
    assert len(conflicts) == 1
    assert (conflicts[0]["unsafe_fallback"], conflicts[0]["answers_for"]) == ("C01", "C02")
    assert conflicts[0]["relation"] == "entailment_parent"
    parent.exceptions = (("粮在1内",),)
    assert chain.contradictions() == []


def test_a_child_inside_its_parents_interval_is_not_a_contradiction():
    parent = Claim("C01", (), ActionType.MOVE, Effect(-2.5, -0.5))
    child = Claim("C02", ("险在1内",), ActionType.MOVE, Effect.exact(-2.5, 0.0))
    assert CausalChain([parent, child]).contradictions() == []


# -- docs/930: entailment closure, region uniqueness, sibling exclusion ----
def test_nested_bins_are_ordered_by_meaning_not_by_spelling():
    from viability_agi.chain import predicates
    assert predicates.region_contains(("粮余低于10",), ("粮余低于20",))
    assert not predicates.region_contains(("粮余低于20",), ("粮余低于10",))
    assert predicates.region_contains(("粮在1内",), ("有粮可见",))
    inner = Claim("C01", ("粮余低于10",), ActionType.FORAGE, Effect.exact(4.5, 0.0))
    outer = Claim("C02", ("粮余低于20",), ActionType.FORAGE, Effect.exact(9.0, 0.0))
    assert outer.subsumes(inner) and not inner.subsumes(outer)
    assert not predicates.consistent(("粮在1内", "粮远于2"))


def test_a_redundant_condition_does_not_make_a_second_region():
    from viability_agi.chain import predicates
    assert predicates.canonical(("粮在1内", "有粮可见")) == ("粮在1内",)
    a = Claim("C01", ("粮在1内", "有粮可见"), ActionType.FORAGE, Effect.exact(24.0, 0.0))
    b = Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(-1.0, 0.0))
    assert a.when == b.when
    with pytest.raises(ValueError, match="at most one live edge"):
        CausalChain([a, b])


def test_specificity_follows_containment_even_when_the_general_edge_names_more():
    # 油低于40 implies 油低于70 and 油低于80, so one name beats two here.
    chain = CausalChain([
        Claim("C01", ("油低于70", "油低于80"), ActionType.FORAGE, Effect.exact(-1.0, 0.0)),
        Claim("C02", ("油低于40",), ActionType.FORAGE, Effect.exact(20.0, 0.0)),
    ])
    assert chain.predict(make_obs(energy=30.0), ActionType.FORAGE).claim_id == "C02"


def test_overlapping_siblings_both_abstain_in_the_contested_region():
    chain = CausalChain([
        Claim("C01", ("粮在1内",), ActionType.FORAGE, Effect.exact(24.0, 0.0)),
        Claim("C02", ("险在1内",), ActionType.FORAGE, Effect.exact(-1.0, -12.0)),
    ])
    both = make_obs(resources=[food(0.5, 0.0)], hazards=[hazard(0.5, 0.0)])
    assert len(chain.contradictions()) == 2
    chain.seal()
    assert chain.contradictions() == []
    assert chain.predict(both, ActionType.FORAGE) is None
    # Outside the overlap each edge still answers: the carve is local, not a deletion.
    assert chain.predict(make_obs(resources=[food(0.5, 0.0)]), ActionType.FORAGE).claim_id == "C01"
    assert chain.predict(make_obs(hazards=[hazard(0.5, 0.0)]), ActionType.FORAGE).claim_id == "C02"


def test_seal_is_idempotent_and_never_erases_the_more_specific_edge():
    chain = CausalChain([
        Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0)),
        Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(24.0, 0.0)),
    ])
    first = chain.seal()
    assert first == [("C01", ("粮在1内",))]
    assert chain.seal() == []
    rich = make_obs(resources=[food(0.5, 0.0)])
    assert chain.predict(rich, ActionType.FORAGE).claim_id == "C02"
    assert chain.predict(make_obs(), ActionType.FORAGE).claim_id == "C01"


def test_deleting_the_specific_edge_makes_the_general_one_abstain_not_guess():
    chain = CausalChain([
        Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0)),
        Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(24.0, 0.0)),
    ])
    chain.seal()
    rich = make_obs(resources=[food(0.5, 0.0)])
    reduced = chain.copy()
    del reduced.claims["C02"]
    assert reduced.predict(rich, ActionType.FORAGE) is None


def test_a_safe_fallback_is_kept_so_degradation_still_answers():
    wide = Claim("C01", (), ActionType.FORAGE, Effect(-1.0, 25.0))
    narrow = Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(24.0, 0.0))
    chain = CausalChain([wide, narrow])
    assert chain.seal() == []
    reduced = chain.copy()
    del reduced.claims["C02"]
    rich = make_obs(resources=[food(0.5, 0.0)])
    assert reduced.predict(rich, ActionType.FORAGE).claim_id == "C01"


def test_the_vocabulary_arm_changes_which_separators_can_be_proposed():
    from viability_agi.chain import predicates
    assert set(predicates.VOCABULARIES["no_粮余"]) == set(predicates.REGISTRY) - set(
        predicates.RESOURCE_REMAINING
    )
    rich = make_obs(resources=[food(0.5, 0.0, remaining=5.0)])
    results = {}
    for arm in ("full", "no_粮余"):
        learner = ChainLearner(vocabulary=arm)
        learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
        learner.observe_fit(step(rich, ActionType.FORAGE, 5.0, anchor=anchor("a", 2)))
        results[arm] = {
            c.new_claim.when for c in learner._pending if c.new_claim is not None
        }
    assert any("粮余低于10" in w for w in results["full"])
    assert not any("粮余低于10" in w for w in results["no_粮余"])


def test_a_chain_round_trips_through_its_artifact():
    chain = CausalChain([
        Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0)),
        Claim("C02", ("粮在1内",), ActionType.FORAGE, Effect.exact(24.0, 0.0)),
    ])
    chain.seal()
    back = CausalChain.from_dict(chain.to_dict())
    rich = make_obs(resources=[food(0.5, 0.0)])
    assert back.predict(rich, ActionType.FORAGE).claim_id == "C02"
    assert back.predict(make_obs(), ActionType.FORAGE).claim_id == "C01"
    assert back.contradictions() == chain.contradictions() == []


def test_a_chain_cannot_win_by_staying_silent():
    from viability_agi.chain import score_chain
    talkative = CausalChain([Claim("C01", (), ActionType.FORAGE, Effect(-2.5, 25.0))])
    silent = CausalChain()
    transitions = [step(make_obs(), ActionType.FORAGE, -1.0) for _ in range(10)]
    assert score_chain(talkative, transitions).rank < score_chain(silent, transitions).rank


def test_revision_without_held_out_worlds_does_nothing():
    learner = ChainLearner()
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -2.5, anchor=anchor("a", 1)))
    learner.observe_fit(step(make_obs(), ActionType.FORAGE, -1.0, anchor=anchor("a", 2)))
    assert learner._pending
    assert learner.revise() == []


def test_an_unresolvable_refutation_stays_on_record_instead_of_being_widened_away():
    learner = ChainLearner()
    bare = make_obs()
    learner.observe_fit(step(bare, ActionType.FORAGE, -1.0, anchor=anchor("a", 1)))
    refutation = learner.observe_fit(step(bare, ActionType.FORAGE, 9.0, anchor=anchor("a", 2)))
    # Same conditions, incompatible outcomes, and the gap is too wide to widen:
    # the vocabulary cannot express what separates them, so nothing is proposed.
    assert refutation is not None
    assert learner._pending == []
    assert len(learner.chain.claims["C01"].refutations) == 1
    assert learner.chain.claims["C01"].then.width == 0.0


def test_scoring_counts_events_and_never_returns_a_probability():
    chain = CausalChain([Claim("C01", (), ActionType.FORAGE, Effect.exact(-1.0, 0.0))])
    from viability_agi.chain import score_chain
    score = score_chain(chain, [
        step(make_obs(), ActionType.FORAGE, -1.0),
        step(make_obs(), ActionType.FORAGE, 7.0),
        step(make_obs(), ActionType.SENSE, 0.0),
    ])
    assert (score.errors, score.coverage) == (1, 2)
    assert all(isinstance(v, (int, float)) for v in score.rank)


# -- integration: the receipts must be replayable -------------------------
def test_anchors_resolve_in_a_hash_chained_log_and_the_episode_replays(tmp_path):
    from viability_agi.episode import make_world, run_episode
    from viability_agi.event_log import JsonlEventLog
    from viability_agi.replay import replay

    log_path = tmp_path / "life.jsonl"
    log = JsonlEventLog(log_path)
    learner = ChainLearner()
    agent = ChainAgent(learner, mode="probe", seed=1)
    observer = ChainObserver(learner, log_path, role="fit")
    run_episode(ViabilityEnv(make_world(4242)), agent, horizon=60, log=log,
                transition_observer=observer)

    assert log.verify()
    report = replay(log_path)
    assert report["replayed"], report["mismatches"]

    by_step = {record["step"]: record for record in log.read()}
    anchors = [
        a
        for claim in learner.chain.claims.values()
        for a in claim.support + claim.refutations
    ]
    assert anchors
    for a in anchors:
        assert by_step[a.step]["record_hash"] == a.record_hash

    predictions = [
        record["payload"].get("predicted_outcome")
        for record in log.read()
        if record["event_type"] == "step"
    ]
    assert any(p is not None for p in predictions)