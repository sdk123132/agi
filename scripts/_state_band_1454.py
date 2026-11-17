"""One-shot: register docs/1454 (three-arm pre-registration) and its two bands.

Updates docs_cursor to 1454 and appends the newly claimed band windows to
band_cursor.  Bands were triple-checked (ledger + results filenames + results
file contents); the first candidates 2270000/2280000/2290000 were OCCUPIED in
file contents and were discarded.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

CURSOR_ADD = (
    "docs_cursor: 1454（**本轮追加：1454 = E-H7-2 三臂执行预注册（尚未跑三臂）**。"
    "**两侧前置已齐**：端点可测（1450 W2，非平凡 IN 821/误认证 0）＋世界可变（1453 V1，"
    "120/120 资源边界随 r_i）。**带号已三查登记：带1 2301000-2301999、带2 2302000-2302999**"
    "（三查＝带账＋results 文件名 1586 个＋results 内容 1352 文件/41300 token；"
    "**首批候选 2270000/2280000/2290000 三窗口均被 causal_scm_ladder3_* 等内容占用已弃用**）。"
    "**三臂**：A=r-pinned（flag 关）／B=r-free+括号含张开机制（1442 S2）／"
    "C=r-free 无括号**同宽固定窄区间**（以 1.0 为心宽 1.4663，1439 口径，非宽先验）；"
    "每带每臂 80 命共 240 命/带、两带 480 命；seed 段 A base+0..79／B base+100..179／C base+200..279。"
    "**主端点＝非平凡 IN 误认证率**（1450 判据），**分母门：每臂每带非平凡 IN 必须>0，"
    "否则判 R4，不得用 0/0 当零误认证**。**判词树 R5→R4→R3→R6→R1→R2**，"
    "**R3 不健全优先报**、**R6 方向分裂优先于 R1/R2**（1439 教训），R2 负结果分支预留。"
    "显著性＝命级配对 bootstrap CI 10000 次 seed 20261115，**CI 下界>0 且两独立带同向**。"
    "次端点全报：平凡自认证单列、MISS 及误判、括号失效代价、宽度中位、alive 仅参考、"
    "**按 r_i 相对 1.0 符号分层**。六变异可达。workers<=16 正常优先级、确定性归约、零漂移。"
    "**本轮未跑三臂**。前班游标 1453 摘要保留如下："
)

BAND_ADD = (
    " + **2301000–2301999（1454 E-H7-2 三臂主带，A/B/C 各 80 命）"
    " + 2302000–2302999（1454 独立复现带，同结构）**"
    "（三查：带账＋results 文件名＋results 内容均空闲；"
    "候选 2270000/2280000/2290000 因内容占用已弃用）"
)

LOG_ENTRY = """

### 追加：docs/1454 三臂执行预注册 + 带号登记（本轮未跑三臂）

**两侧前置已齐** ⇒ 落盘 E-H7-2 三臂执行预注册，**但本轮不跑**（门禁在跑，且三臂须独立轮次）。

**带号三查**（带账 + results 文件名 1586 个 + results 内容 1352 文件/41300 token）：
- **首批候选 2270000 / 2280000 / 2290000 全部被内容占用**（`causal_scm_ladder3_*` 等）⇒ **弃用**
- **选定：带1 2301000–2301999、带2 2302000–2302999**（均空闲，已登记 band_cursor）

**三臂**：A=r-pinned（flag 关）／B=r-free+括号含张开机制／C=r-free **同宽固定窄区间**
（以 1.0 为心宽 1.4663，1439 口径，**不是宽先验**）。每带 240 命，两带 480 命。

**主端点＝非平凡 IN 误认证率**；**分母门**：每臂每带非平凡 IN 必须 > 0，否则 R4，
**不得用 0/0 当零误认证**。
**判词序 R5→R4→R3→R6→R1→R2**：**R3 优先报**、**R6 方向分裂优先于 R1/R2**、R2 负结果预留。
显著性＝命级配对 bootstrap（10000 次，seed 20261115），**CI 下界>0 且两带同向**。
"""


def main():
    text = STATE.read_text(encoding="utf-8")
    lines = text.split("\n")
    i_docs = i_band = None
    for i, ln in enumerate(lines):
        if ln.startswith("docs_cursor:") and i_docs is None:
            i_docs = i
        if ln.startswith("band_cursor:") and i_band is None:
            i_band = i
    if i_docs is None or i_band is None:
        print("LINES_NOT_FOUND", i_docs, i_band)
        return 1
    old = lines[i_docs]
    lines[i_docs] = CURSOR_ADD + old[len("docs_cursor: "):]
    lines[i_band] = lines[i_band].rstrip() + BAND_ADD
    STATE.write_text("\n".join(lines), encoding="utf-8")
    print("docs_cursor -> 1454 at line", i_docs + 1)
    print("band_cursor appended at line", i_band + 1)
    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())