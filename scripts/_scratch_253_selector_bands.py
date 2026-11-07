"""docs/253: band selection for the selector replication, after combo_mp consumed
973200-973279 and 973280-973359.

Takes the docs/250 merged ledger (v2) gaps and subtracts the combo_mp bands, then
checks the two candidates. Read-only; registers nothing by itself.

output: results/selector_band_audit_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "results" / "band_ledger_merged_v2_20261107.json"
OUT = ROOT / "results" / "selector_band_audit_20261107.json"

CONSUMED_SINCE = [(973_200, 973_279, "combo_mp registered band (docs/250)"),
                  (973_280, 973_359, "combo_mp independent band (docs/250)")]
CANDIDATES = [(973_360, 973_439), (973_440, 973_519)]


def main() -> int:
    doc = json.loads(LEDGER.read_text(encoding="utf-8"))
    gaps = [(g["start"], g["end"]) for g in doc["free_gaps_900k_999k_min80"]]

    def free_after(lo, hi):
        """True when [lo,hi] sits inside one gap and touches no consumed block."""
        inside = any(a <= lo and hi <= b for a, b in gaps)
        clash = any(not (hi < a or lo > b) for a, b, _ in CONSUMED_SINCE)
        return inside and not clash

    checks = {}
    for lo, hi in CANDIDATES:
        checks[f"{lo}-{hi}"] = {
            "free": free_after(lo, hi),
            "width": hi - lo + 1,
            "containing_gap": next(([a, b] for a, b in gaps if a <= lo and hi <= b), None),
        }

    payload = {
        "source_ledger": str(LEDGER.relative_to(ROOT)),
        "consumed_since_ledger": [{"start": a, "end": b, "why": w} for a, b, w in CONSUMED_SINCE],
        "candidates": checks,
        "all_free": all(v["free"] for v in checks.values()),
        "note": "read-only; the registration in docs/253 uses these two bands",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in checks.items():
        print(k, "FREE" if v["free"] else "BLOCKED", "gap", v["containing_gap"])
    print("all_free", payload["all_free"])
    return 0 if payload["all_free"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
