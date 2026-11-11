"""Generate docs/INDEX.md: a grouped index of all docs/*.md files.

Usage:
    .venv/Scripts/python.exe scripts/gen_docs_index.py

Groups numbered docs by century block, then adds keyword cross-sections
(axisA, RSI, L2/L3, body-measurement, corrections/retractions, gates).
Titles are taken from the filename stem (filenames are the stable reference
used across docs, e.g. "docs/125"). Regenerate after any batch of new docs.
"""
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(DOCS, "INDEX.md")

DOC_RE = re.compile(r"^(\d+)_(.+)\.md$")

# keyword cross-sections: (section title, substring to match in filename)
SECTIONS = [
    ("owner 决定与项目纪律", ["owner_", "纪律", "审核回应", "路线整合"]),
    ("轴A（selector / AL50 线）", ["轴A", "轴a"]),
    ("RSI（自迭代线）", ["RSI", "rsi", "自迭代"]),
    ("L2 / 迁移 / 测身体", ["L2", "θ", "迁移", "半径", "步长", "自测", "身体"]),
    ("L3 / 生成性 / 判据", ["L3", "生成", "判据", "自我预演", "三进制"]),
    ("H1 / 阶段1 超越线", ["H1", "h1", "超越", "阶段1"]),
    ("更正 / 撤回 / 审计", ["更正", "撤回", "审计", "教训", "复核"]),
    ("门禁 / 基础设施 / 台账", ["门禁", "基础设施", "台账", "契约", "闸"]),
]

BLOCK_LABELS = {
    0: "0xx 奠基：宪章、基线、阶段0/1、H1 超越线",
    100: "1xx 转向与纪律：探索日志、判据、L2/L3、测身体",
    200: "2xx θ迁移闭环与 uv 系列判决",
    300: "3xx 前沿通道与判据块",
    400: "4xx 判决词单源、sparse 系列、基础设施",
    500: "500-5xx sparse_short 与机制复现",
    600: "6xx L2B 规则迁移、RSI 起步、轴A 起步",
    700: "7xx 轴A 推进与 RSI 筛族",
    800: "8xx 当前前沿：轴A 门禁、RSI 功效与探针",
}


def main():
    numbered = []  # (num, stem)
    unnumbered = []
    for fn in sorted(os.listdir(DOCS)):
        if not fn.endswith(".md") or fn == "INDEX.md":
            continue
        m = DOC_RE.match(fn)
        if m:
            numbered.append((int(m.group(1)), fn[:-3]))
        else:
            unnumbered.append(fn[:-3])
    numbered.sort()

    lines = []
    lines.append("# docs 索引")
    lines.append("")
    lines.append(f"> 自动生成：scripts/gen_docs_index.py，{date.today().isoformat()}，"
                 f"共 {len(numbered)} 篇编号文档 + {len(unnumbered)} 篇非编号文件。")
    lines.append("> 新增一批文档后重跑该脚本即可刷新本索引。")
    lines.append("> 编号即引用：`docs/125` 指 `docs/125_*.md`。")
    lines.append("")

    # by century block
    lines.append("## 按编号段")
    lines.append("")
    cur_block = None
    for num, stem in numbered:
        block = (num // 100) * 100
        if block != cur_block:
            cur_block = block
            label = BLOCK_LABELS.get(block, f"{block}xx")
            lines.append(f"### {label}")
            lines.append("")
        lines.append(f"- `{stem.split('_', 1)[0]}` {stem.split('_', 1)[1]}")
    lines.append("")

    # keyword cross-sections
    lines.append("## 按主题横切")
    lines.append("")
    for title, kws in SECTIONS:
        hits = [stem for _, stem in numbered
                if any(kw in stem for kw in kws)]
        if not hits:
            continue
        lines.append(f"### {title}（{len(hits)} 篇）")
        lines.append("")
        for stem in hits:
            num, rest = stem.split("_", 1)
            lines.append(f"- `{num}` {rest}")
        lines.append("")

    # unnumbered
    lines.append("## 非编号文件")
    lines.append("")
    for stem in unnumbered:
        lines.append(f"- {stem}")
    lines.append("")

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"wrote {OUT}: {len(numbered)} numbered, {len(unnumbered)} unnumbered")


if __name__ == "__main__":
    sys.exit(main())
