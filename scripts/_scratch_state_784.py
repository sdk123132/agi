"""One-off: rewrite the header block of auto-state-agi.md for RSI round 783-784."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 12:20，二者不一致，记录备查）",
    "docs_cursor": "784",
    "round_line": "axisA（本轮做 RSI 783–784，下一轮回轴 A 785）",
    "next_axisA": "785 给 comparison 补 seeds 字段并与 seed_rows.seeds 交叉（782 §4 的排期；现在只核块数）",
    "next_rsi": "786 用 E20/M20/C20/spawn 四观测拟合小 logistic 选臂器（拟合带训练、留出带评估），"
                "若仍不赢常数 → 决策层面结案：0.134 天花板不是可观测早期状态提供的，RSI 回到预测层面",
    "last_rsi": "docs/783–784（单阈值有害：相对常数 −0.0816，18/144 块为正，τ=79.5、换臂率 0.49）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带两对过门；sparse_short6 跨族过门"
                "（Δ=+0.004621，91/144，符号 p=0.0019，臂序相反）；②**决策层面两次失败**：780 的 SCM 策略"
                "（plain 退化为常数、inter 略亏 0.0043）与 784 的单阈值（τ=79.5、换臂 49%、相对常数 "
                "−0.0816、18/144）；③oracle 天花板 0.208 vs 可达 ~0.074，剩 0.134 未解释（786 测最后一种"
                "简单形态）；④两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；⑤旧均值运输闸是恒等式"
                "（748 §3），P5 改判 definitional（台账 4/4）；⑥族表覆盖 20/102；⑦IDENTITY 是第 5 道门"
                "（四键 + question 词表 + anchor/blocks 取值 + blocks×seed_rows + seed_rows 必填），历史豁免；"
                "⑧门只保证声明在册且自洽，不保证为真；⑨760 的单调判据已作废；⑩registry 无 anchor 字段；"
                "⑪sparse_mid6@2290 两臂差 ≈1.3%；⑫均值过门、符号不过门两次（772、780）；"
                "⑬种子数可虚报（785）；⑭拟合带上的最优阈值到留出带**反向**——连模型都没有也亏",
    "last_blocks": "4,608 命（sparse_8 2160/2190 那对带）；评估 144 块",
    "last_mde": "0.061526（阈值对常数，CR1 G=6，t=2.571）",
    "last_verdict_word": "threshold_hurts（相对常数 −0.0816，18/144）",
}

SECTION = """## 本轮（783–784，RSI）要点

- 783 用一个**与 SCM 无关**的规则分离两种解释：`E20 > τ` 就选 `cand`，τ 在拟合带上网格挑。
  基线是"永远 `cand`"（780 已证明常数能拿到 +0.0738），不是 `cells`。
- 结果比预期糟：τ = 79.5（40% 分位）、测试带换臂率 **0.490**，相对常数 **−0.081597**
  [−0.143123, −0.020072]，MDE 0.061526，**18/144** 块为正，符号 p=0.0000 → **`threshold_hurts`**。
  点预测（"没比常数强"）**被否证**：是净亏 0.0816。
- 与 780 合起来：SCM 不会选臂、单阈值反向 → 只剩两种解释——信息在更多变量/非线性里，
  或那 0.134 的天花板本来是逐命运气。786 用四变量 logistic 测最后一种简单形态。
- 一次值得记的观察：**拟合带上的最优参数到留出带会反向**，这次连模型都没有，只挑了一个阈值。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（781"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
