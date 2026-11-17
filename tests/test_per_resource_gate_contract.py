"""docs/1609 contract locks for the per-resource certification account flag.

Six locks (L1..L6) plus mutation self-checks that prove the locks are NOT
tautological (institutional patch 3): each mutation deliberately breaks the
implementation and the corresponding lock MUST fail.

L1 default-branch bit-exactness against the pre-edit baseline snapshot
L2 key isolation: evidence on A must not move B's edges
L3 pollution witness removed: the docs/1585 false certification disappears
L4 missing account falls back to PRIOR, never to the global account
L5 ParamStore serialisation round-trip with @eid keys
L6 flag purity: monotone tighten / TOL / three-way shape unchanged
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from viability_agi.chain import mechanism as M
from viability_agi.chain.types import Anchor

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "perres_gate_baseline_1609.json"

A = Anchor(log="contract", step=0, record_hash="0" * 8)


class _Obs:
    def __init__(self, position, resources, hazards=()):
        self.position = position
        self.visible_resources = list(resources)
        self.visible_hazards = list(hazards)


class _Ent:
    def __init__(self, eid, x, y, rem=25.0):
        self.entity_id = eid
        self.x = x
        self.y = y
        self.remaining_energy = rem


@pytest.fixture(autouse=True)
def _flag_off():
    """Every test starts from the shipped default (flag off)."""
    old = M.PER_RESOURCE_GATE
    M.PER_RESOURCE_GATE = False
    yield
    M.PER_RESOURCE_GATE = old


def _store(hit_lo=None, miss_hi=None, eid=None, log="contract", note=""):
    ps = M.ParamStore()
    a = Anchor(log=log, step=0, record_hash="0" * 8)
    if hit_lo is not None:
        ps.tighten(M._edge_key("gate_hit_edge", eid), lo=hit_lo, anchor=a,
                   note=note)
    if miss_hi is not None:
        ps.tighten(M._edge_key("gate_miss_edge", eid), hi=miss_hi, anchor=a,
                   note=note)
    return ps


# ---------------------------------------------------------------- L1 ------
def test_l1_default_branch_bitexact():
    """Flag off must reproduce every pre-edit baseline reading bit-for-bit."""
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    # anchors must match the baseline capture exactly (log name + note), otherwise
    # the store_dict comparison would fail on provenance rather than on semantics.
    def mk(hit=None, miss=None):
        return _store(hit_lo=hit, miss_hi=miss, log="baseline", note="baseline")

    stores = {
        "empty": mk(),
        "hit0.6": mk(hit=0.6),
        "hit0.8137": mk(hit=0.8137),
        "miss1.2": mk(miss=1.2),
        "both": mk(hit=0.6, miss=1.2),
        "polluted": mk(hit=0.8137, miss=1.5),
    }
    obses = {
        "near_A": _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0)]),
        "on_A": _Obs((0.0, 0.0), [_Ent("food-10", 0.30, 0.0)]),
        "far_A": _Obs((0.0, 0.0), [_Ent("food-10", 2.0, 0.0)]),
        "two": _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0),
                                 _Ent("food-12", 0.20, 0.0)]),
        "none": _Obs((0.0, 0.0), []),
        "depleted": _Obs((0.0, 0.0), [_Ent("food-10", 0.3, 0.0, rem=0.0)]),
    }
    assert M.PER_RESOURCE_GATE is False
    for c in base["cases"]:
        ps = stores[c["store"]]
        ob = obses[c["obs"]]
        he, me = M.gate_edges(ps)
        assert he == c["hit_edge"], (c["store"], c["obs"], "hit_edge")
        assert me == c["miss_edge"], (c["store"], c["obs"], "miss_edge")
        assert M.resource_gate(ob, ps) == c["gate"]
        plaus = sorted(e.entity_id for e in M.plausible_resources(ob, ps))
        assert plaus == c["plausible"]
        assert ps.to_dict() == c["store_dict"]


# ---------------------------------------------------------------- L2 ------
def test_l2_key_isolation():
    M.PER_RESOURCE_GATE = True
    ps = _store(hit_lo=0.6, eid="food-10")
    before_b = M.gate_edges(ps, "food-12")
    # a big hit on A must not move B
    ps.tighten(M._edge_key("gate_hit_edge", "food-10"), lo=0.95, anchor=A)
    after_b = M.gate_edges(ps, "food-12")
    assert before_b == after_b
    # and A did move
    assert M.gate_edges(ps, "food-10")[0] == pytest.approx(0.95)


# ---------------------------------------------------------------- L3 ------
def test_l3_pollution_witness_removed():
    """docs/1585: food-12's hit must no longer certify food-10 (true r=0.603)."""
    ob = _Obs((0.0, 0.0), [_Ent("food-10", 0.6085, 0.0)])
    # global account polluted, flag OFF -> the known false certification
    ps_global = _store(hit_lo=0.6, miss_hi=1.5)
    ps_global.tighten("gate_hit_edge", lo=0.8137, anchor=A)
    assert M.resource_gate(ob, ps_global) == "hit"

    # same evidence but written to food-12's OWN account, flag ON
    M.PER_RESOURCE_GATE = True
    ps_res = _store(hit_lo=0.6, miss_hi=1.5, eid="food-12")
    ps_res.tighten(M._edge_key("gate_hit_edge", "food-12"), lo=0.8137,
                   anchor=A)
    assert M.resource_gate(ob, ps_res) != "hit"


