"""One-off: rewrite the header block of auto-state-agi.md for RSI round 822-823."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 19:26，二者不一致，记录备查）",
    "docs_cursor": "823",
    "round_line": "axisA（本轮做 RSI 822–823，下一轮回轴 A 824）",
    "next_axisA": "824 把块向量契约扩到「只报中位数/分位数」的结果（判定式加 median 分支），"
                  "并给 787/791/792 写一份「不可复算清单」进 results/，供引用时自动带警示",
    "next_rsi": "825 用 811 的 576 块 digest 做分窗口 τ 的自举（不重跑），看 W2/W4 的 g 与上限"
                "在 τ 区间内怎么动——第一次「用 digest 做推断」而非记账",
    "last_rsi": "docs/822–823（块数边际价值：τ=0 窗口块数≡条带，τ>0 窗口有上限 0.583/0.713）",
    "last_blocks": "0 命（解析轮，只读 811 的 σ/τ）",
    "last_mde": "模型算的 MDE(m=24)：W1 0.001990 / W2 0.004954 / W3 0.002519 / W4 0.001946",
    "last_verdict_word": "seed_value_analytic（E1–E6 全过；W4 的翻倍比被否证）",
}

SECTION = """## 本轮（822–823，RSI）要点

- **块数边际价值**：`scripts/seed_exchange.py` 纯解析，读 811 的 σ/τ，算
  `MDE(k,m)=Z·sqrt(τ²/k+σ²/(k·m))` 在 m=24/48/96/192/∞ 上的曲线。
- **结论**：**τ=0 的 W1/W3 里，翻倍块数与翻倍条带完全等价**（比值 0.707107，等价倍率 g=2.0000）；
  **τ>0 的 W2/W4 里块数是次等钱**：翻倍只买到 g=1.4925 / 1.3265，而且有**上限**——
  m→∞ 只能降到现在的 0.583 / 0.713，再往下**只有加条带**（只有 k 能除 τ²）。
- **这就是 801 地板之争的数值内容**：地板 = τ²/k。
- **预期被否证一半**：我按"τ 绝对值"排，预计 W2 最差、W4 约 0.71–0.75；
  实测 **W4 = 0.8682 比 W2 = 0.8185 更差**。正确的量是 **τ 相对 σ/√m 的份额**
  （W4 只有 0.492，W2 有 0.660），不是 τ 的绝对值。
- 自陈：全部是**模型算的**不是实测；τ 点估计不可靠（803 区间宽 **0.003027**，W1/W3 的 τ=0 是渐近值）；
  **块间相关性仍未解决**（819 的缺口还在，模型里隐含"块间独立"，若正相关则 g 被高估）。
- 判决词 `seed_value_analytic`；门禁 **7 checks 全绿**（avoidable gaps 查 8 份、0 违约）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（820"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
