"""docs/267: aggregate W from the existing replay rows (no new lives, no rerun).

W == P(final_best_name in the wander class), counted per arm per segment, exact.

output: results/bandit_W_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "bandit_replay_mainline_20261107.json"
OUT = ROOT / "results" / "bandit_W_20261107.json"

WANDER = "wander"


def count(seg: dict) -> dict:
    out = {}
    for arm, row in seg.items():
        if not isinstance(row, dict):
            continue
        n = row.get("n_seeds") or row.get("seeds") or None
        names = row.get("final_best_names") or row.get("final_best_name")
        if isinstance(names, str):
            names = [names]
        if names is None:
            out[arm] = {"wander": None, "n": n, "note": "no final_best list in row"}
            continue
        w = sum(1 for x in names if str(x).startswith(WANDER))
        out[arm] = {"wander": w, "n": len(names),
                    "rate": (w / len(names)) if names else None}
    return out


def main() -> int:
    doc = json.loads(SRC.read_text(encoding="utf-8"))
    payload = {"source": str(SRC.relative_to(ROOT)), "W_definition":
               "P(final_best_name startswith 'wander')", "segments": {}}
    for seg_name in ("q1_T80", "q2_4arm"):
        seg = doc.get(seg_name)
        if isinstance(seg, dict):
            payload["segments"][seg_name] = count(seg)
    # q1/q2 rows may only carry aggregates; record what keys exist for honesty
    payload["row_keys"] = {k: sorted((doc.get(k) or {}).get(next(iter(doc.get(k) or {}), ""),
                                                              {}).keys())
                           if isinstance(doc.get(k), dict) else None
                           for k in ("q1_T80", "q2_4arm")}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for seg, arms in payload["segments"].items():
        print("==", seg)
        for arm, v in list(arms.items())[:12]:
            print(f"   {arm:26s} {v}")
    print("row_keys", payload["row_keys"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
