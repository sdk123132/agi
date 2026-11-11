"""One-off: rewrite the header block of auto-state-agi.md for RSI round 806-807."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 17:25，二者不一致，记录备查）",
    "docs_cursor": "807",
    "round_line": "axisA（本轮做 RSI 806–807，下一轮回轴 A 808）",
    "next_axisA": "808 给声明表加「到期检查」：下次预注册若某条缺口本可以事前写却仍空着，门禁记 "
                  "`avoidable_gap`（先告警，照 749 的节奏）",
    "next_rsi": "809 分窗口的功效表：四个窗口各算自己的 σ（它们不该共用一个），给出「在每个窗口内、"
                "要把 0.004 分辨出来需要几条带」——比池化诚实，也直接可用于下一步实验规模",
    "last_rsi": "docs/806–807（τ 池化失败：0.003203、CI 宽 0.003027 反而更宽；窗口内 τ 三组为 0）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `z·τ` 地板与自身公式矛盾（801）；803/807 已量化"
                "（同一批数：3 条带 vs 不可达）；②**τ 不能跨窗口池化**：24 条带的自举宽 0.003027，比 803 "
                "单窗口的 0.0021 更宽；窗口层 SD 0.003588 ≫ 窗口内 τ 中位数 0.000000；三组窗口内 τ 被截到 0 "
                "→ 异质性在「世界」层，不在「带」层；③这反而支持 P1 的 `tau=0`：单窗口内加带确实有效，"
                "跨窗口要的是窗口随机效应；④声明表已往前（12 行、可判伪仍 0/12）；⑤预测层面成立："
                "sparse_8 三对带两对过门、sparse_short6 跨族过门；⑥决策层面已结案（791）；"
                "⑦P7 判 holds_threshold_only；⑧W1 的复现是代数恒等；⑨台账语义已分开（failed 只查 P1–P4）；"
                "⑩均值运输闸是恒等式（748 §3）；⑪族表覆盖 20/102；⑫IDENTITY 门含四键 + question 词表 + "
                "anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑬760 单调判据作废；"
                "⑭registry 无 anchor 字段；⑮sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑯均值过门、符号不过门四次（772/780/788/792）；⑰拟合带最优到留出带会反向（784）",
    "last_blocks": "18,432 命（四组窗口同种子复核）；24 条带、576 个块值；自举 B=2000",
    "last_mde": "0.001946（k=6, m=24, z=2.571 锚点）；池化后所需条数在 4–165 之间",
    "last_verdict_word": "tau_pooled_reported（池化 τ=0.003203，CI 宽 0.003027 反而更宽；窗口内 τ≈0）",
}

SECTION = """## 本轮（806–807，RSI）要点

- 803 用 6 条带估 τ 太窄不了；806 把已有四组 `sparse_8` 窗口（760/764/768/795，共 24 条测试带）
  全部用上，同种子复核 18,432 命——**四组 Δ 全部逐位复现**。
- 结果与预测相反：**池化 τ = 0.003203，自举 CI [0.001262, 0.004289]，宽度 0.003027**，
  比 803 单窗口的 0.0021 **更宽**。
- 原因写在 T3：**窗口层 SD 0.003588 ≫ 窗口内 τ 中位数 0.000000**；四组窗口内 τ 是
  [0, 0.003979, 0, 0]——三组被截到 0。**异质性在「世界」这一层，不在「带」这一层。**
- 结论：**加窗口 ≠ 加带**。功效公式在多窗口设计里会被误用，它的 τ 必须是"同一窗口内的带间 SD"。
  这反而支持台账 P1 用 `tau=0`：单窗口内加带确实有效；跨窗口要的是**窗口随机效应**。
- 池化 σ 也从 0.006373 涨到 0.012428——把窗口差算进了带内噪声。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（804"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
