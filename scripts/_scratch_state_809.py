"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 808-809."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 17:50，二者不一致，记录备查）",
    "docs_cursor": "809",
    "round_line": "rsi（本轮做轴 A 808–809，下一轮回 RSI 810）",
    "next_axisA": "811 若 809 之后仍零违约，把 avoidable_gap_check.py --strict 接进 run_all_gates.py（第 6 项），"
                  "并加一条：引用的 Cxx 必须在正文里至少出现一次对应关键词（防仪式性填空）",
    "next_rsi": "810 分窗口的功效表：四个窗口各算自己的 σ（不该共用一个），给出「在每个窗口内把 0.004 "
                "分辨出来要几条带」——比池化诚实，也直接能定下一步实验规模",
    "last_axisA": "docs/808–809（到期检查上线：C01–C12 编号 + 新预注册必写 gaps_considered；首跑 0 违约）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `z·τ` 地板与自身公式矛盾（801）；803/807 已量化"
                "（同一批数：3 条带 vs 不可达）；②τ 不能跨窗口池化（807：池化 0.003203、CI 宽 0.003027，"
                "窗口内 τ 中位数 0）；③**到期检查只到「说明」**：写 `C02` 而正文没预测，检查器看不出；"
                "且它不在门禁链里（两轮后再收紧）；④声明表已往前（12 行、可判伪仍 0/12）；"
                "⑤预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；⑥决策层面已结案（791）；"
                "⑦P7 判 holds_threshold_only；⑧W1 的复现是代数恒等；⑨台账语义已分开（failed 只查 P1–P4）；"
                "⑩均值运输闸是恒等式（748 §3）；⑪族表覆盖 20/102；⑫IDENTITY 门含四键 + question 词表 + "
                "anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑬760 单调判据作废；"
                "⑭registry 无 anchor 字段；⑮sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑯均值过门、符号不过门四次（772/780/788/792）；⑰拟合带最优到留出带会反向（784）",
    "last_blocks": "0 命（规则轮）；12 条声明编号、1 份受检预注册、3 条契约测试",
    "last_mde": "不适用（零命；判的是缺行/坏 id 拦不拦得住）",
    "last_verdict_word": "avoidable_gap_warn_online",
}

SECTION = """## 本轮（808–809，轴 A）要点

- 805 的清单需要一条「到期」机制，否则下一个人可以不看它。808 写死 K1–K6，809 落地：
  - 给声明表 12 行分配稳定编号 **C01–C12**（`C01`=748 的 P5、`C12`=P7，中间十条 empirical）；
  - 新规则：文件名含「预注册」且编号 **≥808** 的文档必须写 `gaps_considered: Cxx,…` 或 `none`；
  - 检查器 `avoidable_gap_check.py` 默认 **`--warn`（exit 0）**，`--strict` 才拦。
- 首跑：受检 1 份（808 自身），**violations 0**，exit 0；契约测试 3 例全过（缺行/坏 id/合法）。
- 自指是诚实的：808 自己写 `gaps_considered: none`，因为它处理规则本身，不是某条旧缺口。
- 边界：只强制「说明」，不强制「处理」；两轮后再考虑接进 `run_all_gates.py` 并加关键词校验。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（806"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
