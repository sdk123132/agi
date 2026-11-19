"""docs/1707 verification dump: promote() distinctness guard.

Checks, all deterministic booleans (no statistics, no lives):
  * a SINGLE band written twice now RAISES  (the r4 count-guard hole)
  * two DISTINCT bands still certify        (tightening, not a lockout)
  * three labels containing one duplicate still certify (dedup >= 2 => ok)
  * one label and empty still raise
  * all five registered entries carry mutually distinct bands (>= 3 each)
  * default_* library output is bit-for-bit == the pre-1707 baseline, which
    itself equals the r4 (docs/1705) baseline SHA 85e0a2a0d13c459d
  * G-real-mutation: a count-only (r4) implementation would certify the
    duplicate-labeled call, i.e. the new distinctness guard is load-bearing.

Reads results/_cert_baseline_pre1707.json; writes only
results/promote_distinctness_1707.json. Modifies nothing, kills nothing.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain.cert_library import (  # noqa: E402
    CertifiedLibrary, LibraryEntry, default_curiosity_library,
    default_invariant_library, default_mech_library)

OUT = ROOT / "results" / "promote_distinctness_1707.json"
BASE = ROOT / "results" / "_cert_baseline_pre1707.json"
R4_SHA = "85e0a2a0d13c459d"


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
            "distinct_bands": {k: len(set(lib.entries[k].bands)) for k in keys},
            "prov": {k: len(lib.entries[k].provenance_docs) for k in keys},
            "pending": len(lib.pending()),
            "counter": len(lib.pending_counter()),
        }
    return out


def sha(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False,
                                     sort_keys=True).encode()).hexdigest()[:16]


def outcome(bands):
    lib = default_mech_library()
    try:
        lib.promote("t", ("docs/9999",), bands, "e", "d")
        return ("certified", lib.is_certified("t"))
    except ValueError:
        return ("raised", not lib.is_certified("t"))


class CountOnlyR4(CertifiedLibrary):
    """The r4 implementation: a COUNT guard (len(bands) < 2). Used only to
    prove the new distinctness guard is load-bearing."""

    def promote(self, fix, provenance_docs, bands, certified_by, device):
        if not provenance_docs:
            raise ValueError("no provenance")
        if len(bands) < 2:
            raise ValueError("need >=2 bands")
        entry = LibraryEntry(fix=fix, provenance_docs=tuple(provenance_docs),
                             bands=tuple(bands), certified_by=certified_by,
                             device=device)
        self.register(entry)
        return entry


def main():
    base = json.loads(BASE.read_text(encoding="utf-8"))
    bh = sha(base)
    post = snap()
    # The bitwise gate must compare like-for-like.  docs/1707 added a
    # `distinct_bands` field to the snapshot for reporting; the baseline schema
    # (docs/1705 / _cert_baseline_pre1707.json) does not carry it.  Hashing the
    # NEW field against the OLD schema would report a drift that is only my own
    # instrumentation, not the library -- the same class of mistake as changing
    # the object while measuring it.  So strip the reporting-only field from
    # the hashed view; report it separately.
    post_canonical = {
        nm: {k: v for k, v in post[nm].items() if k != "distinct_bands"}
        for nm in post}
    ph = sha(post_canonical)

    dup = outcome(("B1 1", "B1 1"))
    two = outcome(("B1 1", "B2 2"))
    three_dup = outcome(("B1 1", "B1 1", "B2 2"))
    one = outcome(("ONLY",))
    empty = outcome(())
    three_same = outcome(("X", "X", "X"))

    # G-real-mutation: the r4 count-only guard certifies the duplicate call
    r4 = CountOnlyR4()
    r4_certified_dup = False
    try:
        r4.promote("dup", ("docs/9999",), ("B1 1", "B1 1"), "e", "d")
        r4_certified_dup = r4.is_certified("dup")
    except ValueError:
        pass

    all_distinct = all(
        post[nm]["bands"][k] == post[nm]["distinct_bands"][k]
        for nm in post for k in post[nm]["bands"])

    gates = {
        "G_inherits_r4_baseline": bh == R4_SHA,
        "G_default_bitwise_unchanged": ph == bh, "post_sha": ph, "base_sha": bh,
        "G_dup_band_now_raises": dup == ("raised", True),
        "G_distinct_two_still_ok": two == ("certified", True),
        "G_distinct_with_dup_ok": three_dup == ("certified", True),
        "G_one_raises": one == ("raised", True),
        "G_empty_raises": empty == ("raised", True),
        "G_three_same_raises": three_same == ("raised", True),
        "G_entries_all_bands_distinct": all_distinct,
        "G_real_mutation": bool(r4_certified_dup),
    }
    verdict = ("L1_fix_verified" if all(
        gates[k] for k in gates if k != "G_inherits_r4_baseline") and
        gates["G_inherits_r4_baseline"] else
        "L2_default_broken" if not gates["G_default_bitwise_unchanged"]
        else "L3_lock_tautological" if not gates["G_real_mutation"]
        else "L4_no_defect")

    payload = {
        "prereg": "docs/1707",
        "verdict": verdict,
        "defect": "r4 tightened promote() to `len(bands) < 2` (a COUNT guard); "
                  "hard rule 3 wants two INDEPENDENT bands. A single band "
                  "written twice -- ('B1 1','B1 1') -- has len 2 and slipped "
                  "through (measured pre-fix: is_certified flipped True).",
        "fix": "if len(set(bands)) < 2: raise  (distinctness). Because "
               "len(set(bands)) <= len(bands) always, this rejects a strict "
               "superset of the r4 guard -- a tightening that re-opens no "
               "previously-passing path.",
        "outcomes": {"dup_B1_B1": dup, "two_distinct": two,
                     "three_with_dup": three_dup, "one_label": one,
                     "empty": empty, "three_same_X": three_same},
        "gates": gates,
        "band_counts_post": {nm: {k: post[nm]["bands"][k]
                                  for k in post[nm]["bands"]} for nm in post},
        "mutation_note": "G_real_mutation=True means the r4 count-only "
                         "implementation WOULD certify the duplicate-labeled "
                         "call, so the new distinctness check is load-bearing, "
                         "not tautological.",
        "limits": "credential-chain hardening follow-up to docs/1705/1706; no "
                  "new certification, no library size change, no world/device "
                  "touch, no lives; a tightening never a relaxation; RSI has "
                  "NOT bootstrapped -- this only closes the leak left by the "
                  "count guard.",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    for k, v in gates.items():
        print(f"  {k}: {v}")
    print("outcomes:", json.dumps(payload["outcomes"]))
    print("WROTE", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
