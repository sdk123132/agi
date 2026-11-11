"""docs/824: build the list of block-level results whose per-block values were never stored.

Reads the two decision-line JSONs to take `blocks` from them (no hand-copied numbers) and
writes results/unrecomputable_blocks_20261120.json.

The keys deliberately avoid `blocks` / `mean` / `median` so this file is never itself judged
as a block summary by scripts/block_vector_check.py.
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "unrecomputable_blocks_20261120.json")

ENTRIES = [
    ("docs/787", "causal_scm_logistic_20261120.json"),
    ("docs/791", "causal_scm_logistic_confirm_20261120.json"),
    ("docs/792", "causal_scm_logistic_confirm_20261120.json"),
]

LOST = ["中位数", "分位数", "最差块", "连续亏损长度", "块间相关性"]

CITE_RULE = ("引用这些文档的中位数/分位数/最差块/连续亏损时，必须同时写"
             "「不可复算（块级向量未落盘）」，并注明该数只能靠重跑取回，而重跑按 819 的规矩不做")


def main() -> int:
    rows = []
    for doc, name in ENTRIES:
        d = json.load(open(os.path.join(ROOT, "results", name), encoding="utf-8"))
        g = d.get("gain") if isinstance(d.get("gain"), dict) else {}
        rows.append({
            "doc": doc,
            "json": "results/" + name,
            "block_count": g.get("blocks"),
            "missing_field": "block_values",
            "lost": LOST,
            "cite_rule": CITE_RULE,
            "shared_run": doc == "docs/792",
        })
    res = {
        "registry": "docs/824",
        "reason": "820 的块向量契约只对未来生效；这三处早于契约，块向量从未落盘",
        "entries": rows,
        "count": len(rows),
        "lives_to_recover": "需重跑同设计；819 已立规矩：不重跑补旧向量",
        "verdict": "unrecomputable_list_published" if all(r["block_count"] for r in rows)
        else "unrecomputable_list_incomplete",
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows:
        print("  %-9s %-44s block_count=%s" % (r["doc"], r["json"], r["block_count"]))
    print("count", res["count"], "|", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
