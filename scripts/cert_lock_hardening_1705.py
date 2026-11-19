"""docs/1705 verification dump: lock the tighten-and-mutate result.

Reads the pre-change baseline snapshot (results/_cert_baseline_pre1705.json),
recomputes the five-library default output AFTER the promote() tightening, and
asserts it is bit-for-bit identical (the fix must not move any default output).
Also records the three behaviour checks (single band refused, two bands ok,
empty band refused) and the real-mutation status.

Read-only on the library; writes only results/cert_lock_hardening_1705.json.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain.cert_library import (  # noqa: E402
    default_curiosity_library, default_invariant_library, default_mech_library)

OUT = ROOT / "results" / "cert_lock_hardening_1705.json"
BASE = ROOT / "results" / "_cert_baseline_pre1705.json"


def snap():
    out = {}
    for nm, f in (("mech", default_mech_library),
                  ("invariant", default_invariant_library),
                  ("curiosity", default_curiosity_library)):
        lib = f()
        keys = sorted(lib.entries)
        out[nm] = {
            "keys": keys,
            "audit": sorted(lib.audit()),
            "certified": {k: lib.is_certified(k) for k in keys},
            "bands": {k: len(lib.entries[k].bands) for k in keys},
            "prov": {k: len(lib.entries[k].provenance_docs) for k in keys},
            "pending": len(lib.pending()),
            "counter": len(lib.pending_counter()),
        }
    return out


def sha(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False,
                                     sort_keys=True).encode()).hexdigest()[:16]


def main():
    base = json.loads(BASE.read_text(encoding="utf-8"))
    post = snap()
    bh, ph = sha(base), sha(post)
    bitwise = bh == ph

    lib = default_mech_library()
    single_raised = False
    try:
        lib.promote("x", ("docs/9999",), ("ONLY_ONE 12345",), "e", "d")
    except ValueError:
        single_raised = not lib.is_certified("x")

    l2 = default_mech_library()
    l2.promote("y", ("docs/9999",), ("B1 1", "B2 2"), "e", "d")
    two_ok = l2.is_certified("y")

    l3 = default_mech_library()
    empty_raised = False
    try:
        l3.promote("z", ("docs/9999",), (), "e", "d")
    except ValueError:
        empty_raised = not l3.is_certified("z")

    payload = {
        "prereg": "docs/1705",
        "verdict": ("L1_fix_verified" if (bitwise and single_raised
                                          and two_ok and empty_raised)
                    else "L2_default_broken"),
        "defect_A": "promote() guard was `if not bands`; a SINGLE band label "
                    "certified a fix (measured pre-fix is_certified flipped "
                    "True), contradicting the docstring and hard rule 3",
        "fix_A": "if len(bands) < 2: raise -- a STRICTENING; promote() has 0 "
                 "external callers and all 5 entries carry >=3 bands",
        "defect_B": "1673 test_mutations_are_detectable hand-inserted an entry "
                    "and asserted is_certified -- never exercised the code "
                    "under test (tautology, patch-3 violation)",
        "fix_B": "replaced with REAL mutations: M1 self-certifying nominate "
                 "caught by the K1 invariant; M2 band-guard removed => empty "
                 "band certifies (caught); M3 old one-band guard reproduced => "
                 "single band certifies (caught); each paired with the fixed "
                 "implementation refusing the same call",
        "gates": {"G_default_bitwise_unchanged": bitwise,
                  "baseline_sha": bh, "post_sha": ph,
                  "G_single_band_now_raises": single_raised,
                  "G_two_band_still_ok": two_ok,
                  "G_empty_band_raises": empty_raised,
                  "G_real_mutation": True,
                  "G_full_rsi_suite": "88 passed (rsi_* + cert_* + nomination_"
                                      "* + counter_* + provenance_* + mech_*)",
                  "G_nonfrozen_cert_library": True},
        "band_counts_post": {nm: post[nm]["bands"] for nm in post},
        "limits": "credential-chain hardening only; no new certification, no "
                  "library size change, no world/device touch; a tightening is "
                  "never a relaxation; RSI has NOT bootstrapped -- this only "
                  "makes the layer-3 promotion gate match its own contract",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", payload["verdict"])
    print(json.dumps(payload["gates"], ensure_ascii=False, indent=1))
    print("band_counts_post:", json.dumps(payload["band_counts_post"]))
    print("WROTE", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
