"""docs/1673 contract locks for the RSI nomination channel (layer2 -> layer3).

K1 nominate() must NOT certify anything (entries / is_certified / audit unchanged)
K2 register() without provenance still raises (1670 K3 preserved)
K3 promote() requires BOTH provenance and bands; with both it certifies
K4 default library entry sets unchanged vs docs/1670
K5 agent-side code must never call promote()/register()
K6 attaching a nomination lib must not change behaviour (paired lives)
Plus mutation self-checks proving K1/K3 are not tautological.
"""
from __future__ import annotations

import inspect
import json
import re
from pathlib import Path

import pytest

from viability_agi.chain import MechLearner
from viability_agi.chain.cert_library import (CertifiedLibrary, LibraryEntry,
                                              Nomination,
                                              default_curiosity_library,
                                              default_invariant_library,
                                              default_mech_library)
from viability_agi.chain.rsi_loop import RSILoopAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BAND_F2 = list(range(7600000, 7600060))


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


def _nom():
    return Nomination(fix="candidate_x", device="MechAgent/make_world",
                      band="F2 7600000", alive_base=0, alive_fix=57,
                      n_lives=60, source_docs=("docs/1649",))


def test_k1_nominate_does_not_certify():
    lib = default_mech_library()
    before_keys = set(lib.entries)
    before_cert = {f: lib.is_certified(f) for f in ("coverage_explore",
                                                    "advance_sim",
                                                    "candidate_x")}
    lib.nominate(_nom())
    assert set(lib.entries) == before_keys
    assert {f: lib.is_certified(f) for f in before_cert} == before_cert
    assert lib.is_certified("candidate_x") is False
    assert lib.audit() == []
    assert len(lib.pending()) == 1


def test_k2_register_without_provenance_raises():
    lib = CertifiedLibrary()
    with pytest.raises(ValueError):
        lib.register(LibraryEntry(fix="bogus", provenance_docs=(),
                                  bands=("b",), certified_by="x", device="d"))


def test_k3_promote_requires_provenance_and_bands():
    lib = default_mech_library()
    lib.nominate(_nom())
    with pytest.raises(ValueError):
        lib.promote("candidate_x", (), ("b",), "ext", "d")
    with pytest.raises(ValueError):
        lib.promote("candidate_x", ("docs/9999",), (), "ext", "d")
    assert lib.is_certified("candidate_x") is False
    lib.promote("candidate_x", ("docs/9999",), ("B1 1", "B2 2"),
                "external certifier", "MechAgent/make_world")
    assert lib.is_certified("candidate_x") is True
    assert lib.audit() == []
    assert lib.pending() == []          # promoted nomination leaves the queue


def test_k4_default_entry_sets_unchanged():
    assert set(default_mech_library().entries) == {"coverage_explore",
                                                   "advance_sim"}
    # docs/1685/1686: the KB trigger (the other half of the main-line v0.16
    # baseline) was registered with real provenance (docs/1046/1230/1231).
    # This lock is updated EXPLICITLY to record that library growth; it is not
    # relaxed -- the exact expected set is still asserted.
    assert set(default_curiosity_library().entries) == {"harvest_first",
                                                        "memory_reset_trigger"}
    for lib in (default_mech_library(), default_curiosity_library()):
        assert lib.audit() == []
        assert lib.pending() == []
    # every entry must carry real provenance and band evidence
    for lib in (default_mech_library(), default_curiosity_library()):
        for e in lib.entries.values():
            assert e.provenance_docs and e.bands and e.certified_by


def test_k5_agent_never_calls_promote_or_register():
    from viability_agi.chain import rsi_loop
    src = inspect.getsource(rsi_loop)
    # strip comments/docstrings-ish: look for actual call syntax
    calls = re.findall(r"\.\s*(promote|register)\s*\(", src)
    assert calls == [], calls


