"""docs/537: refresh the 535 smoke receipt without overwriting the old one.

Why: results/fitted_value_drift_20261115.json was written at 11:58:50, before the
_gross guard landed (engine mtime 11:59:32), so its smoke_fitted still records the
UnboundLocalError. This re-runs the same three seeds with the current module and
writes a NEW receipt (results are append-only), plus the same 40-life zero-drift
check (weights=None vs the pre-535 backup).

output: results/fitted_value_drift_20261115b.json
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import scripts._scratch_535b_drift as d535                              # noqa: E402


def main() -> int:
    out_path = os.path.join(ROOT, "results", "fitted_value_drift_20261115b.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    w = json.load(open(os.path.join(ROOT, "results", "learned_value_weights_20261115.json"),
                       encoding="utf-8"))["families"]["sparse_short6"]["weights"]
    smoke = []
    for i in range(3):
        seed = 1082500 + i
        try:
            digest, steps = d535.run(d535.new_mod, seed, 1.0, tuple(w))
            smoke.append({"seed": seed, "ok": True, "steps": steps, "digest": digest})
        except Exception as exc:                                       # pragma: no cover
            smoke.append({"seed": seed, "ok": False, "error": str(exc)})

    old = d535.load_backup()
    drift = 0
    drift_rows = []
    for i in range(40):
        seed = 1024000 + i
        a, sa = d535.run(old, seed, 1.0)
        b, sb = d535.run(d535.new_mod, seed, 1.0)
        same = int(a == b)
        drift += 1 - same
        drift_rows.append({"seed": seed, "same": bool(same), "steps_old": sa, "steps_new": sb})

    out = {
        "registry": "docs/537",
        "supersedes_receipt": "results/fitted_value_drift_20261115.json",
        "reason": "old smoke predates the _gross guard (receipt 11:58:50 < engine 11:59:32)",
        "weights_family": "sparse_short6",
        "smoke_fitted": smoke,
        "smoke_ok": sum(s["ok"] for s in smoke),
        "smoke_300": sum(int(s.get("steps", 0) >= 300) for s in smoke if s["ok"]),
        "drift_lives": 40,
        "drift": drift,
        "drift_rows": drift_rows,
    }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("smoke:", [(s["seed"], s["ok"], s.get("steps")) for s in smoke])
    print("smoke_ok=%d smoke_300=%d drift=%d/40" % (out["smoke_ok"], out["smoke_300"], drift))
    return 0


if __name__ == "__main__":
    sys.exit(main())
