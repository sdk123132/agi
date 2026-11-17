"""One-shot state bookkeeping for docs/1447-1450 (D7 r-free criterion round)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

DOCS = (
    "docs_cursor: 1450（**D7 专攻第三轮：1447/1448/1449 预注册＋更正 + 1450 结果——"
    "换判据形状成功，主端点分母问题解决**）。**判词 W2_measurable_and_sound（D7 首个正面结果）**："
    "按 1311 b⁺ 层思想实现 **r-free 前沿判据**（命中前沿 h=max 命中距离、脱靶前沿 mu=min 脱靶距离，"
    "**两条前沿都不引用 config r 与 r_true**；IN 条件 存在命中 i 使 dist(p*,a_i)+d_i<=h；"
    "MISS 条件 存在脱靶 j 使 d_j-dist(p*,a_j)>=mu），在 **11795 条真实归档流**上严格时序判定："
    "**全部 IN 10560、非平凡 IN 821、非平凡误认证 0、平凡自认证 9739 单独记数、"
    "MISS 16/误判 0、弃权 1219**；**gain 与 geom 两标签口径读数与判词完全一致**。"
    "**门全过**：G-direction 5 项构造性正反例、**G-no-r AST 级零引用**、G-no-leak 严格时序、"
    "**零漂移逐位一致**、确定性归约；**七判词变异＋两门口径变异共九项全过**"
    "（V5 all=486/nontrivial=0 正确判 W7 不被 W2 吃掉）。"
    "**⇒ 对照 1446（现行判据 IN 恒 0、咬点浮点越界 1e-16、n_poly 8-256 全 amb）："
    "障碍不在认证做不到，而在现行判据形状引用 r 且无裕度**。"
    "**三处自纠均落更正预注册**：①1448 量词写反（1447 写成存在量词，1311 原文是全称），"
    "且不能照抄 1311（其 q 是资源放置点，归档只有 agent 位置）⇒ 改三角不等式充分条件实例，"
    "**明确声明非 1311 等价重写**；②1448 必须分离平凡自认证（p*=a_i 取等必成立，正是 1370 那 486 条），"
    "**实测平凡 9739 vs 非平凡 821，不分离则分母灌水 12 倍**⇒ 新增 W7 优先于 W2/W3；"
    "③1449 G-no-r 裸字符串把 docstring 说明当泄漏致**首版 W4 假红**，改 AST 级（更严格非更宽松）。"
    "**4 次全部 IN 误认证诚实归因**：全 sep=0 平凡自认证且 e0=99→98 近满罐，"
    "装置代数 gain=min(gain,remaining,max_energy-energy) 可独立截零；"
    "**但其 true_min_pre 也都>r ⇒ 满罐与真超距重合，本轮不声称误标**，双口径并报结果一致。"
    "**限定（缺一不可）**：世界 r 恒 1.0 **不判 r 真变时健全**；非 1311 等价重写；"
    "主分母是非平凡 IN；主判词用 agent 可观测 gain 标签，geom 口径仅离线诊断不声称可在线复现；"
    "新判据是 scripts 层原型默认不在主线，**现行判据一字未改**。"
    "**⇒ W1 世界升级前置障碍已解除可推进**（仍须新预注册＋新带＋重冻）；"
    "1442 括号张开的健全性现在可在有分母的端点上重测。"
    "**资源**：零新带零新世界零新生命；未改 src／现行判据／世界装置／默认 flag；未碰其他应用进程。"
    "产物 results/d7_rfree_frontier_1449.json + _rerun.json（_1448.json 首版判词不采信保留）。"
    "**门禁：上一轮 proc_38 仍在跑，本轮未重复发起**。前班游标 1446 摘要保留如下："
)

RUNNING = (
    "running: 1447-1450 D7 专攻第三轮研究动作已收口（r-free 前沿判据 W2，"
    "非平凡 IN 821/误认证 0，零新带零新生命，未改 src／现行判据／世界装置／默认 flag）。"
    "**上一轮门禁 proc_38 仍在后台运行，本轮未重复发起；结果待其结束后补记**。"
    "下一步＝W1 世界升级（前置障碍已解，须新预注册＋新带＋显式重冻）→ "
    "新判据接线为默认关 flag＋契约测试＋默认分支逐位 → E-H7-2 三臂两独立带（R3 优先）。"
)

LOG_ENTRY = """

