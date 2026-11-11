"""One-off: rewrite the header block of auto-state-agi.md for RSI round 779-780."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 11:30，二者不一致，记录备查）",
    "docs_cursor": "780",
    "round_line": "axisA（本轮做 RSI 779–780，下一轮回轴 A 781）",
    "next_axisA": "781 把 missing_seed_rows 并入 violations（778 的排期），门开始真正要求执行账本",
    "next_rsi": "782 问「可观测早期状态里有没有决策信息」：拟合带上拟合单阈值规则（如 E20 > τ 选 cand），"
                "留出带上与「永远 cand」比；单阈值也拿不到增益 → 0.134 的天花板多半是逐命运气；"
                "拿到了 → 信息在、模型没抓到",
    "last_rsi": "docs/779–780（决策价值：预测增益换不到决策增益；plain 策略实际是常数）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带两对过门；sparse_short6 跨族过门"
                "（Δ=+0.004621，91/144，符号 p=0.0019，且该族臂序是反的）；②**决策价值未建立**："
                "plain 策略选臂率 1.000（= 永远 cand，gain 0.073785 逐位等于该带臂差），inter 策略选臂率 "
                "0.807 而 gain 0.069444（比常数低 0.0043，不显著）→ 判 decision_undecidable，"
                "均值过门但 77/144 符号不过门；③oracle 天花板 0.208333，两策略只吃到 0.074，剩 0.134 "
                "未解释（可能是逐命运气，782 检验）；④两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；"
                "⑤旧均值运输闸是恒等式（748 §3），P5 改判 definitional（台账 4/4）；⑥族表覆盖 20/102；"
                "⑦IDENTITY 是第 5 道门，历史仍豁免；⑧门只保证声明在册且自洽，不保证为真；"
                "⑨760 的单调判据已作废；⑩registry 的 30 条 entry 没有 anchor 字段；"
                "⑪sparse_mid6@2290 两臂差 ≈1.3%；⑫缺账本只报警，781 收紧；"
                "⑬「均值过门、符号不过门」已出现两次（772 的 62/144、780 的 77/144）→ 重尾是这套装置的性质",
    "last_blocks": "4,608 命（sparse_8 2160/2190 那对带）；决策单元 144 块",
    "last_mde": "0.034169（inter 对基线）/ 0.022518（两策略互比），CR1 G=6，t=2.571",
    "last_verdict_word": "decision_undecidable（均值过门、符号 77/144 不过门）",
}

SECTION = """## 本轮（779–780，RSI）要点

- 779 把问题从"预测更准"推到"选择更好"：用拟合好的 SCM 给每条命选臂，比实测存活。
  装置允许这样做——同一块同种子两臂都跑过，被选中臂的实测是**可观测量**。
- 结果两条，都不是好消息：
  - `plain` 策略选臂率 **1.000**，gain **0.073785** 逐位等于该带对的实测臂差 → 它根本不是策略，是常数。
  - `inter` 策略选臂率 **0.807**，gain **0.069444**，比常数低 **0.0043**（区间跨 0）→
    Brier 上那点优势在决策层换到的是零甚至负数。
- 判 **`decision_undecidable`**：均值 +0.0694 过了 MDE 0.0342、下界 +0.0353，但 **77/144** 块为正、
  符号 p=0.4534——与 772 的 62/144 同形，"少数大块拉均值"。这是这套装置第二次给出这个形状。
- `oracle` 天花板 **0.208333**，两策略只吃到 0.074，剩 **0.134** 未解释。782 用单阈值规则检验
  "这 0.134 里有没有可观测信息"。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（777"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
