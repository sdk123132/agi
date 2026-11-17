"""One-shot state bookkeeping for docs/1445-1446 (D7 endpoint reachability round).

Updates docs_cursor / running lines and appends the day log.  Also records the
1440 number collision.  Everything else is preserved verbatim.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

DOCS = (
    "docs_cursor: 1446（**D7 专攻第二轮：1445 预注册 + 1446 结果——主端点判据结构性不可达**）。"
    "**判词 Z4_never_in_anywhere（D7 至今最重发现）**：用**仓库真实判据类**"
    "（直接 import CertifiedCuriosityAgent，非镜像件）做单元级检验，"
    "世界配置由标准生成器 generate_world(WorldFamilyConfig(), 0) 产生，"
    "cert_in_margin/cert_in_w6 保持默认关（与 1444 基线一致）。"
    "**U1-U4 四条件全部无 IN**；**即使站在刚咬中的那一点查询，"
    "max_dist=1.0000000000000009 > r=1.0 ⇒ 判 amb**；"
    "**n_poly 8/16/32/64/128/256 六档全 amb**，越界量恒 1e-16 量级；"
    "离开咬点更差（off=0.05→1.05、0.2→1.20、0.5→1.50）。"
    "**根因（解析核验）**：_clip_disk_in 用内切半径 ap=r*cos(pi/n) 作内接正 n 边形，"
    "其**外接半径恰为 r**（ap=0.9951847266721969，重算外接半径=1.0）⇒ "
    "**顶点恰落在圆上、数学真值无裕度** ⇒ 浮点算成 1.0000000000000009 ⇒ `<=r` 判否。"
    "**零漂移逐位一致、六变异全过（含 Z3 翻案分支可达）**。"
    "**⇒ E-H7-2 主端点（误认证率）分母不是恰好为零而是结构性恒零 ⇒ "
    "不修判据或不换端点，W1 升级＋耗带也永远拿不到 R1/R3 真答案**。"
    "**与 D1 关闭决定不冲突但须区分**：D1 关闭依据是「误认证本就 0」（1387/1370/1382），"
    "本轮解释的是「IN 能否发生」；**1370 那 486 条平凡自认证正是 D1 内缩后咬点自认证开始成立**，"
    "而 W6 同位排除又把它降回 amb ⇒ **有信息的 IN 在当前判据形状下无已知可达路径**。"
    "**本轮不重开 D1**（owner 已关闭，硬规则 4）。"
    "**候选端点分母已顺手核验（零新带）**：区间信念健全性 lo<=r' 在 Δ=0/-0.5/-0.25/+0.5/+1.0 "
    "分别 160/65/157/160/160，**恒非零且随漂移变化 ⇒ 有判别力**；"
    "**已知缺口：base/chaos 两臂无 bracket 字段（0/160），A 臂须另定等价端点，须预注册解决不得静默跳过**；"
    "OUT 侧流极稀（ra2 n_cert_out=2、真值在 r 外仅 75/11795）⇒ 改 OUT 侧须先核分辨率。"
    "**⚠ 建议 W1 暂缓**：世界变了改不了 IN 不可达，先解端点可测性再耗带（硬规则 10 无空间不施工）。"
    "**D7 真实瓶颈已从「括号能否张开」前移到「判据能否产出有信息的 IN」**。"
    "**⚠ 1440 撞号记账**：另一循环 21:44:50 落 1440_决策件（世界升级排期），"
    "本循环 21:45:06 落 1440_预注册（括号重新张开），相差 16 秒；"
    "**两份原文一字未改**，引用消歧＝「1440 预注册」指括号张开、「1440 决策件」指排期件；"
    "根因是单写者假设在跨循环边界不成立，后续编号从 1447 起。"
    "**资源**：零新带零新世界零新生命；未改 src／判据／世界装置／默认 flag；未碰其他应用进程。"
    "产物 results/d7_in_reachability_1445.json + _rerun.json。"
    "**门禁 --strict 本轮已发起（proc_38）在跑，结果待补记**。前班游标 1444 摘要保留如下："
)

RUNNING = (
    "running: 1445-1446 D7 专攻第二轮研究动作已收口（主端点判据结构性不可达 Z4，"
    "零新带零新生命，未改 src／判据／世界装置／默认 flag）。"
    "**门禁 --strict 于本轮发起、后台运行中（proc_38），结果待补记**。"
    "下一步＝新预注册换主端点为区间信念健全性（须解 A 臂无 bracket 的等价端点缺口），"
    "**W1 世界升级建议暂缓至端点可测**。"
)

LOG_ENTRY = """

