"""One-off: rewrite the header block of auto-state-agi.md for RSI round 802-803."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 16:30，二者不一致，记录备查）",
    "docs_cursor": "803",
    "round_line": "axisA（本轮做 RSI 802–803，下一轮回轴 A 804）",
    "next_axisA": "804 声明表：把 P7（holds_threshold_only）挂进 claims_registry，并给 790 的 11 条 "
                  "empirical_only 逐条写明「若要升级为理论证据，缺的是哪一条预测」",
    "next_rsi": "805 把 τ 的估计从 6 条带扩到已有全部 sparse_8 带（760/764/768/795 四组窗口共 24 条带），"
                "用同一套块级数据合并估 τ——不动 power.py、不跑新命，是唯一能真正收窄 τ 区间的办法",
    "last_rsi": "docs/802–803（τ 自举：2.5/50/97.5 分位 = 0 / 0.001091 / 0.002078；所需条数 1–40 条跨量级）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `z·τ` 地板与自身公式矛盾（见 801）。803 让这条更要紧："
                "同一批数，按公式 0.004 需 3 条带，按 API 在 τ 上界处**不可达**；②**τ 在 6 条带上不可辨**："
                "自举下界 0.000000（与 τ=0 不可区分）、中位 0.001091、上界 0.002078 → 800 表里的单点 τ̂ "
                "精度是假的，所需条数跨 1–40 条；③预测层面成立：sparse_8 三对带两对过门、sparse_short6 "
                "跨族过门；④决策层面已结案（791）；⑤P7 判 holds_threshold_only（0.003731<0.004，擦边 0.00027，"
                "四点单调性 False）；⑥W1 的复现是代数恒等（矩估计代回公式 ≡ Var(带均值)/k）；"
                "⑦台账语义已分开（failed 只查 P1–P4；P5 definitional、P7 threshold-only）；"
                "⑧覆盖率仍 4 条可判伪，748–788 的 11 条 empirical_only；⑨均值运输闸是恒等式（748 §3）；"
                "⑩族表覆盖 20/102；⑪IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds 取值 + "
                "两处账本交叉 + 账本必填；⑫760 单调判据作废；⑬registry 无 anchor 字段；"
                "⑭sparse_mid6@2290 两臂差 ≈1.3%；⑮均值过门、符号不过门四次（772/780/788/792）；"
                "⑯拟合带最优到留出带会反向（784）",
    "last_blocks": "4,608 命（同种子复核 2710–2765k）；144 块单元；自举 B=2000",
    "last_mde": "0.001946（k=6, m=24, z=2.571）；所需条数随 τ 分位在 1–40 之间",
    "last_verdict_word": "tau_sensitivity_reported（τ 区间跨 0–0.0021，预测的下界被否证）",
}

SECTION = """## 本轮（802–803，RSI）要点

- 800 把 τ̂=0.001321 当唯一真值用；802 补误差棒：同种子复核（Δ 逐位 +0.003731）、逐块分解、
  对 6 个带均值自举 B=2000。
- **τ 的 2.5/50/97.5 分位 = 0.000000 / 0.001091 / 0.002078**，`z·τ_hi = 0.005342`。
  → **6 条带定不住 τ**：数据与"τ=0"不可区分（自举下界为 0 是 6 点估方差的构造性结果，
  应读作"分不开"，不是"τ 真是 0"）。
- **所需条数跨量级**：目标 0.001 在 τ=0 时要 12 条、τ_hi 时要 40 条；目标 0.004 要 1–3 条。
  800 的表是"区间"，不是"答案"。
- **801 的 A/B 之争变成实质差别**：同一批数，按公式 0.004 需 3 条带；按 API 在 τ_hi 处**不可达**。
- 门禁 **5 checks 全绿**（未跳 replay）；契约测试未受影响。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（801"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
