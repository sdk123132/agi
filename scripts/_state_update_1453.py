"""One-shot state bookkeeping for docs/1451-1453 (D7 W1 world upgrade round)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

DOCS = (
    "docs_cursor: 1453（**D7 专攻第四轮：1451/1452 预注册＋更正 + 1453 结果——"
    "世界升级 W1 成立，r 不再是常数**）。**判词 V1_world_upgraded**。"
    "**三处最小改动全部默认关**：Resource 增 interaction_radius（默认 None）、"
    "EnvironmentConfig 增 per_resource_radius（默认 False）、_forage 按 flag 分派"
    "（关闭分支表达式逐字未改）、__post_init__ 增 r_i 非负有限校验。"
    "**V4 默认分支逐位一致：改动前基准 125 行 vs 改动后 125 行，差异 0**"
    "（基准 results/d7_w1_baseline_pre_1451.json，sha256 7e5d512c58f85058）。"
    "**V3 半径变异**：120 资源 r_i~U[0.6,1.6]，方差 0.08735838，范围 0.6174-1.5987，"
    "**60 低于 1.0／60 高于 1.0**（双侧覆盖刻意，1439 方向分裂教训）。"
    "**V2 边界扫描（主判别量）：120/120 资源判定边界随其自身 r_i 移动，"
    "随全局 0、歧义 0；r_i<1.0 组 60/60、r_i>1.0 组 60/60**。"
    "**契约测试 9 项全过**（tests/test_per_resource_radius_contract.py，C1-C6＋hazard 不变性）；"
    "**仓库全套 pytest 退出码 0（819 通过 3 跳过）**；**零漂移逐位一致**；"
    "五判词变异＋两探针自检变异全过。"
    "**⚠ 一处自纠（1452）**：首版判 V2_variation_but_no_effect 是**探针缺陷非实现缺陷**——"
    "五种子 120 步随机游走 off/on 命中数全 0（起点(2,2)、最近资源 4.6061、max_move 1.0，走不到），"
    "pattern_diff=0 是零分母恒等无判别力（制度补丁②）⇒ 改逐资源边界扫描"
    "（agent 置于 r_i±0.05 各觅食一次，480 次判定，分母由构造保证非零）；首版 V4/V3 读数不受影响。"
    "**⚠ hazard 半径刻意不改仍用全局**⇒ 这是觅食半径可变，**不是世界所有半径可变**。"
    "**显式重冻（范围严格受限）**：environment.py 058ca68dbda77698→873492b77dcc0c9d，读回验证通过；"
    "清单备份 registered_artifacts.pre_1451.json；记录 results/d7_w1_refreeze_1451.json。"
    "**刻意不用 check_registered --write**（会重写整个清单一并重冻 perturbations.py 的 CRLF 红，"
    "那是 docs/859 待 owner 项不在本轮授权内）；**已核验 perturbations.py LF 归一化 sha256 与记录一致"
    "（63b9df86029a31c8）＝纯行尾无内容改动，其哈希未被本轮触碰，保持漂移保持红**。"
    "**限定**：本轮只改世界未跑三臂；不声称括号在 r 真变世界健全；未采纳新基线。"
    "**⇒ D7 世界与端点两侧前置均齐，可进 E-H7-2 三臂**。"
    "产物 results/d7_w1_world_1452.json + _rerun.json + baseline_pre + refreeze"
    "（_1451.json 首版判词不采信保留）。"
    "**门禁 --strict 本轮已发起（proc_63）在跑，结果待补记**。前班游标 1450 摘要保留如下："
)

RUNNING = (
    "running: 1451-1453 D7 专攻第四轮研究动作已收口（世界升级 W1 判 V1，"
    "120/120 资源边界随 r_i、默认分支 125 行逐位一致、契约 9 项全过、全套 pytest 退出码 0、"
    "已显式重冻 environment.py 一项）。**门禁 --strict 于本轮发起、后台运行中（proc_63），结果待补记**。"
    "下一步＝E-H7-2 三臂两独立带（A=r-pinned／B=r-free+括号／C=r-free 同宽固定窄区间；"
    "主端点＝非平凡 IN 误认证率；R3 优先；按 r_i 相对 1.0 符号分层），须新预注册＋新带三查登记。"
)

LOG_ENTRY = """

---

