"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 842-843."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 22:26，二者不一致，记录备查）",
    "docs_cursor": "843",
    "round_line": "rsi（本轮做轴 A 842–843，下一轮回 RSI 844）",
    "next_axisA": "845 把「符号行」从 design_check 的单条规则升级为独立的告警→门禁两级检查"
                  "（先看本轮之后有无真实漏写），并把 z/τ 的定义差异一并纳入",
    "next_rsi": "844 把「1 条带够不够」变成可判问题：同对带跑 k=1 × 24 块，只报它自己的 MDE，"
                "不写「够用」（τ 在 1 条带下完全不可估）",
    "last_axisA": "docs/842–843（合并引用闸上线：写「合并 delta」必须点名 question_id 且状态为 poolable；"
                  "现 poolable=0，故等于一律禁止）",
    "last_blocks": "0 命（规则轮；契约测试 22 例）",
    "last_mde": "不适用（字符串与登记表状态）",
    "last_verdict_word": "pool_cite_online（C1–C6 全过）",
}

SECTION = """## 本轮（842–843，轴 A）要点

- **合并引用闸上线**：`design_check` 加 `POOL-CITE`——编号 ≥842 的文档出现「合并 delta」类说法时，
  必须点名 `Q*_id`，且该问题在登记表里状态为 `poolable`。**现登记表 `poolable=0`**，
  所以这条闸等于「不许写合并 delta」：不是让人守规矩，是让违规当场可见。
- **两处实现改动都如实记**：① 842/843 是规则自证文档，引用示例字符串会被自己判死 →
  **按编号豁免**（与 820 的 legacy 同型，写在注释里）；② 豁免撞上测试夹具——四条测试原本用
  `842_预注册_x.md` 这类文件名，豁免一生效两条「该拦」立刻红，改成 844 后 **22 例全过**。
  教训：**按编号豁免会与「拿编号当夹具」的测试打架**。
- 门禁 **7 checks 全绿**；`avoidable gaps` 18 份 0 违约；`block vectors` ok 1 / violations 0。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（840"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