---

## D7 专攻第三轮（docs/1447-1450）：换判据形状成功——D7 首个正面结果

**判词 W2_measurable_and_sound**。零新带零新世界零新生命，未改 src／现行判据／世界装置／默认 flag。

### 核心突破

1446 证明现行 IN 判据结构性不可达（引用 r 且内接多边形无裕度，咬点浮点越界 1e-16）。
本轮按 **1311 b⁺ 层思想**换判据形状：

- 命中前沿 `h(t) = max 命中距离`（r 的已证下界）
- 脱靶前沿 `mu(t) = min 脱靶距离`（r 的已证上界）
- **IN ⟺ 存在命中 i: dist(p*,a_i) + d_i <= h(t)**（三角不等式充分条件）
- **MISS ⟺ 存在脱靶 j: d_j - dist(p*,a_j) >= mu(t)**
- **两条前沿都不引用 config r 与 r_true** ⇒ 判据形式与 r 是否可变无关

**11795 条真实归档流严格时序判定**：
全部 IN **10560**、**非平凡 IN 821**、**非平凡误认证 0**、平凡自认证 **9739**（单独记数）、
MISS **16**/误判 **0**、弃权 1219。**gain 与 geom 两标签口径完全一致**。

⇒ **主端点分母问题解决**，该判据具备做三臂主端点的资格（**限静态 r=1.0 世界**）。

### 三处自纠（都落更正预注册，不改原文）

1. **1448 量词写反**：1447 写成存在量词，1311 原文是全称；且不能照抄 1311
   （其 q 是资源放置点，归档只有 agent 位置）⇒ 改三角不等式实例，**声明非等价重写**。
2. **1448 必须分离平凡自认证**：p*=a_i 时取等必成立，正是 1370 那 486 条。
   **实测平凡 9739 vs 非平凡 821 ⇒ 不分离则分母灌水 12 倍**。新增 W7 优先于 W2/W3，
   V5 变异（all=486, nontrivial=0）正确判 W7。
3. **1449 G-no-r 假红**：裸字符串把 docstring 里「NO r_true...」这句说明当泄漏，
   首版误判 W4。改 **AST 级（剥离 docstring，只看执行代码）**⇒ 零引用。**更严格非更宽松**。

### 那 4 次误认证的诚实归因

全部 sep=0 平凡自认证，且 e0=99→e1=98 近满罐；
装置代数 `gain=min(gain,remaining,max_energy-energy)` 可独立把 gain 截零。
**但其 true_min_pre 也都 > r ⇒ 满罐与真超距重合，本轮不声称误标**，双口径并报（一致）。
**非平凡误认证仍为 0**。

### 门与变异

G-direction 5 项构造性正反例全过；**G-no-r AST 级零引用**；G-no-leak 严格时序；
**零漂移 counts/verdict/dual_runs 逐位一致**；确定性归约。
**七判词变异 + 两门口径变异 = 九项全过**（V8 docstring 提及须 PASS、V9 真引用须 FAIL）。

### 对路线的影响

**W1 世界升级的前置障碍已解除，可以推进**（仍须新预注册＋新带＋显式重冻）。
1442 括号张开机制的健全性**现在可在有分母的端点上重测**（此前是空分母）。
1311 b⁺ 理论**在真实归档数据上得到佐证**（仍非「理论已证明」）。

### 产物

docs/1447、1448、1449、1450；
results/d7_rfree_frontier_1449.json、_1449_rerun.json（_1448.json 首版保留不采信）；
scripts/d7_rfree_frontier.py。
**门禁：上一轮 proc_38 仍在跑，本轮未重复发起**。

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
    print("docs_cursor -> 1450 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())