def test_k6_nomination_lib_zero_behaviour_delta():
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    lib = default_mech_library()
    n_nom = 0
    for seed in BAND_F2[:20]:
        a = RSILoopAgent(MechLearner.from_dict(data["learner"]),
                         mode="mechanism", seed=seed, horizon=3,
                         advance_sim=True, rsi_enabled=True)
        ea = run_episode(ViabilityEnv(make_world(seed)), a, horizon=100)
        b = RSILoopAgent(MechLearner.from_dict(data["learner"]),
                         mode="mechanism", seed=seed, horizon=3,
                         advance_sim=True, rsi_enabled=True,
                         nomination_lib=lib, nomination_band="F2 7600000")
        eb = run_episode(ViabilityEnv(make_world(seed)), b, horizon=100)
        assert ea.steps == eb.steps
        assert bool(ea.survived) == bool(eb.survived)
        assert ea.resources_consumed == eb.resources_consumed
        assert ea.action_counts == eb.action_counts
        n_nom += 1 if b._self_adopted else 0
    assert len(lib.pending()) == n_nom
    assert lib.is_certified("coverage_explore") is True   # was already certified
    assert set(lib.entries) == {"coverage_explore", "advance_sim"}


def test_promote_requires_two_independent_bands():
    """docs/1705 defect A: the guard used to be `if not bands`, so a SINGLE
    band label could certify a fix, contradicting the docstring and hard rule
    3.  Tightened to len(bands) < 2.  Both directions are locked: one band is
    refused, two bands still certify (the pre-existing K3 happy path)."""
    lib = default_mech_library()
    before = dict(lib.entries)
    with pytest.raises(ValueError):
        lib.promote("single_band_x", ("docs/9999",), ("ONLY_ONE 12345",),
                    "external", "MechAgent/make_world")
    assert dict(lib.entries) == before          # refused => nothing certified
    assert lib.is_certified("single_band_x") is False
    # two bands still pass (K3's shape), so this is a tightening, not a lockout
    lib2 = default_mech_library()
    lib2.promote("two_band_y", ("docs/9999",), ("B1 1", "B2 2"),
                 "external", "MechAgent/make_world")
    assert lib2.is_certified("two_band_y") is True


def test_promote_rejects_duplicate_band_labels():
    """docs/1707 defect: r4 tightened promote() to a COUNT guard
    `len(bands) < 2`.  A SINGLE band written twice -- ("B1 1","B1 1") -- has
    count 2 and slipped through (measured pre-fix: is_certified flipped True).
    Hard rule 3 wants two DISTINCT bands, so the guard is now
    `len(set(bands)) < 2`.  Three directions are locked:
      * one label written twice  => refused (the r4 leak, now closed)
      * two distinct labels      => certified (tightening, not lockout)
      * three labels where two are equal => certified (dedup gives 2),
        proving the guard requires distinctness, not merely 'no repeats'."""
    lib = default_mech_library()
    before = dict(lib.entries)
    with pytest.raises(ValueError):
        lib.promote("dup_x", ("docs/9999",), ("B1 1", "B1 1"),
                    "external", "MechAgent/make_world")
    assert dict(lib.entries) == before
    assert lib.is_certified("dup_x") is False

    # two distinct still pass
    lib2 = default_mech_library()
    lib2.promote("distinct_y", ("docs/9999",), ("B1 1", "B2 2"),
                 "external", "MechAgent/make_world")
    assert lib2.is_certified("distinct_y") is True

    # three labels, one repeated => distinct set size 2 => pass
    lib3 = default_mech_library()
    lib3.promote("mix_z", ("docs/9999",), ("B1 1", "B1 1", "B2 2"),
                 "external", "MechAgent/make_world")
    assert lib3.is_certified("mix_z") is True

    # three labels ALL identical => distinct set size 1 => refuse
    lib4 = default_mech_library()
    with pytest.raises(ValueError):
        lib4.promote("all_same_w", ("docs/9999",), ("X", "X", "X"),
                     "external", "MechAgent/make_world")
    assert lib4.is_certified("all_same_w") is False


