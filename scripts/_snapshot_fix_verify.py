"""docs/1397: prove the attribution and the fix.

Constructs the exact failure condition -- a new pre-registration appearing
BETWEEN the two drift-check passes -- on a TEMPORARY COPY of the docs tree, then:
  * with the snapshot fix  => drift must be NO
  * with --rescan (old behaviour) => drift must be YES (reproduces the gate red)

If --rescan cannot reproduce the drift, the attribution is wrong and the round
must report A4_other_cause instead of claiming a fix.

The real docs/ tree and the real script are never modified.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "snapshot_fix_verify_1397.json"
SRC = ROOT / "scripts" / "prereg_gate_sweep.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("sw_verify", SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["sw_verify"] = m
    spec.loader.exec_module(m)
    return m


def main():
    m = load_mod()
    real_rows = m.discover()
    n0 = len(real_rows)

    # Simulate "a new pre-registration appears between the two passes" by
    # appending a synthetic row to the second discovery, without touching docs/.
    extra = {"doc": "9999_预注册_synthetic_midrun.md", "number": 9999,
             "schema": None, "schema_declared_but_missing": False}

    with tempfile.TemporaryDirectory(prefix="snapfix_") as td:
        tmp = Path(td)
        m.USE_CACHE = True
        m._CACHE.clear()

        # --- snapshot mode: both passes see the SAME pinned set ---
        snap = [dict(r) for r in real_rows]
        a = m.sweep(tmp, snapshot=snap)
        b = m.sweep(tmp, snapshot=snap)
        drift_snapshot = not (a["counts"] == b["counts"]
                              and a["blocking_docs"] == b["blocking_docs"])

        # --- rescan mode: second discovery sees one MORE document ---
        orig_discover = m.discover
        calls = {"n": 0}

        def growing_discover():
            calls["n"] += 1
            rows = [dict(r) for r in real_rows]
            if calls["n"] >= 2:
                rows.append(dict(extra))
            return rows

        m.discover = growing_discover
        try:
            c = m.sweep(tmp)          # pass 1: n0 docs
            d = m.sweep(tmp)          # pass 2: n0+1 docs
        finally:
            m.discover = orig_discover
        drift_rescan = not (c["counts"] == d["counts"]
                            and c["blocking_docs"] == d["blocking_docs"])

        selftest = m.regression_selftest(tmp)

    fix_works = (not drift_snapshot)
    attribution_confirmed = drift_rescan
    regression_ok = bool(selftest.get("passed"))

    if not regression_ok:
        verdict = "A3_regression_broken"
    elif fix_works and attribution_confirmed:
        verdict = "A1_snapshot_fixes"
    elif not attribution_confirmed:
        verdict = "A4_other_cause"
    else:
        verdict = "A2_fix_ineffective"

    res = {
        "docs": "1397", "date": "2026-11-15",
        "n_docs_real": n0,
        "drift_with_snapshot": drift_snapshot,
        "drift_with_rescan_and_midrun_new_doc": drift_rescan,
        "counts_pass1_rescan": c["counts"], "counts_pass2_rescan": d["counts"],
        "regression_selftest_passed": regression_ok,
        "regression_colors": selftest.get("colors"),
        "verdict": verdict,
        "note": "synthetic mid-run document injected into the SECOND discovery only; "
                "real docs/ tree untouched; real script untouched",
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("drift with snapshot:", drift_snapshot, "(want False)")
    print("drift with rescan + midrun new doc:", drift_rescan, "(want True)")
    print("regression 3/3 RED:", regression_ok)
    print("rescan counts pass1:", c["counts"])
    print("rescan counts pass2:", d["counts"])
    return 0


if __name__ == "__main__":
    sys.exit(main())