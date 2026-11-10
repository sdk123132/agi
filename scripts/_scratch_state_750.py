"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 749-750."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 01:25，二者不一致，记录备查）",
    "docs_cursor": "750",
    "round_line": "rsi（本轮做轴 A 749–750，下一轮回 RSI 752）",
    "next_axisA": "751 族表重做：先核 results/comparison_registry.json 是否覆盖 735 判过不可合并的全部 "
                  "delta（k=102 混样、τ=0.153），覆盖不全先补登记再谈合并",
    "next_rsi": "752 重造运输检验：同带内留一臂反事实（一半拟合、一半反事实），先写死"
                "「plain 与 inter 的差 ≥ 装置 MDE」，否则改造本身也是空转",
    "last_axisA": "docs/749–750（theory_id 前置；P5 改判 definitional）",
    "blocking": "①运输检验是恒等式（偏差逐位等于「拟合带臂差 − 测试带臂差」）→ P5 已在 "
                "configs/theory_ledger_reclass.json 改判 definitional，今后计数 4/4 而不是 5/5；"
                "②745 §2 的归因撤回（D=+0.0011，2/6 带），745 §1 的数保留；③六族 200 命探针早死全 0/200"
                "（95% 上界约 0.015）→ IPW 在锚点 5/10/20 上结构性不可能生效；④新运输检验未建（RSI 752）；"
                "⑤theory_id 闸只管 ≥749，历史 279 份预注册的缺口未统计——覆盖率口径仍以 746 的 3/9 为准，"
                "不得用新规则冒充数字提高",
    "last_blocks": "不适用（规则层，零命）",
    "last_mde": "不适用（零命、无臂间比较；不编一个充数）",
    "last_verdict_word": "theory_id_gate_online + p5_definitional",
}

SECTION = """## 本轮（749–750，轴 A）要点

- 749 先把规则写死（生效 ≥749、判定正则 `^(P[\\w\\-.]+|none)$`、四红三绿、六条验收），再动代码；
  750 逐条兑现，没跳项。
- `scripts/design_check.py` 新增 `THEORY-ID`；`tests/test_design_check.py` **10 例全过**；全量门禁
  **4/4 绿**（未 `--skip-replay`，replay 400/400）。
- 豁免实测：744/745/747/748/749 五份逐个跑，**全 0 issue**；报错信息指向 `docs/750 §2` 模板 v4，
  下一个写预注册的人知道抄哪里。
- **P5 改判 `definitional`**：落在 `configs/theory_ledger_reclass.json`。台账脚本一行没改
  （只增不改、JSON 拒覆盖），下次以新文件名重建时按此登记把 P5 剔出"成立"的计数 → 4/4。
- **覆盖率没变：0.33 仍是 0.33。** 规则改的是数字的来源（跑前 vs 知道结局后），不是数字本身；
  不许拿"现在有闸了"当覆盖率提高。
- 本轮教训：改闸前先量基线（279 份预注册里 744/747 各 0 issue，全库 486 条 issue 是历史存量，
  不归本轮）；把"生效序号"写进代码，否则历史文档会被一次性打红。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（747"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
