"""docs/323: which stored judgments can be re-derived under criteria v2?

For every result JSON that looks like a judgment, report:
  - what endpoints it stores (E1/E2/E3),
  - whether seed-level rows exist (F97 schema),
  - whether the v2 verdict can be recomputed without new lives,
  - if yes, the v2 verdict next to the stored one.

output: results/criteria_v2_audit_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_ONE = 1.894579

CANDIDATES = [
    ("docs/195", "l2real_neural_transfer.json"),
    ("docs/309", "l2_mult_wiring_judge_20261108.json"),
    ("docs/313/316", "segment_stats_20261108.json"),
    ("docs/318", "seg_stats_senselong_20261108.json"),
    ("docs/320/321", "anchor_and_resolution_20261108.json"),
]


def load(name):
    p = R / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def one_sided_ci(v):
    v = np.asarray(v, float)
    m, sd = float(v.mean()), float(v.std(ddof=1))
    half = T_ONE * sd / math.sqrt(len(v))
    return [m - half, m + half], m, sd


def main() -> int:
    out_path = R / "criteria_v2_audit_20261108.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    rows = []
    for doc, name in CANDIDATES:
        d = load(name)
        if d is None:
            rows.append({"doc": doc, "file": name, "status": "missing"})
            continue
        has_seed_rows = bool(d.get("seed_rows"))
        rec = {"doc": doc, "file": name, "has_seed_rows": has_seed_rows}
        if name == "segment_stats_20261108.json":
            seg = d.get("segments") or []
            e1 = [s["E1_pp"] for s in seg]
            e2 = [s["E2"] for s in seg]
            ci1, m1, sd1 = one_sided_ci(e1)
            ci2, m2, sd2 = one_sided_ci(e2)
            rec.update({"segments": len(seg),
                        "E1": {"mean": m1, "sd": sd1, "one_sided_ci": ci1},
                        "E2": {"mean": m2, "sd": sd2, "one_sided_ci": ci2},
                        "v2_E2_main": bool(m2 >= 1.0 and ci2[0] > 0),
                        "v2_E1_report_only": True,
                        "stored_verdict": d.get("verdict")})
            rec["status"] = "recomputed"
        elif name == "seg_stats_senselong_20261108.json":
            seg = d.get("segments") or []
            e1 = [s["E1_pp"] for s in seg]
            e2 = [s["E2"] for s in seg]
            ci1, m1, sd1 = one_sided_ci(e1)
            ci2, m2, sd2 = one_sided_ci(e2)
            rec.update({"segments": len(seg),
                        "E1": {"mean": m1, "sd": sd1, "one_sided_ci": ci1},
                        "E2": {"mean": m2, "sd": sd2, "one_sided_ci": ci2},
                        "v2_E2_main": bool(m2 >= 1.0 and ci2[0] > 0),
                        "stored_verdict": d.get("verdict")})
            rec["status"] = "recomputed"
        elif name == "l2_mult_wiring_judge_20261108.json":
            cells = d.get("cells") or {}
            e1 = [c["E1_pp"] for c in cells.values()]
            e2 = [c["E2"]["delta"] for c in cells.values()]
            ci2, m2, sd2 = one_sided_ci(e2)
            rec.update({"cells": len(cells),
                        "E1_all_negative": all(x < 0 for x in e1),
                        "E1_positive_cells": sum(1 for x in e1 if x >= 0),
                        "E2_mean": m2, "E2_one_sided_ci": ci2,
                        "stored_verdict": d.get("verdict"),
                        "note": "no seed rows: E1 one-sided CI not computable"})
            rec["status"] = "partial (no ledger)"
        elif name == "l2real_neural_transfer.json":
            crit = d.get("criteria") or {}
            e1 = [v["transfer_minus_scratch_pp"] for v in (crit.get("E1") or {}).values()]
            rec.update({"cells": len(e1), "E1_values": e1,
                        "stored_verdict": d.get("verdict"),
                        "note": "aggregates only: no seed rows, no per-seed CIs"})
            rec["status"] = "insufficient ledger"
        else:
            rec.update({"status": "inspect-manually"})
        rows.append(rec)

    summary = {
        "judgments": len(rows),
        "recomputed": sum(1 for r in rows if r["status"] == "recomputed"),
        "partial": sum(1 for r in rows if r["status"].startswith("partial")),
        "insufficient": sum(1 for r in rows if r["status"] == "insufficient ledger"),
    }
    out = {"registry": "docs/323", "t_one_sided": T_ONE, "rows": rows, "summary": summary}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for r in rows:
        print(r["doc"], r["file"], r["status"],
              "" if "E1" not in r else "E1 %s E2 %s" % (
                  [round(x, 2) for x in r["E1"]["one_sided_ci"]],
                  [round(x, 3) for x in r["E2"]["one_sided_ci"]]))
    print("summary", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
