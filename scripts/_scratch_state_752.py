"""One-off: rewrite the header block of auto-state-agi.md for RSI round 751-752."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 01:40，二者不一致，记录备查）",
    "docs_cursor": "752",
    "round_line": "axisA（本轮做 RSI 751–752，下一轮回轴 A 753）",
    "next_axisA": "753 族表重做：先核 results/comparison_registry.json 是否覆盖 735 判过不可合并的全部 "
                  "delta（k=102 混样、τ=0.153），覆盖不全先补登记再谈合并",
    "next_rsi": "754 折数稳定性：块分 4 折做交叉的 Δ，写死「Δ 同号且 |Δ| ≥ 该折 MDE 的折数 ≥3」才算"
                "方向稳定；异号则交互项无样本外价值成为稳定否证，SCM 线改问带级问题",
    "last_rsi": "docs/751–752（逐命 Brier：统计量活了，方向随拟合半翻，模型输给常数）",
    "blocking": "①旧运输检验是均值恒等式（748 §3），已由逐命 Brier 替代：|Δ|=0.0023 是 MDE 0.000716 的 "
                "3.2 倍、洗牌 p=0.000 → 统计量可被违反；②但两方向异号（−0.0012 / +0.0058，各自过门）"
                "→ 判 undecidable_direction，交互项换到的是方差不是偏差；③两规格 Brier 0.316–0.333 "
                "都输给常数基线 0.2489 → 逐命反事实不如基率，SCM 能预测个体这句话被否；④跨带那条"
                "（描述）仍低于可判门 → 旧运输问题没被顺带解决；⑤751 首跑因我把 12 带臂差当拟合带"
                "臂差而红（0.0508 vs 0.0425），已停跑改正重跑，判据未改；⑥P5 已在 configs 改判 "
                "definitional，台账计数 4/4",
    "last_blocks": "4,608 命（正式，17.9 s）+ 首跑中止存证（同种子，确定性可核）",
    "last_mde": "0.000716（合并）/ 0.000870（方向一）/ 0.001570（方向二），CR1 G=6，t=2.571",
    "last_verdict_word": "undecidable_direction（统计量已可违反；方向随折翻）",
}

SECTION = """## 本轮（751–752，RSI）要点

- 751 先写死：逐命 Brier、同带留块（偶/奇两方向）、块级配对、CR1 聚到带、洗牌 1000 次、
  两方向异号判 `undecidable_direction`；点预测 0 < Δ ≤ 0.010。
- **统计量活了**：合并 Δ = +0.002300 [+0.001584,+0.003015]，MDE 0.000716（3.2 倍），
  洗牌 p = 0.000，167/288 块同号（p=0.0079）。均值那道闸做不到这一点（748）。
- **但方向随拟合半翻**：方向一 −0.001169（plain 省 0.0012）、方向二 +0.005768（inter 省 0.0058），
  两半各自过门 → 按预注册判 **`undecidable_direction`**。交互项换到的是方差不是偏差。
- **模型输给常数**：同一批留出命上，常数基线 Brier **0.2489**，两规格 0.316–0.333。
  逐命反事实连基率都不如 → SCM 能预测个体这句话被否；均值层面它仍等于臂差。
- 首跑装置自检红（我把 12 带臂差当拟合带臂差：0.0508 vs 0.0425），按预注册停跑、改口径重跑，
  判据未动；两次 Δ 相同，首跑存证留在 results/。
- 跨带那条（描述）Δ=+0.001489 < MDE 0.001939 → 低于可判门；旧运输问题没被顺带解决。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（749"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