---

## D7 专攻第二轮（docs/1445-1446）：主端点判据结构性不可达——D7 至今最重发现

**判词 Z4_never_in_anywhere**。零新带零新世界零新生命，未改 src／判据／世界装置／默认 flag。

### 做法（关键是「用真实判据不是镜像件」）

直接 import 仓库 `scripts/certified_curiosity_agent.py` 的 `CertifiedCuriosityAgent`，
调其真实 `_perceive/learn_step/_claim`；世界配置由仓库标准生成器
`generate_world(WorldFamilyConfig(), 0)` 产生（未自造环境参数）；
`cert_in_margin`/`cert_in_w6` 保持默认关，与 1444 归档基线一致（制度补丁④）。

**两处接线自纠**：先误用 `ResourceView`（真实类名是 `ObservedEntity`，含必需 kind 字段），
再误以为 `EnvironmentConfig` 有默认值（实为 17 个必填参数）⇒ 改用标准世界生成器。
**按预注册 Z6 分支，import 失败时如实报，未退回镜像件**。

### 决定性读数

- **U1-U4 四条件全部无 IN**（咬点／近距 0.05/0.2/0.5／不清空咬 3 次／清空后）。
- **即使站在刚咬中的那一点查询：max_dist = 1.0000000000000009 > r = 1.0 ⇒ amb**。
- **n_poly 8/16/32/64/128/256 六档全 amb**，越界量恒 1e-16 量级。
- 离开咬点更差：off=0.05→1.05、0.2→1.20、0.5→1.50。
- **零漂移逐位一致**、**六变异全过**（含 Z3 翻案分支可达）。

### 根因（解析核验，非猜测）

`_clip_disk_in` 用内切半径 `ap = r*cos(pi/n)` 作内接正 n 边形，
其**外接半径 = ap/cos(pi/n) = r**（实测 ap=0.9951847266721969，重算外接半径恰 1.0）
⇒ **顶点恰落在半径 r 的圆上，数学真值无裕度** ⇒ 浮点算成 1.0000000000000009 ⇒ `<= r` 判否。
**任何 n 都无裕度，不是某个 n_poly 的偶然。**

### 对 D7 的后果

**E-H7-2 主端点（误认证率）分母不是「恰好为零」而是「结构性恒零」**
⇒ 不修判据或不换端点，**W1 升级＋耗带也永远拿不到 R1/R3 真答案**。
**D7 真实瓶颈已从「括号能否张开」前移到「判据能否产出有信息的 IN」。**
**建议 W1 暂缓**（硬规则 10：无空间不施工）。

### 与 D1 关闭决定的关系（不冲突，须精确区分）

D1 关闭依据是「误认证本就 0」（1387/1370/1382，owner 选项 A）；本轮问的是「IN 能否发生」。
**本轮解释了 1370 那 486 条平凡自认证的来源**：D1 内缩后顶点进入 r 内，咬点自认证开始成立；
而 W6 同位排除又把它降回 amb ⇒ **有信息的 IN 在当前判据形状下无已知可达路径**。
**本轮不重开 D1**（owner 已关闭，硬规则 4 不改原文）。

### 候选端点分母已顺手核验（避免下轮再撞空集）

区间信念健全性 `lo <= r'`：Δ=0/-0.5/-0.25/+0.5/+1.0 → **160/65/157/160/160**，
**恒非零且随漂移变化 ⇒ 有判别力**。
**已知缺口**：base/chaos 两臂无 bracket 字段（0/160）⇒ **A 臂须另定等价端点，须预注册解决**。
OUT 侧流极稀（ra2 n_cert_out=2；真值在 r 外仅 75/11795）⇒ 改 OUT 侧须先核分辨率。

### 1440 撞号记账（硬规则 4，两份原文均不动）

另一循环 **21:44:50** 落 `1440_决策件_D7世界升级排期与代价…`；
本循环 **21:45:06** 落 `1440_预注册_D7括号重新张开机制…`，**相差 16 秒**。
根因：开工读到的 docs_cursor 未含另一循环刚占的号 ⇒ **单写者假设在跨循环边界不成立**。
**引用消歧**：「1440 预注册」＝括号张开；「1440 决策件」＝排期件。后续编号从 **1447** 起。

### 产物

docs/1445、1446；results/d7_in_reachability_1445.json、_rerun.json；
scripts/d7_in_reachability.py。门禁 --strict 已发起（proc_38），结果待补记。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；
未结束或修改其他应用进程。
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
    print("docs_cursor -> 1446 at line", i_docs + 1)
    print("running updated at line", i_run + 1)

    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())