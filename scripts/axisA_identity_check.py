"""docs/757: does a new axis-A result carry the identity its deltas need?

docs/735 found the identity of each delta lived in filenames and memory; docs/754 measured the
cost: of 272 deltas that are not in the registry, zero carry an arm or a control, so they can
never be pooled and can never be recovered.  This checker makes the field a write-time
obligation — as a warning first, for two rounds, in the rhythm of docs/749.

A delta node is any object with `mean` and `ci95` (the same rule docs/735 used).  It may carry
`comparison{arm, control, anchor, question_id}` itself, or the whole file may carry one such
block.  Files older than the cutoff in configs/axisA_identity_cutoff.json are grandfathered:
counted, never flagged, never rewritten.

usage:
    python scripts/axisA_identity_check.py            # warn only, exit 0
    python scripts/axisA_identity_check.py --strict   # exit 1 when a new file is missing identity
output: results/axisA_identity_check_20261120.json
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
CFG = os.path.join(ROOT, "configs", "axisA_identity_cutoff.json")
OUT = os.path.join(R, "axisA_identity_check_20261120.json")
KEYS = ("arm", "control", "anchor", "question_id")
EXCLUDE = ("identity_check", "coverage_audit", "family_table")


def deltas(obj, acc: list | None = None) -> list:
    """Every object carrying both `mean` and `ci95`, at any depth."""
    acc = [] if acc is None else acc
    if isinstance(obj, dict):
        if isinstance(obj.get("mean"), (int, float)) and obj.get("ci95"):
            acc.append(obj)
        for v in obj.values():
            deltas(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            deltas(v, acc)
    return acc


def has_identity(d) -> bool:
    return (isinstance(d, dict)
            and all(k in d and d[k] not in (None, "") for k in KEYS))


def check_file(path: str, cutoff_epoch: float) -> dict:
    name = os.path.basename(path)
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception as exc:                      # noqa: BLE001 - a scan must not die
        return {"file": name, "status": "parse_error", "error": str(exc),
                "deltas": 0, "with_identity": 0, "violations": 0}
    nodes = deltas(data)
    if not nodes:
        return {"file": name, "status": "no_deltas", "deltas": 0,
                "with_identity": 0, "violations": 0}
    top = data.get("comparison") if isinstance(data, dict) else None
    with_id = sum(1 for n in nodes if has_identity(n.get("comparison")) or has_identity(top))
    grandfathered = os.path.getmtime(path) < cutoff_epoch
    violations = 0 if grandfathered else len(nodes) - with_id
    return {"file": name, "status": ("grandfathered" if grandfathered else
                                     "ok" if violations == 0 else "violation"),
            "deltas": len(nodes), "with_identity": with_id, "violations": violations}


def exit_code(violations: int, strict: bool) -> int:
    return 1 if (strict and violations > 0) else 0


def main() -> int:
    strict = "--strict" in sys.argv
    no_write = "--no-write" in sys.argv
    root = R
    if "--root" in sys.argv:
        root = sys.argv[sys.argv.index("--root") + 1]
    if not no_write and os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    cfg = json.load(open(CFG, encoding="utf-8"))
    cutoff = float(cfg["cutoff_epoch"])
    files = [p for p in sorted(glob.glob(os.path.join(root, "axisA_*.json")))
             if not any(x in os.path.basename(p) for x in EXCLUDE)]
    rows = [check_file(p, cutoff) for p in files]
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    violations = sum(r["violations"] for r in rows)
    out = {"registry": "docs/757", "cutoff_epoch": cutoff, "cutoff_iso": cfg["cutoff_iso"],
           "mode": "strict" if strict else "warn", "root": root,
           "files_scanned": len(files),
           "by_status": by_status,
           "deltas_total": sum(r["deltas"] for r in rows),
           "deltas_with_identity": sum(r["with_identity"] for r in rows),
           "violations": violations, "rows": rows,
           "rule": "a delta node in a file written after the cutoff must carry "
                   "comparison{arm,control,anchor,question_id}, on the node or at file level"}
    if not no_write:
        json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("files %d | %s | deltas %d (with identity %d) | violations %d"
          % (len(files), by_status, out["deltas_total"], out["deltas_with_identity"],
             violations))
    for r in rows:
        if r["status"] == "violation":
            print("  VIOLATION %-52s %d/%d deltas without identity"
                  % (r["file"], r["violations"], r["deltas"]))
    code = exit_code(violations, strict)
    print("mode %s -> exit %d%s" % (out["mode"], code,
                                    "" if strict else " (warn only)"))
    print("json", OUT if not no_write else "(not written, --no-write)")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
