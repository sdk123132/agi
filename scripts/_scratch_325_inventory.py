"""docs/325: repo-wide inventory of which result JSONs can be recomputed under criteria v2.

Read-only. Classification (fixed before the scan):
  L  has non-empty seed_rows with seed/arm/alive/meals50
  A  has cells/criteria/segments but no seed_rows
  J  has verdict / close_organization / criteria
  O  everything else

output: results/ledger_inventory_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
NEED = ("seed", "arm", "alive", "meals50")


def classify(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {"name": str(p.relative_to(ROOT)).replace("\\", "/"), "class": "parse_failed"}
    if not isinstance(d, dict):
        return {"name": str(p.relative_to(ROOT)).replace("\\", "/"), "class": "O"}
    rows = d.get("seed_rows")
    has_L = isinstance(rows, list) and bool(rows) and all(
        isinstance(r, dict) and all(k in r for k in NEED) for r in rows[:50])
    has_A = any(k in d for k in ("cells", "criteria", "segments"))
    has_J = any(k in d for k in ("verdict", "close_organization", "criteria"))
    cls = "L" if has_L else ("A" if has_A else "O")
    return {"name": str(p.relative_to(ROOT)).replace("\\", "/"), "class": cls,
            "judgment": has_J, "rows": len(rows) if isinstance(rows, list) else 0}


def main() -> int:
    out_path = R / "ledger_inventory_20261108.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    recs = []
    for p in sorted(R.rglob("*.json")):
        recs.append(classify(p))

    j = [r for r in recs if r.get("judgment")]
    jl = [r for r in j if r["class"] == "L"]
    ja = [r for r in j if r["class"] == "A"]
    jo = [r for r in j if r["class"] == "O"]
    failed = [r for r in recs if r["class"] == "parse_failed"]

    out = {
        "scanned": len(recs),
        "classes": {c: sum(1 for r in recs if r["class"] == c) for c in ("L", "A", "O", "parse_failed")},
        "judgments": {"total": len(j), "J_and_L": len(jl), "J_and_A": len(ja), "J_and_O": len(jo)},
        "share_recomputable": (len(jl) / len(j)) if j else None,
        "verdict": {"majority_not_recomputable": bool(j and len(jl) / len(j) < 0.5)},
        "J_and_A_files": [r["name"] for r in ja],
        "J_and_O_files": [r["name"] for r in jo],
        "parse_failed_files": [r["name"] for r in failed],
        "rows_in_ledgers": {r["name"]: r.get("rows", 0) for r in jl},
        "seconds": round(time.time() - t0, 1),
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("scanned", out["scanned"], "classes", out["classes"])
    print("judgments", out["judgments"], "share J&L", out["share_recomputable"])
    print("J&A files:", out["J_and_A_files"])
    print("J&O files:", out["J_and_O_files"])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
