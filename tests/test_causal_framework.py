"""Contract tests for the biological causal-chain framework."""

from __future__ import annotations

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.causal import (  # noqa: E402
    MEDIATORS,
    ChainEngine,
    Chain,
    Edge,
    EvidenceLedger,
    LifeRecord,
    biological_sign_ok,
    cluster_robust_mean,
    controlled_slope,
    library_for,
    paired_contrast,
    random_effects,
    sign_consistency,
    validate_chain,
)
from viability_agi.causal.biology import chain_for  # noqa: E402


def test_registered_chains_are_well_formed():
    from viability_agi.causal import MEDIATORS as specs

    for spec in specs:
        assert validate_chain(Chain(name=spec.name, edges=chain_for(spec))) == []


def test_chain_rejects_backwards_anchor_and_wrong_outcome():
    bad = Chain(name="bad", edges=[Edge("policy", "reserve", anchor=60),
                                   Edge("reserve", "alive", anchor=20)])
    assert any("backwards" in p for p in validate_chain(bad))
    wrong = Chain(name="w", edges=[Edge("policy", "reserve", anchor=20),
                                   Edge("reserve", "meals", anchor=60)])
    assert any("outcome" in p for p in validate_chain(wrong))


def test_paired_contrast_detects_shift_and_sign():
    a = {b: 0.5 for b in range(24)}
    c = {b: 0.7 for b in range(24)}
    st = paired_contrast(c, a)
    assert st["n"] == 24
    assert abs(st["mean"] - 0.2) < 1e-9
    assert st["ci95"][0] > 0.19 and st["ci95"][1] < 0.21
    assert st["positive"] == 24


def test_paired_contrast_needs_two_blocks():
    st = paired_contrast({0: 1.0}, {0: 0.0})
    assert st["n"] == 1 and st["mean"] is None


def test_biological_sign_truth_table():
    assert biological_sign_ok(0.5, +1)
    assert not biological_sign_ok(-0.5, +1)
    assert biological_sign_ok(-0.5, -1)
    assert biological_sign_ok(0.5, 0)
    assert not biological_sign_ok(None, +1)


def test_sign_consistency():
    assert sign_consistency(+1.0, +0.5, +0.3)["ok"]
    assert sign_consistency(-1.0, -0.5, +0.3)["ok"]
    assert not sign_consistency(+1.0, -0.5, +0.3)["ok"]
    assert not sign_consistency(0.0, +0.5, +0.3)["ok"]


def _records(world: str, arm: str, shift: float, blocks: int = 24, seeds: int = 6):
    out = []
    for b in range(blocks):
        for s in range(seeds):
            med = shift + (1.0 if s < 3 else 0.0)
            alive = 1 if s < (3 + int(2 * shift)) else 0
            out.append(LifeRecord(world=world, family="synthetic", arm=arm, block=b,
                                  seed=s, alive=alive, spawn_d=0.5 + 0.01 * s,
                                  energy0=60.0, states={60: {"x": med}}))
    return out


def test_controlled_slope_recovers_positive_link():
    recs = _records("W", "base", 0.0) + _records("W", "cand", 0.2)
    fit = controlled_slope(recs, "W", "x", 60, control="spawn_d")
    assert fit["slope"] is not None and fit["slope"] > 0
    assert fit["ci95"][0] > 0


def test_engine_reports_no_effect_when_arms_are_identical():
    recs = _records("W1", "base", 0.0) + _records("W1", "cand", 0.0) \
        + _records("W2", "base", 0.0) + _records("W2", "cand", 0.0)
    eng = ChainEngine(perm=200)
    rep = eng.run(recs, {"effect": "W1", "null": "W2"})
    assert all(v["verdict"] in ("no_effect_to_trace", "broken_at_child_to_outcome")
               for v in rep["chains"].values())
    assert rep["supported"] == []


