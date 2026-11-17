# -*- coding: utf-8 -*-
"""A2 战线：宽口径 formalized 覆盖（含正文 prose 路径引用的 H8 schema）。

宽口径 = 预注册文档中任一信号：
  A) criterion_schema: 行（门禁窄口径）
  B) configs/prereg_criteria_<n>_*.json 约定
  C) 正文引用 H8 schema 产物/文件：路径匹配 h8_schema / prereg_criteria / glm_*_h8_schemas
  D) 正文有「H8 检测器 judge/校验/全 PASS」且附产物路径 results/*h8*
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_RE = re.compile(r"^(\d+)_.*预注册.*\.md$")
SCHEMA_LINE = re.compile(r"^criterion_schema:\s*(\S+)\s*$", re.M)
PROSE_SCHEMA = re.compile(r"[\w/\\.\-]*(?:h8_schema\w*|prereg_criteria\w*)[\w.\-]*\.(?:json|py)", re.I)
H8_MENTION = re.compile(r"H8|判据门|h8")

def main() -> None:
    rows = []
    for path in sorted((ROOT / "docs").glob("*.md")):
        m = DOC_RE.match(path.name)
        if not m:
            continue
        num = int(m.group(1))
        text = path.read_text(encoding="utf-8", errors="replace")
        explicit = SCHEMA_LINE.search(text)
        configs = sorted((ROOT / "configs").glob(f"prereg_criteria_{num}_*.json"))
        prose_hits = sorted(set(p.group(0).replace("\\", "/") for p in PROSE_SCHEMA.finditer(text)))
        h8_mention = bool(H8_MENTION.search(text))
        # 宽口径 formalized：显式行(存在) 或 configs 命中 或 prose 给出 schema 路径
        formal_narrow = bool(explicit and (ROOT / explicit.group(1)).resolve().exists()) or bool(configs)
        formal_wide = formal_narrow or bool(prose_hits)
        rows.append({
            "num": num,
            "formal_narrow": formal_narrow,
            "formal_wide": formal_wide,
            "prose_paths": prose_hits[:6],
            "h8_mention": h8_mention,
            "prose_path_exists": [
                bool((ROOT / p).resolve().exists()) or bool((ROOT / "results" / p).resolve().exists())
                for p in prose_hits[:6]
            ],
        })

    total = len(rows)
    narrow = [r["num"] for r in rows if r["formal_narrow"]]
    wide = [r["num"] for r in rows if r["formal_wide"]]
    wide_mention = [r["num"] for r in rows if r["h8_mention"]]
    out = {
        "total_prereg_docs": total,
        "formal_narrow_n": len(narrow), "formal_narrow_nums": sorted(narrow),
        "formal_wide_n": len(wide), "formal_wide_nums": sorted(wide),
        "h8_mention_n": len(wide_mention),
    }
    for lo, hi, tag in [(1300, 1471, "band_1300_1471"), (1472, 1499, "band_1472_1499"),
                        (1500, 1569, "band_1500_1569"), (1570, 9999, "band_1570_plus")]:
        band = [r for r in rows if lo <= r["num"] <= hi]
        out[tag] = {
            "n": len(band),
            "formal_wide": sorted(r["num"] for r in band if r["formal_wide"]),
            "h8_mention": sorted(r["num"] for r in band if r["h8_mention"]),
        }
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    Path(ROOT / "inbox" / "night_20261117" / "_a2_coverage_wide_rows.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
