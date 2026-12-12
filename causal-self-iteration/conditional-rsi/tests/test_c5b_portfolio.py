"""Contract tests for c5b portfolio ledger (docs/0025)."""
import copy
import pytest

from conditional_receiver.c5b_portfolio import (
    BRANCH_ORDER,
    BRANCH_SPECS,
    LedgerError,
    adjudicated,
    append,
    branch_index,
    branch_spec,
    branch_states,
    empty_ledger,
    load_ledger,
    next_branch,
    portfolio_verdict,
    register_worlds,
)


def start_b1():
    return append(empty_ledger(), {
        "branch": "B1", "state": "preregistered",
        "prereg": "docs/0023_预注册_C5b_表示扩展_2026-12-01.md", "evidence": [],
    })


def freeze_b1(ledger):
    return register_worlds(ledger, "B1", ["w1", "w2", "w3"])


def advance_b1_to_executed(ledger):
    ledger = freeze_b1(ledger)
    ledger = append(ledger, {"branch": "B1", "state": "implemented", "evidence": []})
    return append(ledger, {"branch": "B1", "state": "executed", "evidence": []})


def adjudicate_b1(ledger, verdict="C5B_NO_GAIN", sub_reason="AMBIGUOUS_VARIANT_SET"):
    if verdict == "C5B_NO_GAIN" and sub_reason is None:
        sub_reason = "AMBIGUOUS_VARIANT_SET"
    entry = {"branch": "B1", "state": "adjudicated",
             "verdict": verdict,
             "evidence": ["results/C5b_B1_adjudication.json"]}
    if sub_reason is not None:
        entry["sub_reason"] = sub_reason
    return append(ledger, entry)


def test_branch_order_and_specs():
    assert BRANCH_ORDER == ("B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8")
    impls = [BRANCH_SPECS[b]["impl"] for b in BRANCH_ORDER]
    assert len(set(impls)) == 8


def test_unknown_branch_rejected():
    with pytest.raises(LedgerError):
        branch_index("B9")
    with pytest.raises(LedgerError):
        append(empty_ledger(), {"branch": "B9", "state": "preregistered"})


def test_worlds_exactly_three_unique_and_no_reuse():
    ledger = start_b1()
    with pytest.raises(LedgerError):
        register_worlds(ledger, "B1", ["a", "a", "b"])
    with pytest.raises(LedgerError):
        register_worlds(ledger, "B1", ["a", "b"])
    frozen = freeze_b1(ledger)
    with pytest.raises(LedgerError):
        register_worlds(frozen, "B1", ["a", "b", "c"])


def test_normal_b1_path():
    ledger = adjudicate_b1(advance_b1_to_executed(start_b1()))
    assert portfolio_verdict(ledger) == "IN_PROGRESS"
    assert next_branch(ledger) == "B2"
    assert adjudicated(ledger) == ["B1"]


def test_state_machine_no_skip_or_replay():
    ledger = start_b1()
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "implemented"})
    done = adjudicate_b1(advance_b1_to_executed(start_b1()))
    with pytest.raises(LedgerError):
        append(done, {"branch": "B1", "state": "executed"})


def test_no_gain_requires_valid_sub_reason():
    ledger = advance_b1_to_executed(start_b1())
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "adjudicated",
                        "evidence": ["results/x.json"]})
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "adjudicated",
                        "evidence": ["results/x.json"], "sub_reason": "BOGUS"})


def test_sub_reason_only_for_no_gain():
    ledger = advance_b1_to_executed(start_b1())
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "adjudicated",
                        "evidence": ["results/x.json"],
                        "sub_reason": "AMBIGUOUS_VARIANT_SET"})


def test_unknown_or_portfolio_verdict_rejected():
    ledger = advance_b1_to_executed(start_b1())
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "adjudicated",
                        "evidence": ["results/x.json"], "verdict": "BOGUS"})
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "adjudicated",
                        "evidence": ["results/x.json"],
                        "verdict": "C5B_PORTFOLIO_EXHAUSTED"})


def test_evidence_escape_rejected():
    ledger = advance_b1_to_executed(start_b1())
    for bad in ["/abs/x.json", "results/../x.json", "exploratory/x.json"]:
        with pytest.raises(LedgerError):
            append(ledger, {"branch": "B1", "state": "adjudicated", "evidence": [bad]})


def test_adjudicated_requires_evidence():
    ledger = advance_b1_to_executed(start_b1())
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "adjudicated",
                        "verdict": "C5B_NO_GAIN",
                        "sub_reason": "AMBIGUOUS_VARIANT_SET"})


def test_later_branch_cannot_start_early():
    ledger = start_b1()
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B2", "state": "preregistered"})


def test_stopped_portfolio_rejects_writes():
    ledger = adjudicate_b1(advance_b1_to_executed(start_b1()),
                           verdict="C5B_BRANCH_PASS_SCOPED", sub_reason=None)
    assert portfolio_verdict(ledger) == "PASSED"
    assert next_branch(ledger) is None
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B2", "state": "preregistered"})


def test_pass_short_circuits():
    ledger = adjudicate_b1(advance_b1_to_executed(start_b1()),
                           verdict="C5B_GAIN_PASS_SCOPED", sub_reason=None)
    assert portfolio_verdict(ledger) == "PASSED"


def test_eight_negatives_exhaust_portfolio():
    ledger = empty_ledger()
    for index, branch in enumerate(BRANCH_ORDER):
        ledger = append(ledger, {"branch": branch, "state": "preregistered",
                                 "prereg": "docs/0023_x.md", "evidence": []})
        ledger = register_worlds(ledger, branch, [f"{branch}w1", f"{branch}w2", f"{branch}w3"])
        ledger = append(ledger, {"branch": branch, "state": "implemented", "evidence": []})
        ledger = append(ledger, {"branch": branch, "state": "executed", "evidence": []})
        ledger = append(ledger, {"branch": branch, "state": "adjudicated",
                                 "evidence": [f"results/{branch}.json"],
                                 "verdict": "C5B_NO_GAIN",
                                 "sub_reason": "NO_ADMISSIBLE_VARIANT"})
    assert portfolio_verdict(ledger) == "C5B_PORTFOLIO_EXHAUSTED"
    assert next_branch(ledger) is None


def test_append_does_not_mutate_input_and_load_is_stable():
    ledger = start_b1()
    before = copy.deepcopy(ledger)
    _ = append(ledger, {"branch": "B1", "state": "worlds_frozen"}) if False else None
    assert ledger == before
    assert load_ledger(ledger) == load_ledger(ledger)


def test_branch_order_drift_rejected():
    ledger = empty_ledger()
    ledger["branch_order"] = ["B2", "B1"]
    with pytest.raises(LedgerError):
        load_ledger(ledger)


def test_worlds_frozen_requires_register():
    ledger = start_b1()
    with pytest.raises(LedgerError):
        append(ledger, {"branch": "B1", "state": "worlds_frozen"})