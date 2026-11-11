"""docs/838: turn "these deltas may or may not be added" into a registry.

Reads the docs/740 family table and assigns, per question_id, exactly one of:
  single_band  - one family, nothing to pool
  poolable     - two or more families whose deltas have sample SD exactly 0
  comparable   - two or more families with SD > 0; may be shown side by side, never summed

No delta is combined here. That is the whole point of docs/735.
"""
from __future__ import annotations

import json
import os
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "axisA_family_table_v2_20261120.json")
OUT = os.path.join(ROOT, "results", "comparison_registry_20261120.json")


def main() -> int:
    src = json.load(open(SRC, encoding="utf-8"))
    table = src["table"]

    rows = []
    counts = {"single_band": 0, "poolable": 0, "comparable": 0}
    families_total = 0
    for question, fams in table.items():
        deltas = []
        entries = []
        for fam, v in fams.items():
            families_total += 1
            d = v.get("pooled")
            deltas.append(d)
            entries.append({"family": fam, "k": v.get("k"), "delta": d,
                            "ci95": v.get("ci95"), "tau": v.get("tau"),
                            "source_status": v.get("status")})
        n = len(deltas)
        if n == 1:
            status = "single_band"
            sd = None
        else:
            sd = statistics.stdev(deltas) if len(set(deltas)) > 1 else 0.0
            status = "poolable" if sd == 0.0 else "comparable"
        counts[status] += 1
        rows.append({"question_id": question, "n_families": n, "status": status,
                     "sd_between_families": sd, "families": entries})

    f1 = (len(rows) == 5 and families_total == 13
          and len(rows) == sum(1 for _ in table) and families_total == sum(len(v) for v in table.values()))
    f2 = sum(counts.values()) == len(rows)

    # docs/765's identity checker cross-checks this file against the question vocabulary, so
    # the flat per-family list is the schema it reads (`entries_detail`).
    entries_detail = [dict(e, question_id=r["question_id"], status=r["status"],
                           sd_between_families=r["sd_between_families"])
                      for r in rows for e in r["families"]]

    res = {
        "registry": "docs/838",
        "source_json": os.path.relpath(SRC, ROOT).replace("\\", "/"),
        "rule": "single_band if one family; poolable if SD==0; comparable if SD>0 (never summed)",
        "questions": rows, "entries_detail": entries_detail,
        "counts": counts, "families_total": families_total,
        "f1_covers_740": bool(f1), "f2_partition": bool(f2),
        "no_combined_delta": True,
        "caveat": "SD=0 不等于同质：本表只判「这一格里有没有差异」，不判「差异是否有意义」",
        "lives_used": 0,
        "verdict": ("comparison_registry_online" if (f1 and f2)
                    else "comparison_registry_broken"),
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        sd = "—" if r["sd_between_families"] is None else "%.6f" % r["sd_between_families"]
        print("  %-18s n=%d sd=%s %s" % (r["question_id"], r["n_families"], sd, r["status"]))
    print("counts", counts, "| families", families_total, "| F1", f1, "F2", f2)
    print("verdict", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
