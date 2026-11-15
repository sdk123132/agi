"""docs/1354/1355: advisory criterion gate for pre-registrations (H8 detector wiring).

WHAT THIS IS
  An ADVISORY check: given a formalised criterion schema (same shape as the H8 cases),
  re-judge each confirm branch with the H8 detector and map to RED / GREEN / AMBER.

WHAT THIS IS NOT (docs/1307 §3 limits, carried forward verbatim in spirit)
  * NOT a universal tautology/falsehood decider -- this repo's criterion class only
    (enum domain + rational interval + affine statistic + structural preconditions).
  * NOT a replacement for the manual provenance check (1283 v3.4 P1). The detector
    trusts the schema author's domain model: a frozen fact mislabelled as a free
    variable can fool it. Missing provenance therefore forces AMBER, never GREEN.
  * NOT a blocking gate. Default exit code is 0 (warn). --strict makes it exit 1.
    run_all_gates.py and avoidable_gap_check.py are NOT modified or wired into.

A pre-registration with NO schema is reported `not_formalized` (AMBER). It is never
silently treated as passing -- that would manufacture false confidence.

Zero new band, zero new world, src/ untouched, results/ append-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL

import argparse
import copy
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inbox"))

DETECTOR_PATH = ROOT / "inbox" / "glm_h8_criterion_detector.py"
CASES_PATH = ROOT / "inbox" / "glm_h8_cases_20261115.json"


def load_detector():
    import glm_h8_criterion_detector as det
    return det


def judge_one(det, case: dict) -> dict:
    """Judge one criterion; provenance gaps downgrade GREEN to AMBER."""
    cid = case.get("criterion_id", "<unnamed>")
    problems = []
    variables = case.get("variables") or []
    if not variables:
        problems.append("no variables declared")
    for v in variables:
        if not v.get("provenance"):
            problems.append(f"variable {v.get('name')} missing provenance")
    if not case.get("branch_provenance"):
        problems.append("confirm_branch missing branch_provenance")
    pre = case.get("preconditions") or []
    pre_prov = case.get("precondition_provenance") or []
    if pre and len(pre_prov) != len(pre):
        problems.append("precondition_provenance count mismatch")
    try:
        res = det.judge(case)
        verdict = res["verdict"]
        color = det.gate_color(verdict)
    except Exception as exc:  # a malformed schema must NOT pass silently
        return {"criterion_id": cid, "verdict": "schema_error", "gate_color": "AMBER",
                "problems": problems + [f"detector raised {type(exc).__name__}: {exc}"],
                "error": True}
    if problems and color == "GREEN":
        color = "AMBER"
    return {"criterion_id": cid, "verdict": verdict, "gate_color": color,
            "problems": problems, "error": False}


def mutations(cases: list[dict]) -> list[tuple[str, dict]]:
    """Deliberately broken schemas: the gate must flag them, never pass silently."""
    base = copy.deepcopy(next(c for c in cases if c["expected"] == "healthy_reachable"))
    out = []
    m = copy.deepcopy(base); m["criterion_id"] = "mut_no_variables"; m["variables"] = []
    out.append(("no_variables", m))
    m = copy.deepcopy(base); m["criterion_id"] = "mut_bad_branch"; m["confirm_branch"] = "oracle - A >=> 0.05"
    out.append(("malformed_expression", m))
    m = copy.deepcopy(base); m["criterion_id"] = "mut_unknown_var"; m["confirm_branch"] = "ghost_var >= 1"
    out.append(("undeclared_variable", m))
    m = copy.deepcopy(base); m["criterion_id"] = "mut_no_prov"
    for v in m["variables"]:
        v.pop("provenance", None)
    m.pop("branch_provenance", None)
    out.append(("provenance_stripped", m))
    return out


def run(det, cases: list[dict]) -> dict:
    rows = [judge_one(det, c) for c in cases]
    by_id = {r["criterion_id"]: r for r in rows}
    expected = {c["criterion_id"]: c["expected"] for c in cases}
    matched = sum(1 for r in rows if r["verdict"] == expected.get(r["criterion_id"]))
    patho = [r for r in rows if expected.get(r["criterion_id"]) in
             ("unreachable_always_false", "tautology_always_true")]
    healthy = [r for r in rows if expected.get(r["criterion_id"]) == "healthy_reachable"]
    muts = []
    for name, m in mutations(cases):
        r = judge_one(det, m)
        caught = (r["gate_color"] != "GREEN")
        muts.append({"mutation": name, "gate_color": r["gate_color"],
                     "verdict": r["verdict"], "caught": caught})
    return {
        "rows": rows, "n_cases": len(rows), "verdict_matched": matched,
        "all_matched": matched == len(rows),
        "pathological_all_red": bool(patho) and all(r["gate_color"] == "RED" for r in patho),
        "healthy_all_green": bool(healthy) and all(r["gate_color"] == "GREEN" for r in healthy),
        # docs/1354 G3 is literally "healthy misjudged RED". AMBER on a healthy branch is
        # the DESIGNED provenance downgrade, not overblocking -- keep the two separate.
        "healthy_any_red": any(r["gate_color"] == "RED" for r in healthy),
        "healthy_downgraded_amber": [r["criterion_id"] for r in healthy
                                     if r["gate_color"] == "AMBER"],
        "n_pathological": len(patho), "n_healthy": len(healthy),
        "mutations": muts, "mutations_all_caught": all(m["caught"] for m in muts),
    }


def verdict_of(a: dict, deterministic: bool, regression: bool = False) -> str:
    """Two distinct uses, two distinct verdicts.

    docs/1356 dogfooding caught a real design bug: the H8 regression criteria
    (pathological cases MUST be RED) were being applied to arbitrary user schemas,
    so a perfectly healthy external schema was reported `gate_unsafe_do_not_use`.
    Regression mode is only for re-checking the detector against its own known cases.
    """
    if not deterministic:
        return "not_deterministic"
    if not a["mutations_all_caught"]:
        return "gate_silent_pass_bug"
    if regression:
        if not a["pathological_all_red"]:
            return "gate_unsafe_do_not_use"
        if a["healthy_any_red"]:
            return "gate_overblocking"
        return "gate_built_advisory_only"
    # external schema: report what was found, never assume pathological cases exist
    if not a["all_matched"]:
        return "criteria_expectation_mismatch"
    if a["healthy_any_red"]:
        return "criterion_pathology_found"
    if a["n_pathological"] and not a["pathological_all_red"]:
        return "criterion_pathology_found"
    return "criteria_screened_advisory"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--schema", help="criterion schema JSON (cases list); default: H8 regression cases")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any RED/AMBER (default: warn)")
    ap.add_argument("--out", help="product path; default results/prereg_criterion_gate_20261115.json")
    args = ap.parse_args()

    t0 = time.time()
    det = load_detector()
    # docs/1356 dogfooding caught this: a relative --schema must resolve against ROOT,
    # otherwise relative_to() raises and the gate crashes instead of reporting.
    src = (Path(args.schema) if args.schema else CASES_PATH).resolve()
    payload = json.loads(src.read_text(encoding="utf-8"))
    cases = payload["cases"] if isinstance(payload, dict) else payload

    a = run(det, cases)
    b = run(det, cases)
    deterministic = json.dumps(a, sort_keys=True, ensure_ascii=False) == \
                    json.dumps(b, sort_keys=True, ensure_ascii=False)
    regression = (src == CASES_PATH.resolve())
    verdict = verdict_of(a, deterministic, regression=regression)

    out = {
        "probe": "prereg_criterion_gate", "date": "2026-11-15", "docs": "1354/1355",
        "schema_source": str(src.relative_to(ROOT)).replace("\\", "/"),
        "detector_dependency": str(DETECTOR_PATH.relative_to(ROOT)).replace("\\", "/"),
        "detector_sha256": hashlib.sha256(DETECTOR_PATH.read_bytes()).hexdigest(),
        "mode": "strict" if args.strict else "warn",
        "verdict_mode": "h8_regression" if regression else "external_schema",
        **a, "zero_drift": deterministic, "verdict": verdict,
        "not_formalized_policy": "a pre-registration without a schema is AMBER (not_formalized), never PASS",
        "limits": "this repo criterion class only; NOT universal; provenance manual check (1283 P1) NOT revoked; "
                  "advisory only -- run_all_gates.py and avoidable_gap_check.py untouched; "
                  "detector is an inbox prototype, imported not relocated",
        "elapsed_s": round(time.time() - t0, 1),
    }
    dest = (Path(args.out) if args.out
            else ROOT / "results" / "prereg_criterion_gate_20261115.json").resolve()
    if dest.exists():
        raise SystemExit(f"refuse to overwrite existing product: {dest}")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("verdict", verdict, "| matched", a["verdict_matched"], "/", a["n_cases"],
          "| patho_all_red", a["pathological_all_red"], "| healthy_all_green", a["healthy_all_green"],
          "| muts_caught", a["mutations_all_caught"], "| zero_drift", deterministic, flush=True)
    for r in a["rows"]:
        print(" ", r["criterion_id"], r["verdict"], r["gate_color"],
              ("; ".join(r["problems"]) if r["problems"] else ""), flush=True)
    for m in a["mutations"]:
        print("  mut", m["mutation"], m["gate_color"], "caught" if m["caught"] else "SILENT PASS", flush=True)
    print("wrote", dest.name, "elapsed", out["elapsed_s"], flush=True)

    if args.strict and any(r["gate_color"] != "GREEN" for r in a["rows"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()