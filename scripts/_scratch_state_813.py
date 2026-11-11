"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 812-813."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 18:40，二者不一致，记录备查）",
    "docs_cursor": "813",
    "round_line": "rsi（本轮做轴 A 812–813，下一轮回 RSI 814）",
    "next_axisA": "815 把 Cxx 关键词表反向用一次：扫 748–788 的 11 份结果文档，看哪些缺口当年其实"
                  "提到过（「没意识到」还是「意识到但没写成预测」），纯读不改文件",
    "next_rsi": "814 功效线收口：不跑任何东西，用已落盘的 block_digest（sha 71e0e04165a2d689）写一页"
                "「分辨 0.004 需要多大样本」的最终答案（分窗口 2–10 条带），明确不可外推到跨窗口/跨族",
    "last_axisA": "docs/812–813（到期检查收紧成第 6 道门；首跑抓到 810 漏写，补记后 0 违约）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `z·τ` 地板与自身公式矛盾（801）；803/807/811 已量化；"
                "②σ 跨窗口差三倍（0.0064–0.0188），功效必须分窗口；③效应最大≠好分辨（W2 要 10 条带）；"
                "④**到期检查已是第 6 道门**（`--strict --no-write`），首跑抓到 810 缺行（真阳性），"
                "810 已补 `gaps_considered: none` + 带日期的事后补记注释；⑤关键词只查「提到了」，"
                "不查「真写了预测」；⑥声明表 12 行、可判伪仍 0/12；⑦预测层面成立：sparse_8 三对带两对过门、"
                "sparse_short6 跨族过门；⑧决策层面已结案（791）；⑨P7 判 holds_threshold_only；"
                "⑩W1 的复现是代数恒等；⑪台账语义已分开（failed 只查 P1–P4）；⑫均值运输闸是恒等式"
                "（748 §3）；⑬族表覆盖 20/102；⑭IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds "
                "取值 + 两处账本交叉 + 账本必填；⑮760 单调判据作废；⑯registry 无 anchor 字段；"
                "⑰sparse_mid6@2290 两臂差 ≈1.3%；⑱均值过门、符号不过门四次（772/780/788/792）；"
                "⑲拟合带最优到留出带会反向（784）；⑳576 块 digest 已落盘（功效类分析不再重跑）",
    "last_blocks": "0 命（规则轮）；3 份受检预注册、12 条声明关键词、5 条契约测试",
    "last_mde": "不适用（零命；判的是缺行/坏 id/关键词缺失拦不拦得住）",
    "last_verdict_word": "avoidable_gap_flip_broken（按词表；实为真阳性，810 已补记）",
}

SECTION = """## 本轮（812–813，轴 A）要点

- 把 809 的告警收紧成**第 6 道门**：`avoidable_gap_check.py --strict --no-write` 进 `run_all_gates.py`；
  并加**关键词校验**（12 条声明各配 3 个词，引用 `Cxx` 却全文不提该主题 → `keyword_missing`）。
- **首跑就抓到我自己**：810（上一轮的 RSI 预注册）编号 ≥808 却没有 `gaps_considered` 行 →
  `--strict` exit 1。这是**真阳性**，不是误伤。处置：给 810 补 `gaps_considered: none` + 一条
  **带日期的事后补记注释**（只加元数据，不改结论）；重跑 3 份受检、**0 违约**。
- 门禁现在 **6 checks 全绿**（新增 `avoidable gaps` 一行）；契约测试 5 例。
- V1 按写死判为 FAIL（首跑 exit 1）——判词 `avoidable_gap_flip_broken` 照写，但文档里写明
  原因是"闸抓到了真漏写"，不是闸坏。**不因为结果好看就改词。**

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（810"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
