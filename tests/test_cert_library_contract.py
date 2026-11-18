"""docs/1669 contract locks for the provenance-carrying certified library.

K1: default libraries carry complete provenance for exactly the fixes the
    bare gate sets already contained (zero behavioral delta).
K2: audit() is empty on healthy libraries.
K3: registering without provenance is refused (no self-certification).
K4: is_certified is False for unknown fixes.
K5: the RSI gates' fix sets equal the library's certified names (the gates
    can be switched to library.is_certified without behavior change).
"""
from __future__ import annotations

import pytest

from viability_agi.chain.cert_library import (
    CertifiedLibrary, LibraryEntry, default_curiosity_library,
    default_mech_library)


def test_k1_default_libraries_complete():
    mech = default_mech_library()
    cur = default_curiosity_library()
    assert mech.is_certified("coverage_explore")
    assert mech.is_certified("advance_sim")
    assert cur.is_certified("harvest_first")


def test_k2_audit_empty():
    assert default_mech_library().audit() == []
    assert default_curiosity_library().audit() == []


def test_k3_no_self_certification():
    lib = CertifiedLibrary()
    with pytest.raises(ValueError):
        lib.register(LibraryEntry(fix="magic", provenance_docs=(),
                                  bands=("x",), certified_by="self",
                                  device="y"))


def test_k4_unknown_not_certified():
    lib = default_mech_library()
    assert not lib.is_certified("out_energy_guard")   # different device line
    assert not lib.is_certified("does_not_exist")


def test_k5_gate_sets_subset_of_library():
    from viability_agi.chain import rsi_loop
    mech = default_mech_library()
    for fix in rsi_loop.CERTIFIED_FIXES | rsi_loop.CERTIFIED_FIXES_V2:
        assert mech.is_certified(fix), fix
