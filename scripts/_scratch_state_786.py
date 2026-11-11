"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 785-786."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 12:40，二者不一致，记录备查）",
    "docs_cursor": "786",
    "round_line": "rsi（本轮做轴 A 785–786，下一轮回 RSI 787）",
    "next_axisA": "788 SCM 线收口 + 声明表更新：把 748–786 的结论逐条挂 theory_id 或标 empirical_only，"
                  "这次是往前挂，不是事后翻旧账；规则层不再加字段",
    "next_rsi": "787 四变量 logistic 选臂器（E20/M20/C20/spawn，拟合带训练、留出带评估，判据同 784）；"
                "仍不赢常数 → 决策层面结案：0.134 天花板不是可观测早期状态提供的，RSI 回到预测层面",
    "last_axisA": "docs/785–786（种子数对账：语料 46 个账本全为 list 形；44 可推块数、46 可推种子数）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带两对过门；sparse_short6 跨族过门"
                "（Δ=+0.004621，91/144，符号 p=0.0019，臂序相反）；②决策层面两次失败：780 的 SCM 策略"
                "（plain 退化为常数、inter 略亏）与 784 的单阈值（τ=79.5、换臂 49%、相对常数 −0.0816、"
                "18/144）；③oracle 天花板 0.208 vs 可达 ~0.074，剩 0.134 未解释（787 测最后一种简单形态）；"
                "④两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；⑤旧均值运输闸是恒等式（748 §3），"
                "P5 改判 definitional（台账 4/4）；⑥族表覆盖 20/102；⑦IDENTITY 门已含：四键 + question "
                "词表 + anchor/blocks/seeds 取值 + blocks×seed_rows + seeds×seed_rows + 账本必填；"
                "⑧门只保证声明在册且自洽，不保证为真；⑨760 的单调判据已作废；⑩registry 无 anchor 字段；"
                "⑪sparse_mid6@2290 两臂差 ≈1.3%；⑫均值过门、符号不过门两次（772、780）；"
                "⑬拟合带最优到留出带会反向（784，连模型都没有）；⑭轴 A 语料的 seed_rows 全为 list 形"
                "（46/0），dict 分支只对今后新文件有意义；⑮规则层到此为止，788 回到分析",
    "last_blocks": "0 命（规则层）；63 个受检文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判的是布尔型的种子数虚报拦不拦得住）",
    "last_verdict_word": "seeds_cross_checked",
}

SECTION = """## 本轮（785–786，轴 A）要点

- `blocks` 能对账之后，**每块几种子**还是自由值——虚报 `seeds` 等于虚报分辨力。785 写死 S1–S6，
  786 落地 `seed_count`：dict 读 `seeds`、list 数不同 `seed` 值；`seeds` 出现时须与账本一致。
- **先量后写**：轴 A 语料里 46 个带账本的文件**全是 list 形、0 个 dict 形**——这条决定了实现形状。
- 实测：63 文件/447 节点、violations 0、seeds_mismatch 0、exit 0；`seeds=8` 对上 8 个种子放行、
  `seeds=12` 对上 8 个 → 恰 1 条违约；声明 `seeds` 但账本无 `seeds` 键 → 只报 `seeds_unverifiable`。
- 覆盖：`files_with_seed_blocks` **44**、`files_with_seed_counts` **46**（差 2 个是 `block` 字段
  缺失，种子字段齐全）——两个口径继续分开报。契约 **26 例**，门禁 **5 checks 全绿**。
- **规则层到此为止**：762→770→773→781→785 连加五轮闸。788 回到分析（收口 + 声明表），
  不再加字段——否则门禁会变成自我目的。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（783"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
