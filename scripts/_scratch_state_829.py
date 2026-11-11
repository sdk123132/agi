"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 828-829."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 20:14，二者不一致，记录备查）",
    "docs_cursor": "829",
    "round_line": "rsi（本轮做轴 A 828–829，下一轮回 RSI 830）",
    "next_axisA": "831 符号表从告警转成「新文档必须带 symbols: 行」（编号 ≥831，只对 g/k/m/τ/σ），"
                  "并给 design_check 加对应契约测试",
    "next_rsi": "830 把「τ 定到 ±0.001 需要几条带」算出来（用 811 的 σ 反解），与 802–803 池化失败、"
                "827 截断偏差对齐——功效线最后一个欠的数",
    "last_axisA": "docs/828–829（记账健康度一页；CITE-UNRECOMPUTABLE 只管新文档；符号表告警已抓到 g）",
    "last_blocks": "0 命（规则轮；健康度汇总三份检查器）",
    "last_mde": "不适用（条数/布尔量/规则是否触发）",
    "last_verdict_word": "accounting_health_online（H1–H7 全过）",
}

SECTION = """## 本轮（828–829，轴 A）要点

- **健康度一页**：`scripts/accounting_health.py` 汇总三份检查器 →
  `avoidable_gaps` 受检 **11** 份 / 违约 0；`block_vectors` **15** 文件 / **36** 条块级摘要 / 0 违约；
  `unrecomputable` **3** 条（787、791、792）。连跑两次 sha 相同（H1）。
- **引用警示落地**：`design_check` 加 `CITE-UNRECOMPUTABLE`——**编号 ≥828** 的文档提到 787/791/792
  且出现 `中位数|分位数|最差块|连续亏损`，就必须写 `不可复算`；历史文档豁免（不追溯，否则几十份一起红）。
  `results/` 被 gitignore，代码里有三条兜底号，避免规则在干净克隆上失效。
- **符号表（告警一轮）**：`configs/symbol_registry.json` + `scripts/symbol_scan.py`，
  扫出 **conflicts = 1**——`g` 在 827 里既是方差比（τ=0→2.0）又是 MDE 比（τ=0→0.7071）。
  **827 的 T4 死因被点名**。"声明定义的文档数 = 0" 是现状（本仓没有这行约定），所以只告警不卡。
- 契约测试：`test_design_check.py` **13 例**、`test_block_vector.py` **8 例**；门禁 **7 checks 全绿**。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    head = []
    for line in lines[start:end + 1]:
        key = line.split(":", 1)[0] if ":" in line else ""
        head.append(f"{key}: {UPDATES[key]}" if key in UPDATES else line)
    new = lines[:start] + head + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（826"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
