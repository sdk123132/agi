"""docs/1434: why did `tests` go red in the B1 probe when every earlier snapshot
had it green?

The failing test (test_x5_xref_does_not_change_counts_paired) runs the gap
checker TWICE in one process -- xref on, then off -- and asserts the triple
(checked, violations, exit_code) is identical.  The checker re-globs
docs/*预注册*.md on every call (avoidable_gap_check.py:95).  So if the document
set changes BETWEEN the two scans, the counts differ and the test fails for a
reason that has nothing to do with xref.

Timeline: the probe started 20:44:37 while I was writing docs/1426-1430.
Re-running the single test now passes (logs/x5_recheck_1434.txt), which suggests
interference rather than a regression -- but "it passes on retry" is not
mechanism evidence, so this reproduces it under control.

Controlled reproduction, WITHOUT touching the real docs/:
  a synthetic docs directory under results/_x5drift_1434/
  A_stable  nothing changes between the two scans  => counts must be EQUAL
  B_drift   one new pre-registration appears between scans => counts must DIFFER

The checker module's ROOT / REGISTRY / OUT constants are redirected to the temp
tree (module attributes only; the source file is NOT modified).  If that proves
impossible, the verdict is D3_not_reproducible and nothing is claimed.

Zero new band, zero new world, zero lives.  No script or test modified.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import importlib.util
import io
import json
import re
import shutil
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "x5_pair_drift_1434.json"
TMP = ROOT / "results" / "_x5drift_1434"
CHECKER = ROOT / "scripts" / "avoidable_gap_check.py"
REAL_REGISTRY = ROOT / "results" / "claims_registry_forward_20261120_c.json"

DOC = ("gaps_considered: none\n\n# {n} — 预注册 synthetic for docs/1434\n\n"
       "Controlled reproduction only; not a real pre-registration.\n")


def load_checker():
    spec = importlib.util.spec_from_file_location("gapchk_drift", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gapchk_drift"] = mod
    spec.loader.exec_module(mod)
    return mod


def scan(mod):
    """One checker run; returns (checked, violations, rc) like the real test."""
    argv, stdout = sys.argv, sys.stdout
    buf = io.StringIO()
    try:
        sys.argv = ["avoidable_gap_check.py", "--strict", "--no-write"]
        sys.stdout = buf
        rc = mod.main()
    finally:
        sys.argv, sys.stdout = argv, stdout
    m = re.search(r"checked (\d+) \| violations (\d+)", buf.getvalue())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), rc


def main():
    if TMP.exists():
        shutil.rmtree(TMP)          # only this probe's own temp tree
    docs = TMP / "docs"
    res = TMP / "results"
    docs.mkdir(parents=True)
    res.mkdir(parents=True)
    if not REAL_REGISTRY.exists():
        payload = {"prereg": "docs/1434", "verdict": "D3_not_reproducible",
                   "reason": "real registry missing, cannot seed temp tree"}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: D3_not_reproducible (registry missing)")
        return 0
    shutil.copyfile(REAL_REGISTRY, res / REAL_REGISTRY.name)

    # two synthetic pre-registrations above the cutoff (808)
    for n in (1901, 1902):
        (docs / f"{n}_预注册_synthetic.md").write_text(DOC.format(n=n),
                                                      encoding="utf-8")

    mod = load_checker()
    orig = (mod.ROOT, mod.REGISTRY, mod.OUT)
    mod.ROOT = str(TMP)
    mod.REGISTRY = str(res / REAL_REGISTRY.name)
    mod.OUT = str(res / "gap_out.json")

    detail = {}
    try:
        # ---- A_stable: nothing changes between scans ----
        a1 = scan(mod)
        a2 = scan(mod)
        detail["A_stable"] = {"scan1": a1, "scan2": a2,
                              "equal": (a1 == a2) if (a1 and a2) else None}
        # ---- B_drift: a new pre-registration appears between scans ----
        b1 = scan(mod)
        (docs / "1903_预注册_synthetic.md").write_text(DOC.format(n=1903),
                                                      encoding="utf-8")
        b2 = scan(mod)
        detail["B_drift"] = {"scan1": b1, "scan2": b2,
                             "equal": (b1 == b2) if (b1 and b2) else None}
    finally:
        mod.ROOT, mod.REGISTRY, mod.OUT = orig

    a, b = detail["A_stable"], detail["B_drift"]
    readable = all(x["scan1"] is not None and x["scan2"] is not None
                   for x in (a, b))
    nonzero = readable and a["scan1"][0] > 0
    if not readable or not nonzero:
        verdict = "D3_not_reproducible"
    elif not a["equal"]:
        verdict = "D2_stable_also_differs"
    elif b["equal"]:
        verdict = "D4_drift_no_effect"
    else:
        verdict = "D1_pair_drift_confirmed"

    payload = {
        "prereg": "docs/1434",
        "verdict": verdict,
        "limits": "synthetic docs in a temp tree only; real docs/ untouched; "
                  "no script or test modified; zero new band/world/life; "
                  "engineering fact, NOT an AGI capability reading",
        "mechanism": {
            "test_runs_checker_twice_in_process": True,
            "test_compares_triple": "(checked, violations, exit_code)",
            "checker_reglobs_each_call": "avoidable_gap_check.py:95 "
                                         "sorted(glob.glob(ROOT/docs/*预注册*.md))",
            "source_evidence_only_not_modified": True,
        },
        "timeline": {"probe_started": "20:44:37",
                     "docs_written_during_probe": "1426-1430 (20:47-21:0x)",
                     "single_test_rerun": "exit 0 PASS "
                                          "(logs/x5_recheck_1434.txt)"},
        "detail": detail,
        "temp_tree": str(TMP.relative_to(ROOT)),
        "discipline_conclusion": (
            "do not write docs/ or results/ while gates (incl. pytest) run; "
            "finish all writing first, then run gates, then read only"
            if verdict == "D1_pair_drift_confirmed" else "not established"),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    for k, v in detail.items():
        print(f"  {k}: scan1={v['scan1']} scan2={v['scan2']} equal={v['equal']}")
    print("  nonzero denominator:", nonzero)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())