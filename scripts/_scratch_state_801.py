"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 801."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 16:05，二者不一致，记录备查）",
    "docs_cursor": "801",
    "round_line": "rsi（本轮做轴 A 801，下一轮回 RSI 802）",
    "next_axisA": "803 声明表：把 P7（holds_threshold_only）挂进 claims_registry，并给 790 的 11 条 "
                  "empirical_only 逐条写明「若要升级为理论证据，缺的是哪一条预测」",
    "next_rsi": "802 τ 的敏感性：用 6 个带均值自举给 τ 区间，把 800 §4 的两套表按 τ 下/上界各算一遍；"
                "不依赖 power.py 的裁定，两种口径（A/B）都能套",
    "last_axisA": "docs/801（裁定书：power.py 的 z·τ 地板与自身公式矛盾；调用方清点、两套裁定 A/B、建议 B；未改代码）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `bands_needed` 用 `z·τ` 当地板，与模块自身公式"
                "`Var=τ²/k+σ²/(km)`（k→∞ 时→0）矛盾；**裁定 A** 保留守卫、把公式改写成「新带预测」口径；"
                "**裁定 B** 保留公式、删守卫并改 `test_heterogeneity_puts_a_floor_on_precision`"
                "（需更正记录）。我建议 **B**，但按红线不动代码与测试，等回复；"
                "②影响面已清点：只有 800 的功效表与那条测试受影响，P1/theory_check/axisA_report_spec "
                "全用 tau=0 不受影响；③预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；"
                "④决策层面已结案（791）；⑤P7 判 holds_threshold_only（0.003731<0.004，擦边 0.00027，"
                "四点单调性 False）；⑥W1 的复现是代数恒等（矩估计代回公式 ≡ Var(带均值)/k）；"
                "⑦台账语义已分开（failed 只查 P1–P4；P5 definitional、P7 threshold-only）；"
                "⑧覆盖率仍 4 条可判伪，748–788 的 11 条 empirical_only；⑨均值运输闸是恒等式（748 §3）；"
                "⑩族表覆盖 20/102；⑪IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds 取值 + "
                "两处账本交叉 + 账本必填；⑫760 单调判据作废；⑬registry 无 anchor 字段；"
                "⑭sparse_mid6@2290 两臂差 ≈1.3%；⑮均值过门、符号不过门四次（772/780/788/792）；"
                "⑯拟合带最优到留出带会反向（784）",
    "last_blocks": "0 命（裁定轮）；调用方 6 处、两组参数数值复现",
    "last_mde": "不适用（零命；判的是矛盾陈述与调用方清点是否完整）",
    "last_verdict_word": "power_contradiction_escalated",
}

SECTION = """## 本轮（801，轴 A）要点

- 800 撞出的矛盾整理成**裁定书**：模块写 `Var=τ²/k+σ²/(km)`（k→∞ 时→0），但 `bands_needed`
  用 `z·τ` 当"地板"——`z·τ` 是**预测一个新带**的半径，不是均值的下界。
- **数值复现（两组参数）**：σ=0.2/τ=0.05 时，目标 0.02 被守卫判"不可能"，按公式只需 **k=41**；
  σ=0.006373/τ=0.001321 时，目标 0.002 被拒，按公式 **k=6**。
- **调用方清点**：只有 **800 的功效表**与 **`test_heterogeneity_puts_a_floor_on_precision`** 受影响；
  `theory_ledger`（P1）、`theory_check`、`axisA_report_spec`、`power_check` 全用 `tau=0` 或自带实现，不受影响。
- 两种裁定：**A** 保留守卫、改公式措辞；**B** 保留公式、删守卫并改那条测试。**建议 B**，
  但按红线**不动 `src/` 与 `tests/`**（本轮两处 `git status` 干净）。
- 这是本仓第一次把"口径问题"完整交出去：矛盾、数值、影响面、两个方案、建议，一次写清。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（799"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
