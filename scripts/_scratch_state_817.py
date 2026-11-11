"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 816-817."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 18:52，二者不一致，记录备查）",
    "docs_cursor": "817",
    "round_line": "rsi（本轮做轴 A 816–817，下一轮回 RSI 818）",
    "next_axisA": "819 把本轮量出的 8% 词表漏检（C03 假阴性）用到检查器上：给 "
                  "avoidable_gap_check.py 加「命中 2/3 记 warn 不记 violation」或近义词放行——"
                  "口径类改动先出裁定书，不动代码",
    "next_rsi": "818 决策线风险画像：不重跑，读 791 的 JSON，把「期望正、中位块负、符号 p=0.0605」"
                "写成一页可判伪的风险陈述",
    "last_axisA": "docs/816–817（缺口回溯：10/12 话题当年在场；aware=1、mention_only=9、absent=2）",
    "last_blocks": "0 命（纯读 11 份文档）",
    "last_mde": "不适用（布尔量：关键词在不在、旁边有没有缺口标记）",
    "last_verdict_word": "gap_audit_holds（预期 absent≤2、aware≤4 也成立）",
}

SECTION = """## 本轮（816–817，轴 A）要点

- **缺口回溯**：`scripts/gap_audit.py` 按 816 写死的规则（每条声明 3 个事后关键词、3 个全中算提到、
  ±300 字符窗口内有 `缺口|下一步|没做|未做|留到|没测|没跑|欠|应该补|待` 算"写在旁边"）
  扫 748–788 的 **11 份结果文档**。
- **结果**：`aware 1 + mention_only 9 + absent 2 = 12`。**10/12 的话题当年就在纸上**——
  缺口不是"没看见"，是"看见了没写成可判伪的句子"。
- **唯一的 `aware` 是 C07**：772 的标题就写着"跨族没测成"，却直到 804 才被登记成缺口。
  **写下来了，但没转成判据**——这是三种状态里最重的一种。
- **两条 `absent` 里有一条是我自己的词表漏了**：C03 的关键词含 `翻转`，而 752 原文写的是
  "符号就**反过来**"，只中 2/3 被判 absent。规则不改（跑前写死），但**假阴性写在文档里**。
  C12 是真 absent，原因是 **P7 到 793 才存在**，不算"忽略"。
- **顺手量到一个数**：词表漏检率 **1/12 ≈ 8%**——这正是 813 里承认过、这轮第一次量出来的
  检查器弱点（`avoidable_gap_check.py` 也只查字面）。
- 判决词 `gap_audit_holds`；门禁 **6 checks 全绿**（`avoidable gaps` 现在查 5 份、0 违约）；
  V3 可重算：连跑两次 sha256 `361B6368…F300F` 相同。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（814"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
