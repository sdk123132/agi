"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 820-821."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 19:15，二者不一致，记录备查）",
    "docs_cursor": "821",
    "round_line": "rsi（本轮做轴 A 820–821，下一轮回 RSI 822）",
    "next_axisA": "823 把块向量契约扩到「只报中位数/分位数」的结果：判定式加 median 分支，"
                  "并给 787/791/792 写一份「不可复算清单」进 results/，供以后引用时自动带警示",
    "next_rsi": "822 种子数交叉（785 的尾巴）：先用 791 的形状估块间相关性，再决定种子扩容值不值；"
                "新结果按 820 契约首次落 block_values",
    "last_axisA": "docs/820–821（块向量契约进第 7 道门：36 处块级均值、0 处可复算；15 份 legacy 冻结不改）",
    "last_blocks": "0 命（规则轮；扫 15 份结果 JSON 的 36 个块级摘要）",
    "last_mde": "不适用（布尔量与数组长度）",
    "last_verdict_word": "block_vector_contract_online（B1–B6 全过，契约测试 5 例）",
}

SECTION = """## 本轮（820–821，轴 A）要点

- **块向量契约上线**：`scripts/block_vector_check.py` —— 凡报告「块级配对均值 + blocks」的结果 JSON，
  必须存 `block_values`（长度 == `blocks`），否则 exit 1；接成 `run_all_gates.py` 的**第 7 项**
  （**ALL GATES GREEN (7 checks)**）。契约测试 5 例（缺向量红 / 正确放行 / 长度不符红 / legacy 单列 / 嵌套路径）。
- **一次扫清旧账的全貌**：15 份文件里共 **36 处**块级摘要，**0 处**带向量。
  819 只发现 791 一处，扫完才知道这是通例（brier 5 个方向、fold 4 折、fitladder 3 级、threshold 2 对照、
  policy head_to_head 全都没有）。**36/36 不可复算**。
- **口径**：只对**本轮之后**的新结果生效；15 份 legacy **冻结不改**（append-only），B6 已核
  运行前后 sha256 逐字节相同。legacy 在输出里**单独计数**（36 条），不冒充通过。
- **诚实的边界**：判定式要求 `blocks` 为 int 且含 `mean` + 标志键，换个字段名（如 `avg`）或只报中位数
  就看不见；长度对不等于向量对（顺序/错块无从校验）。这两条写进了文档，不是免责声明而是已知缺口。
- 判决词 `block_vector_contract_online`。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（818"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
