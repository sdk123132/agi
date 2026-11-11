"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 797-798."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 15:10，二者不一致，记录备查）",
    "docs_cursor": "798",
    "round_line": "rsi（本轮做轴 A 797–798，下一轮回 RSI 799）",
    "next_axisA": "800 声明表：把 P7（holds_threshold_only）挂进 claims_registry，并给 790 的 11 条 "
                  "empirical_only 逐条写明「若要升级为理论证据，缺的是哪一条预测」",
    "next_rsi": "799 预测层面收尾：用 theory/power.py 把 764/768/776 的 Brier 增益折成功效表"
                "（做出 0.004 的分辨力需要多少条带/多少命），不跑新命",
    "last_axisA": "docs/797–798（台账重建：4 条可判伪全过、P5 definitional、P7 threshold-only；旧账字节未动）",
    "blocking": "①预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；②决策层面已结案"
                "（791 一次性条款）；③P7 判 `holds_threshold_only`（Δ=+0.003731<0.004，擦边 0.00027；"
                "四点单调性 False、1 处倒挂）→ 数对因错，不得引作机制证据；④**台账语义已分开**："
                "`failed` 只查 P1–P4 的漂移，P5 记 definitional、P7 记 threshold_only，都不进「成立」计数；"
                "新账 `theory_ledger_20261120_c.json`，旧账 sha256 62652D5E… 未变；⑤覆盖率仍只有 4 条可判伪，"
                "748–788 的 11 条仍 empirical_only；⑥均值运输闸是恒等式（748 §3）；⑦族表覆盖 20/102；"
                "⑧IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；"
                "⑨门只保证声明在册且自洽；⑩760 单调判据作废；⑪registry 无 anchor 字段；"
                "⑫sparse_mid6@2290 两臂差 ≈1.3%；⑬均值过门、符号不过门四次（772/780/788/792）；"
                "⑭拟合带最优到留出带会反向（784）；⑮轴 A 账本全为 list 形；"
                "⑯`theory_ledger.py` 新增 `--out`，默认行为不变（旧路径仍拒覆盖）",
    "last_blocks": "0 命（台账维护）；6 条台账条目（P1–P5 + P7）",
    "last_mde": "不适用（零命；判的是新旧文件各就各位、计数是否正确）",
    "last_verdict_word": "ledger_rebuilt_with_p7（4 可判伪全过 / P5 definitional / P7 threshold-only）",
}

SECTION = """## 本轮（797–798，轴 A）要点

- 三件事同时到期：P5 该落 `definitional`（748 证明是恒等式）、P7 该入账（796 判 threshold-only）、
  旧 5 条一条都不能改。做法：给 `theory_ledger.py` 加 `--out`，写**新文件**，旧账字节不动。
- 新账 `theory_ledger_20261120_c.json`：P1–P4 `prediction` 全过；**P5 `definitional`**；
  **P7 `holds_threshold_only`**，附 `monotone_in_gap=false`、`inversions=1`。
  计数 `{falsifiable_entries 4, holding 4, definitional 1, threshold_only 1}`，`failed=[]`，exit 0。
- **语义分开**：`failed` 只查会漂移的 P1–P4；P5/P7 各自有位，不进「成立」计数——这条写进台账 `rule`。
- 旧账 sha256（前 16 位 `62652D5E59337C8D`）两次一致：重建没碰历史。
- 自坑：首跑 `_b.json` 时 P7 行漏 `predicted` 字段，JSON 已落盘、打印阶段崩（exit 1）；补字段重跑 `_c`，
  `_b` 留作存证（红线禁删）。
- 覆盖率没被这轮解决：可判伪条目仍 4 条，748–788 的 11 条仍 empirical_only。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（795"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