## D7 专攻第四轮（docs/1451-1453）：世界升级 W1 成立——r 不再是常数

**判词 V1_world_upgraded**。**本轮改了 src（冻结制品），已按流程显式重冻**。

### 三处最小改动（全部默认关）

- `Resource` 增 `interaction_radius: float | None = None`
- `EnvironmentConfig` 增 `per_resource_radius: bool = False`
- `_forage` 按 flag 分派，**关闭分支表达式逐字未改**
- `__post_init__` 增 r_i 非负有限校验（契约 C6）
- **hazard 半径刻意不改**，仍用全局 ⇒ 觅食半径可变，非所有半径可变

### 关键读数

- **V4 默认分支逐位一致**：改动前基准 **125 行 vs 125 行，差异 0**
  （基准 sha256 `7e5d512c58f85058…`，改动前采集）
- **V3**：120 资源 r_i~U[0.6,1.6]，方差 **0.08735838**，范围 0.6174–1.5987，
  **60 低于 1.0 / 60 高于 1.0**（双侧覆盖刻意，1439 方向分裂教训）
- **V2 边界扫描**：**120/120 资源边界随其自身 r_i**，随全局 0、歧义 0；
  r_i<1.0 组 60/60、r_i>1.0 组 60/60
- **契约 9 项全过**、**全套 pytest 退出码 0（819 通过 3 跳过）**、**零漂移逐位一致**
- 五判词变异 + 两探针自检变异全过

### 一处自纠（1452）：首版 V2 是探针缺陷

首版判 V2（半径变异未传导），实为**随机游走 off/on 命中数全 0**——
起点 (2,2)、最近资源 **4.6061**、max_move 1.0，**120 步走不到任何资源**。
`pattern_diff=0` 是**零分母恒等**，无判别力（制度补丁②）。
⇒ 改**逐资源边界扫描**：agent 置于 `r_i ± 0.05` 各觅食一次，直接测判定边界，
分母由构造保证非零（480 次判定）。**首版 V4/V3 读数不受影响，首版判词不采信**。

### 显式重冻（范围严格受限，这点很重要）

`environment.py` 在冻结清单（41641 项）内，改动后检出漂移。
- **已重冻**：`058ca68dbda77698…` → `873492b77dcc0c9d…`，**读回验证通过**
- 清单备份：`registered_artifacts.pre_1451.json`；记录：`results/d7_w1_refreeze_1451.json`
- **刻意不用 `check_registered.py --write`**：它会重写整个清单，
  **一并重冻 `perturbations.py` 的 CRLF 红**（docs/859 待 owner，不在本轮授权内）
- **证据**：perturbations.py 的 **LF 归一化 sha256 与记录哈希完全一致**
  （`63b9df86029a31c8…`）⇒ 纯行尾无内容改动 ⇒ **保持漂移保持红，哈希未被触碰**

### 对路线的影响

**D7 的世界侧与端点侧前置均已齐备**（1450 解端点分母、本轮解世界本体论）
⇒ **可进 E-H7-2 三臂两独立带**。
1442 的括号张开机制**现在可在真变世界实测**，不再只能反事实。

### 产物

docs/1451、1452、1453；tests/test_per_resource_radius_contract.py；
results/d7_w1_world_1452.json、_rerun.json、d7_w1_baseline_pre_1451.json、d7_w1_refreeze_1451.json
（_1451.json 首版保留不采信）；scripts/d7_w1_verify.py。
门禁 --strict 已发起（proc_63），结果待补记。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；
未结束或修改其他应用进程。**重冻只动本轮真正改动的一项，范围外红项保持原状**。
"""


def main():
    text = STATE.read_text(encoding="utf-8")
    lines = text.split("\n")
    i_docs = i_run = None
    for i, ln in enumerate(lines):
        if ln.startswith("docs_cursor:") and i_docs is None:
            i_docs = i
        if ln.startswith("running:") and i_run is None:
            i_run = i
    if i_docs is None or i_run is None:
        print("STATE_LINES_NOT_FOUND", i_docs, i_run)
        return 1
    old = lines[i_docs]
    prefix = "docs_cursor: "
    lines[i_docs] = DOCS + old[len(prefix):]
    lines[i_run] = RUNNING
    STATE.write_text("\n".join(lines), encoding="utf-8")
    print("docs_cursor -> 1453 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())