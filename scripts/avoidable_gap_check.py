"""docs/808: make the claims table expire - a new pre-registration must say which gaps it faces.

docs/805 listed ten claims whose missing prediction is now on record.  A list does nothing on its
own: the next person can write a preregistration without reading it and repeat the same omission.
This checker requires one line in every pre-registration numbered 808 or later:

    gaps_considered: C02, C09        or        gaps_considered: none

The ids must exist in the forward claims registry.  Missing line and unknown id are both
violations, but the checker only warns for one round, in the rhythm of docs/749.

usage:
    python scripts/avoidable_gap_check.py            # warn only, exit 0
    python scripts/avoidable_gap_check.py --strict   # exit 1 on any violation
output: results/avoidable_gap_check_20261120.json
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "results", "claims_registry_forward_20261120_c.json")
OUT = os.path.join(ROOT, "results", "avoidable_gap_check_20261120.json")
CUTOFF = 808
DOC_NO = re.compile(r"(\d+)")


def check_doc(path: str, valid_ids: set[str], keywords: dict | None = None) -> dict:
    name = os.path.basename(path)
    text = open(path, encoding="utf-8", errors="replace").read()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("gaps_considered:")]
    if not lines:
        return {"file": name, "status": "missing_line", "ids": [],
                "violations": ["no gaps_considered line"]}
    raw = lines[0].split(":", 1)[1].strip()
    ids = [] if raw.lower() == "none" else [x.strip() for x in re.split(r"[,\s]+", raw) if x.strip()]
    problems = [] if raw.lower() == "none" or ids else ["gaps_considered is empty"]
    problems += [f"unknown id {i}" for i in ids if i not in valid_ids]
    # docs/812: citing an id without touching its topic is ceremonial filling
    for i in ids:
        if i in valid_ids and keywords:
            words = keywords.get(i) or []
            if words and not any(w in text for w in words):
                problems.append(f"keyword_missing: {i} cited but none of {words} appears")
    return {"file": name, "status": "ok" if not problems else "violation",
            "ids": ids, "violations": problems}


def print_criterion_gate_xref() -> None:
    """docs/1367: cross-reference ONLY -- never part of this checker's verdict.

    The criterion gate (docs/1362/1363) judges formalised criterion schemas; this
    checker judges the `gaps_considered:` line. Mixing them would silently shift the
    historical violation count, so the gate is invoked read-only and its summary is
    printed as an aside. Any failure here degrades to a notice and must NOT make this
    checker fail.
    """
    import subprocess
    script = os.path.join(ROOT, "scripts", "prereg_gate_sweep.py")
    if not os.path.exists(script):
        print("[xref] prereg criteria: unavailable (sweep script absent)")
        return
    try:
        proc = subprocess.run([sys.executable, script, "--no-write"], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=300)
        line = next((l for l in proc.stdout.splitlines()
                     if l.startswith("prereg criteria:")), None)
        print("[xref] " + (line or "unavailable (no summary)"))
        note = next((l for l in proc.stdout.splitlines() if l.startswith("NOTE:")), None)
        if note:
            print("[xref] " + note)
    except Exception as exc:
        print(f"[xref] prereq criteria: unavailable ({type(exc).__name__})")


def main() -> int:
    strict = "--strict" in sys.argv
    no_write = "--no-write" in sys.argv
    if not no_write and os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    if not os.path.exists(REGISTRY):
        print("REGISTRY MISSING:", REGISTRY)
        return 2
    claims = json.load(open(REGISTRY, encoding="utf-8"))["claims"]
    valid = {c["id"] for c in claims}
    keywords = {c["id"]: c.get("keywords", []) for c in claims}

    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "docs", "*预注册*.md"))):
        m = DOC_NO.match(os.path.basename(path))
        if not m or int(m.group(1)) < CUTOFF:
            continue
        rows.append(check_doc(path, valid, keywords))
    violations = sum(len(r["violations"]) for r in rows)
    out = {"registry": "docs/808", "cutoff": CUTOFF, "valid_ids": sorted(valid),
           "docs_checked": len(rows), "rows": rows, "violations": violations,
           "mode": "strict" if strict else "warn",
           "rule": "a preregistration numbered 808 or later must name the claim ids it faces, "
                   "or say none; unknown ids and a missing line are both violations"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1) if not no_write else None

    for r in rows:
        print("%-46s %-13s %s" % (r["file"][:46], r["status"], r["ids"] or "-"))
    print("checked %d | violations %d | mode %s"
          % (len(rows), violations, out["mode"]))
    print("json", OUT if not no_write else "(not written, --no-write)")
    # docs/1367: aside only; does not touch `violations` or the return value below.
    print_criterion_gate_xref()
    return 1 if (strict and violations) else 0


if __name__ == "__main__":
    raise SystemExit(main())