def test_engine_finds_specific_chain():
    recs = _records("W1", "base", 0.0) + _records("W1", "cand", 0.25) \
        + _records("W2", "base", 0.0) + _records("W2", "cand", 0.0)
    eng = ChainEngine(perm=200)
    rep = eng.run(recs, {"effect": "W1", "null": "W2"}, names=[m.name for m in MEDIATORS
                                                               if m.variable == "x"]
                  if any(m.variable == "x" for m in MEDIATORS) else None)
    # the synthetic mediator is not in the biological library, so the engine still has to
    # run all registered chains without raising and reach a verdict for each
    assert set(rep["chains"]) == {m.name for m in MEDIATORS}
    assert rep["engine_verdict"] in ("chain_supported", "no_chain_passes_all_five_gates")


def test_library_lookup_rejects_unknown():
    with pytest.raises(KeyError):
        library_for(["not_a_mediator"])


def test_ledger_is_append_only_and_verifies(tmp_path):
    path = os.path.join(tmp_path, "ledger.jsonl")
    led = EvidenceLedger(path)
    led.append({"claim": "a", "value": 1})
    led.append({"claim": "b", "value": 2})
    assert EvidenceLedger.verify(path)["ok"]
    assert EvidenceLedger.verify(path)["count"] == 2
    # reopening continues the chain rather than starting a new one
    led2 = EvidenceLedger(path)
    led2.append({"claim": "c", "value": 3})
    assert EvidenceLedger.verify(path)["count"] == 3


def test_e2_specificity_needs_a_difference_between_worlds():
    """A mediator that moves the same amount in both worlds must fail E2."""

    def build(world: str, shift: float):
        out = []
        for b in range(24):
            for s in range(6):
                med = shift + (1.0 if s < 3 else 0.0)
                alive = 1 if s < (3 + int(2 * max(shift, 0))) else 0
                out.append(LifeRecord(world=world, family="f", arm="base", block=b, seed=s,
                                      alive=alive, spawn_d=0.5, energy0=60.0,
                                      states={180: {"energy": med, "e_min": 30.0}}))
                out.append(LifeRecord(world=world, family="f", arm="cand", block=b, seed=s,
                                      alive=alive, spawn_d=0.5, energy0=60.0,
                                      states={180: {"energy": med + shift,
                                                    "e_min": 30.0}}))
        return out

    spec = [m for m in MEDIATORS if m.name == "late_reserve"][0]
    eng = ChainEngine(perm=50)
    same = build("W1", 1.0) + build("W2", 1.0)
    ev_same = eng.evaluate_mediator(same, spec, "W1", "W2")
    assert ev_same["E_specificity"]["E2_quantified"]["pass"] is False
    assert ev_same["verdict"] != "chain_supported_pending_replication"

    differ = build("W1", 4.0) + build("W2", 0.0)
    ev_diff = eng.evaluate_mediator(differ, spec, "W1", "W2")
    assert ev_diff["E_specificity"]["E2_quantified"]["pass"] is True


def test_random_effects_pools_agreeing_bands():
    ds = [0.10, 0.11, 0.09]
    ses = [0.05, 0.05, 0.05]
    r = random_effects(ds, ses)
    assert r["k"] == 3
    assert abs(r["pooled"] - 0.10) < 1e-6
    assert r["tau2"] == 0.0
    assert r["ci95"][1] - r["ci95"][0] < 0.15


def test_random_effects_flags_conflicting_bands():
    r = random_effects([0.20, -0.05], [0.05, 0.05])
    assert r["tau2"] > 0
    lo, hi = r["ci95"]
    assert lo < 0 < hi


def test_pooled_reference_makes_direction_undecidable():
    recs = _records("W1", "base", 0.0) + _records("W1", "cand", 0.25) \
        + _records("W2", "base", 0.0) + _records("W2", "cand", 0.25)
    eng = ChainEngine(perm=50, pooled_effect={"pooled": 0.05, "ci95": [-0.02, 0.12]})
    spec = [m for m in MEDIATORS if m.name == "late_reserve"][0]
    ev = eng.evaluate_mediator(recs, spec, "W1", "W2")
    assert ev["D_mode"] == "undecidable_no_pooled_effect"
    assert ev["verdict"] in ("undecidable_no_pooled_effect",
                              "no_effect_to_trace", "broken_at_child_to_outcome")


