# -*- coding: utf-8 -*-
"""A2 战线：预注册判据 formalization 覆盖缺口核查（只读仓库，输出到 stdout）。

formalized 判定口径（与 scripts/prereg_gate_sweep.py discover() 一致）：
  1) 文档内有显式 `criterion_schema: <repo-relative path>` 行且该文件存在；
  2) configs/prereg_criteria_<number>_*.json 约定命中。
显式声明但文件缺失记 schema_missing。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_RE = re.compile(r"^(\d+)_.*预注册.*\.md$")
SCHEMA_LINE = re.compile(r"^criterion_schema:\s*(\S+)\s*$", re.M)


def main() -> None:
    rows = []
    for path in sorted((ROOT / "docs").glob("*.md")):
        m = DOC_RE.match(path.name)
        if not m:
            continue
        num = int(m.group(1))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            rows.append({"num": num, "doc": path.name, "error": str(exc)})
            continue
        explicit = SCHEMA_LINE.search(text)
        schema = None
        missing = False
        if explicit:
            cand = (ROOT / explicit.group(1)).resolve()
            if cand.exists():
                schema = explicit.group(1).replace("\\", "/")
            else:
                missing = True
        if schema is None and not missing:
            hits = sorted((ROOT / "configs").glob(f"prereg_criteria_{num}_*.json"))
            if hits:
                schema = str(hits[0].relative_to(ROOT)).replace("\\", "/")
        rows.append({"num": num, "doc": path.name,
                     "schema": schema,
                     "schema_missing": missing,
                     "declared": bool(explicit)})

    total = len(rows)
    formal = [r for r in rows if r.get("schema")]
    declared_missing = [r for r in rows if r.get("schema_missing")]
    declared = [r for r in rows if r.get("declared")]
    uncovered = [r["num"] for r in rows if not r.get("schema")]

    out = {
        "total_prereg_docs": total,
        "formalized_n": len(formal),
        "formalized_nums": sorted(r["num"] for r in formal),
        "declared_n": len(declared),
        "schema_missing_n": len(declared_missing),
        "schema_missing_nums": sorted(r["num"] for r in declared_missing),
        "uncovered_n": len(uncovered),
    }
    # D7 线与判据门线的分布
    for lo, hi, tag in [(1300, 1471, "band_1300_1471"), (1500, 1569, "band_1500_1569"),
                        (1472, 1499, "band_1472_1499"), (1570, 9999, "band_1570_plus")]:
        band_rows = [r for r in rows if lo <= r["num"] <= hi]
        nums = [r["num"] for r in band_rows]
        cov = [r["num"] for r in band_rows if r.get("schema")]
        out[tag] = {"n": len(nums), "formalized": sorted(cov),
                    "uncovered_n": len(nums) - len(cov)}

    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    Path(ROOT / "inbox" / "night_20261117" / "_a2_coverage_rows.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