def test_default_entries_each_carry_two_plus_bands():
    """The five registered entries must each already satisfy the new >=2
    DISTINCT band floor (docs/1707 baseline: all five carry 3-5 mutually
    distinct bands, so the distinctness tightening re-opens and breaks nothing).
    If anyone later registers a one-band or duplicate-only entry, this fails
    BEFORE it can seed a fix."""
    for factory in (default_mech_library, default_invariant_library,
                    default_curiosity_library):
        for fix, e in factory().entries.items():
            assert len(e.bands) >= 2, f"{fix} carries {len(e.bands)} bands"
            assert len(set(e.bands)) >= 2, (
                f"{fix} has {len(e.bands)} labels but only "
                f"{len(set(e.bands))} distinct bands")


def test_mutations_are_detectable():
    """docs/1705 defect B: the OLD version of this test hand-inserted an entry
    and asserted is_certified -- it never touched the code under test, so it
    passed for every possible implementation (a tautology, exactly what
    patch-3 forbids).  These mutations are REAL: each one breaks the function
    the corresponding lock guards, and the lock's own invariant MUST catch it.
    Broken implementations live only in local closures -- the module is not
    written back."""

    def _k1_invariant(lib, nom):
        """The exact checks test_k1_nominate_does_not_certify applies."""
        before_keys = set(lib.entries)
        lib.nominate(nom)
        return (set(lib.entries) == before_keys
                and not lib.is_certified(nom.fix)
                and lib.audit() == [])

    # M1: a nominate() that secretly certifies => K1 must go RED.
    class SneakyLib(CertifiedLibrary):
        def nominate(self, nom):
            super().nominate(nom)
            self.entries[nom.fix] = LibraryEntry(          # the bug
                fix=nom.fix, provenance_docs=("docs/fake",),
                bands=("B1 1", "B2 2"), certified_by="self",
                device="d")

    sneaky = SneakyLib()
    caught_m1 = not _k1_invariant(sneaky, _nom())
    assert caught_m1, "M1 escaped: K1 would not notice a self-certifying nominate"
    # and the REAL library passes the same invariant (mutation is specific)
    assert _k1_invariant(default_mech_library(), _nom())

    # M2: a promote() that drops its OWN band guard. provenance is checked
    # again inside register(), so the load-bearing thing promote adds is the
    # >=2 band floor -- this mutation removes exactly that and lets an EMPTY
    # band list certify (register's provenance guard is satisfied).
    class NoBandGuardLib(CertifiedLibrary):
        def promote(self, fix, provenance_docs, bands, certified_by, device):
            if not provenance_docs:
                raise ValueError("no provenance")
            entry = LibraryEntry(fix=fix, provenance_docs=tuple(provenance_docs),
                                 bands=tuple(bands), certified_by=certified_by,
                                 device=device)
            self.register(entry)          # register passes; band floor skipped
            return entry

    ng = NoBandGuardLib()
    ng.promote("zero_band", ("docs/9999",), (), "self", "d")
    escaped_m2 = ng.is_certified("zero_band")
    assert escaped_m2, "M2 not a real mutation: ungarded promote still refused"
    # real implementation refuses the same empty-band call
    real = default_mech_library()
    with pytest.raises(ValueError):
        real.promote("zero_band", ("docs/9999",), (), "self", "d")

    # M3: the OLD one-band guard (`if not bands`) => a single band certifies.
    class OldBandGuard(CertifiedLibrary):
        def promote(self, fix, provenance_docs, bands, certified_by, device):
            if not provenance_docs:
                raise ValueError("no provenance")
            if not bands:                       # the pre-1705 bug
                raise ValueError("no bands")
            entry = LibraryEntry(fix=fix, provenance_docs=tuple(provenance_docs),
                                 bands=tuple(bands), certified_by=certified_by,
                                 device=device)
            self.register(entry)
            return entry

    old = OldBandGuard()
    old.promote("one_band", ("docs/9999",), ("ONLY_ONE 12345",), "ext", "d")
    caught_m3 = old.is_certified("one_band")          # bug reproduced
    assert caught_m3, "M3 not a real mutation: old guard did not let one band in"
    # the fixed implementation refuses it
    with pytest.raises(ValueError):
        default_mech_library().promote("one_band", ("docs/9999",),
                                       ("ONLY_ONE 12345",), "ext", "d")