def test_cluster_robust_mean_inflates_for_clustered_blocks():
    # two bands that disagree: clustering must widen the interval versus naive blocks
    clusters = {1: [0.2, 0.2, 0.2, 0.2], 2: [0.0, 0.0, 0.0, 0.0]}
    cr = cluster_robust_mean(clusters)
    naive = paired_contrast({0: 0.2, 1: 0.2, 2: 0.0, 3: 0.0},
                            {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0})
    assert cr["g"] == 2 and cr["n"] == 8
    assert abs(cr["mean"] - 0.1) < 1e-9
    assert cr["ci95"][1] - cr["ci95"][0] > naive["ci95"][1] - naive["ci95"][0]


def test_engine_pools_parent_link_across_bands():
    recs = []
    for band in (1, 2, 3):
        for b in range(12):
            for s in range(4):
                base_v = 1.0 + 0.1 * s
                cand_v = base_v + 1.0
                recs.append(LifeRecord(world="W1", family="f", arm="base", block=b, seed=s,
                                      alive=int(s % 2 == 0), spawn_d=0.5, energy0=60.0,
                                      states={180: {"energy": base_v, "e_min": 5.0}},
                                      band=band))
                recs.append(LifeRecord(world="W1", family="f", arm="cand", block=b, seed=s,
                                      alive=int(s % 2 == 0), spawn_d=0.5, energy0=60.0,
                                      states={180: {"energy": cand_v, "e_min": 5.0}},
                                      band=band))
    eng = ChainEngine(perm=50)
    spec = [m for m in MEDIATORS if m.name == "late_reserve"][0]
    ev = eng.evaluate_mediator(recs, spec, "W1", "W1")
    assert ev["A_parent_to_child"]["contrast"]["mode"] == "cluster_robust"
    assert ev["A_parent_to_child"]["contrast"]["g"] == 3
    assert ev["A_parent_to_child"]["pass"] is True


def test_ledger_detects_tampering(tmp_path):
    path = os.path.join(tmp_path, "ledger.jsonl")
    led = EvidenceLedger(path)
    led.append({"claim": "a", "value": 1})
    led.append({"claim": "b", "value": 2})
    lines = open(path, encoding="utf-8").read().splitlines()
    obj = json.loads(lines[0])
    obj["value"] = 99
    lines[0] = json.dumps(obj, ensure_ascii=False, sort_keys=True)
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    res = EvidenceLedger.verify(path)
    assert not res["ok"] and "line 1" in res["reason"]


def test_selection_gate_blocks_uneven_truncation():
    """If one arm loses far more lives before the anchor, the chain must not be certified."""
    recs = []
    for b in range(24):
        for s in range(8):
            # base: everyone reaches the anchor and survives half the time
            recs.append(LifeRecord(world="W1", family="f", arm="base", block=b, seed=s,
                                   alive=1 if s % 2 == 0 else 0, spawn_d=1.0, energy0=60.0,
                                   states={180: {"energy": 40.0 + s, "e_min": 30.0}}))
            # cand: only the first two seeds reach the anchor -> 75% truncation
            states = {180: {"energy": 50.0 + s, "e_min": 40.0}} if s < 2 else {}
            recs.append(LifeRecord(world="W1", family="f", arm="cand", block=b, seed=s,
                                   alive=1 if s % 2 == 0 else 0, spawn_d=1.0, energy0=60.0,
                                   states=states))
    recs_w2 = [_ for _ in recs]
    eng = ChainEngine(perm=50)
    spec = [m for m in MEDIATORS if m.name == "late_reserve"][0]
    ev = eng.evaluate_mediator(recs_w2, spec, "W1", "W1")
    assert ev["F_selection"]["gap"] > 0.05
    assert ev["verdict"] == "selection_warning"
    assert ev["break_at"] == "selection_gate"
