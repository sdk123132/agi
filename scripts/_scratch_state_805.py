"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 804-805."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 16:55，二者不一致，记录备查）",
    "docs_cursor": "805",
    "round_line": "rsi（本轮做轴 A 804–805，下一轮回 RSI 806）",
    "next_axisA": "807 给声明表加「到期检查」：下次预注册若某条缺口本可以事前写却仍空着，门禁记 "
                  "`avoidable_gap`（先告警，照 749 的节奏）",
    "next_rsi": "806 把 τ 从 6 条带扩到已有全部 sparse_8 带（760/764/768/795 四组窗口共 24 条带），"
                "同一套块级数据合并估 τ——不动 power.py、不跑新命，唯一能真正收窄 τ 的办法",
    "last_axisA": "docs/804–805（声明表往前版：12 行、by_id 2/12、可判伪仍 0/12、10 条各写明缺口）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `z·τ` 地板与自身公式矛盾（801）；803 已量化代价"
                "（同一批数：3 条带 vs 不可达）；②τ 在 6 条带上不可辨（803：0 / 0.001091 / 0.002078）；"
                "③**声明表已往前**：12 行（P5 definitional、P7 threshold-only、10 条 empirical 各带 "
                "`missing_prediction`），但**可判伪覆盖仍 0/12**——补缺口是记账不是升级；"
                "④预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；⑤决策层面已结案（791）；"
                "⑥P7 判 holds_threshold_only（擦边 0.00027、四点单调性 False）；⑦W1 的复现是代数恒等；"
                "⑧台账语义已分开（failed 只查 P1–P4）；⑨均值运输闸是恒等式（748 §3）；⑩族表覆盖 20/102；"
                "⑪IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；"
                "⑫760 单调判据作废；⑬registry 无 anchor 字段；⑭sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑮均值过门、符号不过门四次（772/780/788/792）；⑯拟合带最优到留出带会反向（784）",
    "last_blocks": "0 命（声明审计）；12 条声明、10 条缺口",
    "last_mde": "不适用（零命；判的是声明表是否完整、缺口是否含数字）",
    "last_verdict_word": "claims_registry_forward_complete（by_id 2/12、可判伪 0/12）",
}

SECTION = """## 本轮（804–805，轴 A）要点

- 790 的 11 条 + P7 合成**往前版声明表**：12 行、每条 `empirical_only` 补 `missing_prediction`
  （含量与阈值），P7 以 `holds_threshold_only` 入册、不进「成立」计数。
- 三个计数：`by_id = 2/12 = 0.1667`、**`falsifiable = 0/12`**、`empirical_only = 10`。
  **补缺口是记账，不是升级**——时间顺序改不了，覆盖率短期仍是 0。
- 首跑有两条缺口太虚（没数字），被 R2 的「含数字」检查当场判红、exit 1；补成
  「｜Δ｜ ≥ 0.002」与「当时 0.0019」后重跑通过。首跑 JSON 保留，定稿是 `_b.json`。
- 门禁 **5 checks 全绿**（未跳 replay）；契约测试未受影响；`src/`、`tests/` 未动。
- 这张表现在可以直接当"写预注册时该写哪条预测"的清单用。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（802"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
