"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 781-782."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 11:55，二者不一致，记录备查）",
    "docs_cursor": "782",
    "round_line": "rsi（本轮做轴 A 781–782，下一轮回 RSI 783）",
    "next_axisA": "784 给 comparison 补 seeds 字段并与 seed_rows.seeds 交叉（现在只核块数，种子数仍可虚报）",
    "next_rsi": "783 问「可观测早期状态里有没有决策信息」：拟合带上网格搜阈值 τ（E20 > τ 选 cand），"
                "留出带上与「永远 cand」比；单阈值也拿不到增益 → 780 的 0.134 天花板多半是逐命运气",
    "last_axisA": "docs/781–782（缺账本从告警改为违约；翻闸连带打红 8 条测试）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带两对过门；sparse_short6 跨族过门"
                "（Δ=+0.004621，91/144，符号 p=0.0019，臂序相反）；②决策价值未建立：plain 策略选臂率 "
                "1.000（= 常数），inter 0.807 而 gain 比常数低 0.0043 → decision_undecidable；"
                "③oracle 天花板 0.208333 vs 两策略 0.074，剩 0.134 未解释（783 检验）；"
                "④两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；⑤旧均值运输闸是恒等式（748 §3），"
                "P5 改判 definitional（台账 4/4）；⑥族表覆盖 20/102；⑦IDENTITY 是第 5 道门（四键 + "
                "question 词表 + anchor/blocks 取值 + blocks×seed_rows 交叉 + seed_rows 必填），"
                "历史仍豁免；⑧门只保证声明在册且自洽，不保证为真；⑨760 的单调判据已作废；"
                "⑩registry 的 30 条 entry 没有 anchor 字段；⑪sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑫「均值过门、符号不过门」两次（772 的 62/144、780 的 77/144）；"
                "⑬种子数仍可虚报（784）",
    "last_blocks": "0 命（规则层）；63 个受检文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判的是布尔型的缺账本会不会让门变红）",
    "last_verdict_word": "seed_rows_required",
}

SECTION = """## 本轮（781–782，轴 A）要点

- 778 排在"若仍 0 命中就收紧"，核对后前提成立（63 文件、missing 0），781 写死 Z1–Z5，782 翻闸：
  `missing_seed_rows` **并入 violations**——非祖父文件缺账本，门直接红。
- 实测：语料仍 violations 0 / missing 0 / exit 0（历史豁免）；缺账本的新文件 → violations 1；
  加账本 → 0；门禁 **5 checks 全绿**；契约 **23 例全过**。
- **翻闸的连锁**：测试红了两次，共 8 条，全部因为样例本身没有账本。最后收在一处修——
  `write()` 助手默认注入 `seed_rows`，三条"故意缺账本"的用例显式 `ledger=False`；
  **没有放宽任何断言**，只有一条按新规则翻转（reported-not-failing → is_a_violation）。
- 教训：一个字段从"可选"变"必填"，同时改变被测对象与测试夹具；只补看见的那一半，剩下的
  会在下一个人手里炸开。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（779"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
