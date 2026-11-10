"""One-off: rewrite the header block of auto-state-agi.md for RSI round 747-748.

Only the named header keys are touched; the two long band lists are copied verbatim so a
mis-encoded rewrite cannot corrupt them (the 740-line lesson).
"""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 01:13，二者不一致，记录备查）",
    "docs_cursor": "748",
    "band_cursor": "轴A 746 未跑新带（机制审计）；RSI 探针用掉 2150000–2152399；下一空窗 2160000 起",
    "running": "无",
    "round_line": "axisA（本轮做 RSI 747–748，下一轮回轴 A 749）",
    "next_axisA": "749 把 theory_id 写进预注册模板并让 design_check 缺该行即 FAIL；同时处理 P5 改判 "
                  "definitional（台账只增不改，改判另开登记）",
    "next_rsi": "749 重造运输检验：同带内留一臂反事实（一半拟合、一半反事实），先写死"
                "「plain 与 inter 的差 ≥ 装置 MDE」，否则改造本身也是空转",
    "running_axisA": "无",
    "running_rsi": "无",
    "resources": "**AC922 不得调用**（owner 明示：其它任务占用）。只在本机跑，workers ≤6（本轮用 6）。",
    "last_axisA": "docs/746（理论覆盖 3/9）",
    "last_rsi": "docs/747–748（消融：归因不成立；运输检验=带差）",
    "blocking": "①**运输检验是恒等式**：偏差逐位等于「拟合带臂差 − 测试带臂差」（plain 在两对带上都逐位相同）"
                "→ P5 应改判 `definitional`，台账 5 条里 1 条无判伪机会；②**745 §2 的归因撤回**"
                "（D=+0.0011，2/6 带），745 §1 的数保留；③**六族 200 命探针早死全 0/200**（95% 上界约 0.015）"
                "→ IPW 在锚点 5/10/20 上结构性不可能生效，要测加权必须把锚点前移；④新运输检验未建",
    "last_blocks": "4,608 命（正式）+ 4,608 命（诊断，logs/ 不入库）",
    "last_mde": "0.0347（plain）/ 0.0365（inter），CR1 G=6，t=2.571",
    "last_verdict_word": "attribution_not_established + ipw_untested_again",
}

SECTION = """## 本轮（747–748，RSI）要点

- 747 预注册四规格消融（`plain`/`inter`/`ipw_only`/`full` 拟合**同一批** 4,608 命，与前两轮同带同种子）。
- **A2 逐位复现 745**（−0.015437 / +0.015182 与存盘同值）→ 装置没坏、745 的数可复现。
- **A3 否证**：D = |miss_plain| − |miss_inter| = **+0.001056（2/6 带）/+0.001311（2/6）**，
  远低于写死的 +0.020 → `attribution_not_established`。交互项系数拟合上了（`Y` 的 `A×S` 0.005282、
  `E20` 的 `A×S` −2.332698），但 ATE 一点不动（四规格全 0.042535）。
- **真发现**：运输偏差 = **拟合带臂差 − 测试带臂差**（745 带：0.042535−0.059028 = −0.016493 = plain T1，
  逐位；739 带：−0.001736−0.047743 = −0.049479 = plain T1，逐位）。**739 的失败与 745 的成功
  都不是模型的功劳或过错，是带选的。**
- 后果：**P5 是恒等式**（两侧同一个量），台账里那一行从来没有判伪机会 → 应改判 `definitional`。
- **A1 失败是预注册的错**：我把 739 那个"带对上的数"当成了"规格的数"。诊断（`scripts/_diag_747_bands.py`）
  证明 `plain` 在 739 自己的带上逐位复现 −0.049479。
- **探针六族 × 200 命，早死全 0/200** → `ipw_untested_again`；744 的去条件化在锚点 5/10/20 上
  结构性不可能生效，要测加权必须前移锚点或缩短 horizon。
- 745 的处理：§1 的数保留，§2 的归因撤回（另开 748，不改 745 原文）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（746"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
