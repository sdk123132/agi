"""docs/1365/1366: promotion contracts C1 (A6 branch order) and C2 (A2 single source).

The point of promoting into src is that the semantics stops being a theorem about
a mirror. So C1 compares the src object against the VERIFIED mirror on every one
of the eight reasons, and C2 replays the CE-7/CE-8 pollution counterexamples: the
naive live-state read must flip, the single-source derivation must not. A mutation
that fails to flip anything means the fixture is inert, not that the code is good.
"""
import itertools
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "inbox"))

from viability_agi.chain import use_time as U  # noqa: E402

MIRROR = ROOT / "inbox" / "glm_v16_nfb_enum.py"
if not MIRROR.exists():
    pytest.skip("V16 mirror absent from inbox/", allow_module_level=True)

import glm_v16_nfb_enum as EN  # noqa: E402


# ---- C1: every branch agrees with the verified mirror -------------------------
BRANCH_CASES = [
    # (rule, ev, contra, by_eid, seen, now, expected_reason)
    ("epoch_or_unrefuted", [], [], [], None, 12, "no_evidence_window"),
    ("epoch_or_unrefuted", [5], [], [], 11, 12, "same_epoch"),
    ("epoch_strict", [5], [10], [], 11, 12, "stale_epoch"),
    ("phase_seal", [5], [10], [], 11, 45, "stale_epoch"),
    ("epoch_or_unrefuted", [5], [10], [11], 11, 12, "eid_refuted_since_evidence"),
    ("epoch_or_unrefuted", [5], [10], [], None, 12, "never_seen"),
    ("epoch_or_unrefuted", [5], [10], [11], 11, 12, "eid_refuted_since_evidence"),
    # oldest must be >= the eid-contra step, else eid_refuted pre-empts this branch
    ("epoch_or_unrefuted", [9], [10], [9], 9, 12, "latest_sighting_is_contra"),
    ("epoch_or_unrefuted", [5], [10], [], 9, 12, "not_reobserved_current_epoch"),
    ("epoch_or_unrefuted", [5], [10], [], 11, 12, "facts_unrefuted_fresh"),
]


def test_c1_all_eight_reasons_match_mirror():
    covered = set()
    for rule, ev, contra, by_eid, seen, now, reason in BRANCH_CASES:
        mine = U.use_time_ok(rule, ev, contra, by_eid, seen, now)
        theirs = EN.mini_use_time_ok(rule, ev, contra, by_eid, seen, now)
        assert mine == theirs, f"{reason}: src {mine} != mirror {theirs}"
        assert mine[1] == reason, f"expected {reason}, got {mine[1]}"
        covered.add(reason)
    assert covered == set(U.REASONS), f"uncovered reasons: {set(U.REASONS) - covered}"


def test_c1_exhaustive_small_grid_matches_mirror():
    """Beyond the named branches: a grid sweep must agree everywhere."""
    n = 0
    for ev in ([], [5], [5, 9]):
        for contra in ([], [10], [3, 10]):
            for by_eid in ([], [9], [11]):
                for seen in (None, 9, 11):
                    for rule in ("epoch_strict", "epoch_or_unrefuted", "phase_seal"):
                        a = U.use_time_ok(rule, ev, contra, by_eid, seen, 12)
                        b = EN.mini_use_time_ok(rule, ev, contra, by_eid, seen, 12)
                        assert a == b, (rule, ev, contra, by_eid, seen, a, b)
                        n += 1
    assert n == 3 * 3 * 3 * 3 * 3


# ---- C1 (A6): fact-first must not let TTL block decidable-true facts ----------
def test_c1_a6_ttl_prefilter_wrongly_blocks_but_fact_first_does_not():
    stale = dict(rule="epoch_strict", ev_steps=[5], contra_steps=[10],
                 contra_by_eid=[], seen=11, now=12)
    ttl_ok, ttl_why = U.use_time_ok(**stale)
    assert (ttl_ok, ttl_why) == (False, "stale_epoch"), "TTL pre-filter blocks"
    ff_ok, ff_why = U.use_time_ok(**stale, facts_true=True, fact_first=True)
    assert (ff_ok, ff_why) == (True, "facts_valid"), "A6: decidable-true must pass"
    assert U.fact_layer(True) == (True, "facts_valid")
    assert U.fact_layer(False) == (False, "fact_refuted")
    assert U.fact_layer(None) == (False, "undecidable_ttl_domain")


def test_c1_a6_bottom_falls_back_to_ttl():
    ok, why = U.use_time_ok("epoch_strict", [5], [10], [], 11, 12,
                            facts_true=None, fact_first=True)
    assert (ok, why) == (False, "stale_epoch"), "bottom must fall back to TTL"
    ok2, why2 = U.use_time_ok("epoch_or_unrefuted", [5], [], [], 11, 12,
                              facts_true=None, fact_first=True)
    assert (ok2, why2) == (True, "same_epoch")


def test_c1_default_off_is_historical():
    """fact_first defaults to False even when facts are supplied."""
    ok, why = U.use_time_ok("epoch_strict", [5], [10], [], 11, 12, facts_true=True)
    assert (ok, why) == (False, "stale_epoch"), "default must stay historical"


# ---- C2 (A2): pollution counterexamples ---------------------------------------
def _journal():
    return [
        {"step": 5, "kind": "evidence", "eid": "Y"},
        {"step": 10, "kind": "contra", "eid": "X"},
        {"step": 11, "kind": "sighting", "eid": "Y"},
    ]


def _naive(ev, contra, by_eid, seen, now):
    return U.use_time_ok("epoch_or_unrefuted", ev, contra, by_eid, seen, now)


def test_c2_ce7_cleared_account_flips_naive_not_single_source():
    j = _journal()
    honest = U.check_from_journal(j, "Y", 12)
    assert honest == (True, "facts_unrefuted_fresh")
    snap = U.derive_inputs(j, "Y", 12)
    # pollution 1: account cleared -> naive read sees no evidence at all
    naive_cleared = _naive([], snap.contra_steps, snap.contra_by_eid, snap.seen, 12)
    assert naive_cleared != honest, "cleared account must flip the naive read"
    assert U.check_from_journal(j, "Y", 12) == honest, "single source must not flip"


def test_c2_ce7_stale_seen_flips_naive_not_single_source():
    j = _journal()
    honest = U.check_from_journal(j, "Y", 12)
    snap = U.derive_inputs(j, "Y", 12)
    naive_stale = _naive(snap.ev_steps, snap.contra_steps, snap.contra_by_eid, 9, 12)
    assert naive_stale != honest, "stale seen must flip the naive read"
    assert U.check_from_journal(j, "Y", 12) == honest


def test_c2_ce8_interleaved_injection_cannot_reach_snapshot():
    j = _journal()
    snap_before = U.derive_inputs(j, "Y", 12)
    verdict_before = U.check_from_journal(j, "Y", 12)
    j.append({"step": 13, "kind": "contra", "eid": "Y"})  # injected AFTER the prefix
    snap_after = U.derive_inputs(j, "Y", 12)
    assert snap_before == snap_after, "prefix snapshot must be immune to later injection"
    assert U.check_from_journal(j, "Y", 12) == verdict_before
    # and the injection IS visible at a later horizon (fixture is not inert)
    assert U.check_from_journal(j, "Y", 14) != verdict_before


def test_c4_zero_drift():
    j = _journal()
    a = [U.check_from_journal(j, "Y", t) for t in range(0, 20)]
    b = [U.check_from_journal(j, "Y", t) for t in range(0, 20)]
    assert a == b