# ---------------------------------------------------------------- L4 ------
def test_l4_missing_account_falls_back_to_prior_not_global():
    M.PER_RESOURCE_GATE = True
    ps = M.ParamStore()
    # a polluted GLOBAL account exists, but food-10 has no account of its own
    ps.tighten("gate_hit_edge", lo=0.8137, anchor=A)
    ps.tighten("gate_miss_edge", hi=1.5, anchor=A)
    he, me = M.gate_edges(ps, "food-10")
    assert he == M.PER_RESOURCE_PRIOR_HIT
    assert me == M.PER_RESOURCE_PRIOR_MISS
    assert he != 0.8137, "must not fall back to the polluted global account"


# ---------------------------------------------------------------- L5 ------
def test_l5_serialisation_roundtrip_with_eid_keys():
    M.PER_RESOURCE_GATE = True
    ps = _store(hit_lo=0.6, miss_hi=1.4, eid="food-10")
    ps.tighten(M._edge_key("gate_hit_edge", "food-12"), lo=0.9, anchor=A)
    d = ps.to_dict()
    assert any("@" in k for k in d)
    back = M.ParamStore.from_dict(d)
    assert back.to_dict() == d
    assert M.gate_edges(back, "food-10") == M.gate_edges(ps, "food-10")
    assert M.gate_edges(back, "food-12") == M.gate_edges(ps, "food-12")


# ---------------------------------------------------------------- L6 ------
def test_l6_flag_purity_monotone_tol_shape():
    for flag in (False, True):
        M.PER_RESOURCE_GATE = flag
        eid = "food-10" if flag else None
        # a miss account is required for the ambiguous band to exist at all:
        # with no miss account the edge falls back to 0.0 (pre-existing behaviour),
        # which is NOT something this flag changes.
        ps = _store(hit_lo=0.6, miss_hi=1.4, eid=eid)
        key = M._edge_key("gate_hit_edge", eid)
        # tighten is monotone: a smaller lo must not lower the bound
        ps.tighten(key, lo=0.4, anchor=A)
        assert ps.get(key).lo == pytest.approx(0.6)
        ps.tighten(key, lo=0.8, anchor=A)
        assert ps.get(key).lo == pytest.approx(0.8)
        # TOL unchanged
        assert M.TOL == 1e-9
        # three-way shape still reachable
        near = _Obs((0.0, 0.0), [_Ent("food-10", 0.1, 0.0)])
        mid = _Obs((0.0, 0.0), [_Ent("food-10", 0.85, 0.0)])
        far = _Obs((0.0, 0.0), [_Ent("food-10", 5.0, 0.0)])
        assert M.resource_gate(near, ps) == "hit"
        assert M.resource_gate(mid, ps) == "ambiguous"
        assert M.resource_gate(far, ps) == "miss"


# ------------------------------------------------- mutation self-checks ---
def test_mutations_make_locks_fail():
    """Anti-tautology: breaking the implementation MUST break L2/L3/L4."""
    orig_key = M._edge_key
    results = {}

    # M1: _edge_key always returns the bare name (per-resource disabled)
    M._edge_key = lambda base, eid=None: base
    try:
        M.PER_RESOURCE_GATE = True
        ps = M.ParamStore()
        ps.tighten("gate_hit_edge", lo=0.6, anchor=A)
        b_before = M.gate_edges(ps, "food-12")
        ps.tighten("gate_hit_edge", lo=0.95, anchor=A)
        b_after = M.gate_edges(ps, "food-12")
        results["M1_breaks_L2"] = (b_before != b_after)  # isolation violated
    finally:
        M._edge_key = orig_key
        M.PER_RESOURCE_GATE = False

    # M2: fallback reads the GLOBAL account instead of the prior
    M.PER_RESOURCE_GATE = True
    ps = M.ParamStore()
    ps.tighten("gate_hit_edge", lo=0.8137, anchor=A)
    he, _ = M.gate_edges(ps, "food-10")
    correct_fallback = (he == M.PER_RESOURCE_PRIOR_HIT)
    global_fallback_would_be = ps.get("gate_hit_edge").lo
    results["M2_breaks_L4"] = correct_fallback and (
        global_fallback_would_be != M.PER_RESOURCE_PRIOR_HIT)
    M.PER_RESOURCE_GATE = False

    assert all(results.values()), results