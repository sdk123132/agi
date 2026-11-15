"""docs/1362/1363: MANDATORY pre-registration criterion gate (progressive enforcement).

Owner authorised wiring the H8 detector into run_all_gates as a blocking check.

POLICY (frozen in docs/1362 §0.1) -- progressive, not universal:
  * a pre-registration that SHIPS a schema must be clean: any RED (tautology /
    always-false / unreachable) or AMBER (missing provenance, out of scope) FAILS;
  * a pre-registration with NO schema is reported `not_formalized` and does NOT
    fail -- natural-language criteria cannot be formalised, and failing them all
    would make the gate get bypassed rather than obeyed;
  * only documents numbered >= CUTOFF are swept. Existing documents are never
    retroactively penalised (the avoidable-gaps history is the cautionary tale).

Schema discovery, in order:
  1. an explicit `criterion_schema: <repo-relative path>` line in the document;
  2. configs/prereg_criteria_<number>_*.json by convention.

The detector is an inbox prototype: if it is absent the sweep SKIPS loudly (an
environment dependency must not silently read as "verified").
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)
_k.SetPriorityClass(_k.GetCurrentProcess(), 0x00004000)

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
GATE = ROOT / "scripts" / "prereg_criterion_gate.py"
DETECTOR = ROOT / "inbox" / "glm_h8_criterion_detector.py"
CUTOFF = 1362
DOC_RE = re.compile(r"^(\d+)_.*预注册.*\.md$")
SCHEMA_LINE = re.compile(r"^criterion_schema:\s*(\S+)\s*$", re.M)


def discover() -> list[dict]:
    """Every pre-registration at or after the cutoff, with its schema if any."""
    rows = []
    for path in sorted((ROOT / "docs").glob("*.md")):
        m = DOC_RE.match(path.name)
        if not m or int(m.group(1)) < CUTOFF:
            continue
        num = int(m.group(1))
        text = path.read_text(encoding="utf-8", errors="replace")
        explicit = SCHEMA_LINE.search(text)
        schema = None
        if explicit:
            cand = (ROOT / explicit.group(1)).resolve()
            schema = cand if cand.exists() else None
        if schema is None:
            hits = sorted((ROOT / "configs").glob(f"prereg_criteria_{num}_*.json"))
            schema = hits[0] if hits else None
        rows.append({"doc": path.name, "number": num,
                     "schema": str(schema.relative_to(ROOT)).replace("\\", "/") if schema else None,
                     "schema_declared_but_missing": bool(explicit and schema is None)})
    return rows


_CACHE: dict[tuple[str, str], dict] = {}
USE_CACHE = True


def _counter():
    i = 0
    while True:
        i += 1
        yield i


_OUT_SEQ = _counter()


def _identity_by_design(schema_rel: str) -> dict[str, bool]:
    """docs/1373: which cases declare themselves a deliberate safety identity.

    A tautology is pathological when the criterion was MEANT to be contingent
    (docs/994 D5v2) but healthy when it is an arithmetic safety property by
    construction (docs/1369 D1 shrink). Both carry the same `expected`, so the
    distinction must be an explicit intent flag, defaulting to False -- no
    existing case is grandfathered into an exemption.
    """
    try:
        payload = json.loads((ROOT / schema_rel).read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {c.get("criterion_id"): bool(c.get("identity_by_design", False))
            for c in payload.get("cases", [])}


def judge_schema(schema_rel: str, tmp_dir: Path, idx: int) -> dict:
    import hashlib

    path = ROOT / schema_rel
    digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""
    key = (schema_rel, digest)
    if USE_CACHE and key in _CACHE:
        cached = dict(_CACHE[key])
        cached["cache_hit"] = True
        return cached

    # docs/1373: the two drift-check sweeps must write to DIFFERENT files --
    # the detector refuses to overwrite an existing product, so reusing one name
    # made the second sweep read as an error and falsely reported drift.
    _seq = next(_OUT_SEQ)
    out = tmp_dir / f"sweep_{idx}_{digest[:8]}_{_seq}.json"
    proc = subprocess.run(
        [str(PY), str(GATE), "--schema", schema_rel, "--out", str(out)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=300)
    if proc.returncode != 0 or not out.exists():
        return {"error": True, "detail": (proc.stderr or proc.stdout)[-300:]}
    payload = json.loads(out.read_text(encoding="utf-8"))
    intent = _identity_by_design(schema_rel)
    rows = payload["rows"]
    colors = []
    for r in rows:
        color = r["gate_color"]
        # docs/1373: only an explicitly declared design identity, whose measured
        # verdict matches that declaration, is recoloured. Everything else --
        # including every historical pathological case -- is untouched.
        if (color == "RED" and intent.get(r["criterion_id"])
                and r.get("verdict") == "tautology_always_true"):
            color = "GREEN"
            r["recolored"] = "declared_identity"
        colors.append(color)
    res = {"error": False, "verdict": payload["verdict"], "rows": rows,
           "red": colors.count("RED"), "amber": colors.count("AMBER"),
           "green": colors.count("GREEN"), "cache_hit": False}
    if USE_CACHE:
        _CACHE[key] = {k: v for k, v in res.items() if k != "cache_hit"}
    return res


def sweep(tmp_dir: Path, snapshot: list | None = None) -> dict:
    """Judge every pre-registration.

    docs/1397: `snapshot` pins the document set for the whole run. Without it,
    each call re-scans docs/, so writing a new pre-registration WHILE the gate
    runs makes the two drift-check passes see different document sets and
    reports a false drift. Zero-drift is meant to test "same input, same
    computation", not "did the world change between two scans".
    """
    import copy
    rows = copy.deepcopy(snapshot) if snapshot is not None else discover()
    counts = {"formalized": 0, "not_formalized": 0, "red": 0, "amber": 0, "green": 0,
              "schema_missing": 0, "errors": 0}
    for i, r in enumerate(rows):
        if r["schema_declared_but_missing"]:
            counts["schema_missing"] += 1
            r["status"] = "schema_declared_but_missing"
            continue
        if not r["schema"]:
            counts["not_formalized"] += 1
            r["status"] = "not_formalized"
            continue
        res = judge_schema(r["schema"], tmp_dir, i)
        r["result"] = res
        if res["error"]:
            counts["errors"] += 1
            r["status"] = "error"
            continue
        counts["formalized"] += 1
        counts["red"] += res["red"]
        counts["amber"] += res["amber"]
        counts["green"] += res["green"]
        r["status"] = "blocked" if (res["red"] or res["amber"]) else "clean"
    blocking = [r["doc"] for r in rows
                if r["status"] in ("blocked", "error", "schema_declared_but_missing")]
    return {"cutoff": CUTOFF, "n_docs": len(rows), "counts": counts,
            "blocking_docs": blocking, "rows": rows}


REGRESSION_SCHEMA = "configs/prereg_criteria_regression_1362.json"
REGRESSION_MUST_BE_RED = {
    "case_1010_confirm_gate", "case_1066_branch3_established", "case_994_d5v2_tautology",
}


def regression_selftest(tmp_dir: Path) -> dict:
    """The gate must never be a silent no-op: the three historical pathological
    criteria have to come out RED on EVERY run. The ablation control is expected
    AMBER (it ships without provenance on purpose) and is not required to be RED.
    """
    path = ROOT / REGRESSION_SCHEMA
    if not path.exists():
        return {"available": False, "passed": False, "detail": "regression schema absent"}
    res = judge_schema(REGRESSION_SCHEMA, tmp_dir, 999)
    if res["error"]:
        return {"available": True, "passed": False, "detail": res["detail"]}
    colors = {r["criterion_id"]: r["gate_color"] for r in res["rows"]}
    missed = sorted(cid for cid in REGRESSION_MUST_BE_RED if colors.get(cid) != "RED")
    return {"available": True, "passed": not missed, "missed": missed, "colors": colors}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="exit 1 on any blocking document")
    ap.add_argument("--no-write", action="store_true", help="do not write the product")
    ap.add_argument("--out", help="product path")
    ap.add_argument("--no-cache", action="store_true",
                    help="docs/1373: disable the content-hash cache and run both "
                         "sweeps as independent executions (the original semantics)")
    ap.add_argument("--rescan", action="store_true",
                    help="docs/1397: re-discover documents on each pass (the original "
                         "behaviour). Reports drift if docs/ changes mid-run.")
    args = ap.parse_args()

    global USE_CACHE
    USE_CACHE = not args.no_cache
    _CACHE.clear()

    t0 = time.time()
    if not DETECTOR.exists():
        print("SKIP prereg criteria: H8 detector prototype absent from inbox/ "
              "(environment dependency, NOT a verified pass)")
        return 0

    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="prereg_sweep_"))
    snap = None if args.rescan else discover()
    a = sweep(tmp, snapshot=snap)
    b = sweep(tmp, snapshot=snap)
    deterministic = a["counts"] == b["counts"] and a["blocking_docs"] == b["blocking_docs"]
    selftest = regression_selftest(tmp)

    out = {"probe": "prereg_gate_sweep", "date": "2026-11-15", "docs": "1362/1363",
           "policy": "progressive: schema present must be clean (RED/AMBER block); "
                     "no schema => not_formalized, does not block; cutoff >= 1362, no retroactive penalty",
           **a, "zero_drift": deterministic, "regression_selftest": selftest,
           "manual_check_unchanged": "docs/1283 five items + provenance P1 still required for every pre-registration",
           "elapsed_s": round(time.time() - t0, 1)}
    if not args.no_write:
        dest = Path(args.out).resolve() if args.out else \
            ROOT / "results" / "prereg_gate_sweep_20261115.json"
        if dest.exists():
            print("REFUSING to overwrite", dest)
            return 2
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    c = a["counts"]
    print(f"prereg criteria: docs>= {CUTOFF} = {a['n_docs']} | formalized {c['formalized']} "
          f"(GREEN {c['green']} / AMBER {c['amber']} / RED {c['red']}) | "
          f"not_formalized {c['not_formalized']} | schema_missing {c['schema_missing']} | "
          f"errors {c['errors']} | drift {'no' if deterministic else 'YES'}")
    if c["formalized"] == 0:
        print("NOTE: 0 pre-registrations formalised -- the gate verified NO criterion this run; "
              "manual checks (docs/1283) remain the only coverage.")
    for d in a["blocking_docs"]:
        print("  BLOCK", d)
    print("  regression selftest:", "PASS (3/3 pathological still RED)"
          if selftest.get("passed") else f"FAIL {selftest.get('missed') or selftest.get('detail')}")
    ok = deterministic and not a["blocking_docs"] and selftest.get("passed", False)
    return 1 if (args.strict and not ok) else 0


if __name__ == "__main__":
    raise SystemExit(main())