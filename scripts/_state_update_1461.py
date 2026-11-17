"""One-shot state bookkeeping for docs/1459-1461 (noise bound / trade-off round)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

DOCS = (
    "docs_cursor: 1461（**D7 专攻第六轮：1459/1460 预注册与更正 + 1461 结果——"
    "无界噪声下绝对健全不可达已构造性证明，并找到真实可用的保守界改进**）。"
    "**判词 N4_no_denominator（仅 3 个极端保守格分母归零，其余 27 格非零）**。"
    "**结论A（理论边界，本轮最重要）**：源码确证传感噪声是**无界高斯**"
    "（environment.py 行 330-339，rng.gauss 每 seed/entity/step 独立，σ=0.2）⇒ "
    "**命题 T1：对任意有限保守量 k，P(ε<−kσ)>0 ⇒ 误认证概率严格>0，绝对健全不可达**。"
    "**构造性反例已机器验证 PASS**：lo=r_t=1.0、d_true=1.05、d_obs=0.35（ε=−0.70=−3.5σ）、k=3 ⇒ "
    "0.35+0.6=0.95<=1.0 判 IN 而 1.05>1.0 真不可达。"
    "**⇒ 北极星「可证明地理解自身」在本装置下只能是有界置信度的自我理解，不是零错误**；"
    "**任何「零误认证故健全」的说法被 T1 禁止**。"
    "**结论B（可用改进，B 臂两带合计）**：K0 原判据 nt=2448/wrong=13/率 0.005310；"
    "**Krel（d_obs×1.25<=lo）nt=2005/wrong=3/率 0.001496，最小保留率 0.8179**；"
    "K1.0_upper nt=1411/wrong=1/率 0.000709/保留 0.5704；"
    "**K2.0_upper 零误认证但保留率仅 0.0804；K3.0 保留率 0** ⇒ "
    "**用零认证换零误认证是刷分，本轮明确拒绝当成功**。"
    "**Krel 逐带 B 臂：带1 997/0（保留 0.8179）、带2 1008/3（保留 0.8202）⇒ 两带同向降误认证但均未达零，与 T1 一致**。"
    "分层：Krel 下误认证仍全部集中 r_i<1.0 组，r_i>1.0 组恒 0。"
    "**质量门**：K0 对账六臂逐位全过；**8 项变异全过**（V6 T1 反例、V7 全弃权不算成功、V8 归算有效性）；"
    "各口径同轨迹（认证不反馈进动作）故为同轨迹对照。"
    "**N3（取 min 不安全）未确证**：两口径率均 0、分母仅 1 ⇒ 无判别力，如实报未能判定。"
    "**⚠ 三处自纠（1460）**：①首版 V6 反例构造失败（d_obs 为负、未判 IN）⇒ T1 未被佐证，"
    "修正须同时满足 d_obs>=0、d_obs+kσ<=lo、d_true>r_t、lo<=r_t；"
    "②首版 Kmean/Kmin 混用不同 agent 位置的距离观测，几何无意义 ⇒ 其率 1.0 是口径无效非方法失败，"
    "修正为先按三角不等式归算到当前位置再平均；③首版只试 k=3/5，3σ=0.6>lo≈0.5 致信念析取被数学关闭必然全弃权 ⇒ "
    "加 k 扫描与相对口径才发现 Krel 这个真实改进。"
    "**限定**：零新带；不改 src／世界／现行判据／默认 flag；k/σ/0.25 为声明常数；不推翻 1458 的 R3。"
    "产物 results/d7_noise_bound_1460.json（_1459.json 首版保留）。"
    "**下一步**：①Krel 走采纳流程须更多独立带＋默认关 flag＋契约测试＋默认分支逐位；"
    "②**认证携带显式置信度**（与 T1 和北极星一致，比纯保守化更本质）；③per-resource 括号；④提高施压强度。"
    "前班游标 1458 摘要保留如下："
)

RUNNING = (
    "running: 1459-1461 D7 专攻第六轮研究动作已收口（无界噪声 T1 构造性证明 + 保守界权衡曲线，"
    "判 N4；零新带，未改 src／世界／现行判据／默认 flag）。"
    "**⚠ 上一轮门禁 proc_93 跨轮仍在运行（子进程累计 CPU 62 秒，真在算非卡死），结果未取得，不记为已通过；"
    "本轮未重复发起门禁**。下一轮先读 proc_93 结果补记。"
    "下一步＝按 1461 §八四候选另落预注册（Krel 采纳／认证带置信度／per-resource 括号／提高施压）。"
)

LOG_ENTRY = """

---

## D7 专攻第六轮（docs/1459-1461）：绝对健全不可达已证明 + 找到真实可用的改进

**判词 N4_no_denominator**（仅 3 个极端保守格分母归零，其余 27 格非零）。零新带。

### 结论 A：T1 绝对健全不可达（本轮最重要）

源码确证噪声是**无界高斯**（`rng.gauss`，每 seed/entity/step 独立，σ=0.2）。
**对任意有限 k，P(ε<−kσ)>0 ⇒ 误认证概率严格>0**。

**构造性反例（机器验证 PASS）**：lo=r_t=1.0、d_true=1.05、d_obs=0.35（ε=−3.5σ）、k=3
⇒ 0.35+0.6=0.95≤1.0 判 IN，而 1.05>1.0 真不可达。

**⇒ 北极星「可证明地理解自身」只能是有界置信度的自我理解，不是零错误。**
**任何「零误认证故健全」的说法被 T1 禁止。**

### 结论 B：权衡曲线（B 臂两带合计）

| 口径 | nt | wrong | 率 | 最小保留率 |
|---|---|---|---|---|
| K0 原 | 2448 | 13 | 0.005310 | 1.0000 |
| **Krel ×1.25** | **2005** | **3** | **0.001496** | **0.8179** |
| K1.0 | 1411 | 1 | 0.000709 | 0.5704 |
| K2.0 | 216 | **0** | 0 | **0.0804** |
| K3.0 | 1 | 0 | 0 | 0.0000 |

**Krel 逐带 B：带1 997/0（保留 81.8%）、带2 1008/3（保留 82.0%）** ⇒ 两带同向降误认证，
**但均未达零，与 T1 一致**。
**K2.0 零误认证却只剩 8% 能力 ⇒ 用零认证换零误认证是刷分，明确拒绝当成功。**

### 三处自纠（1460）

1. **V6 反例构造失败**：首版 d_obs 为负（物理不可能）且未判 IN ⇒ T1 未被佐证。
   修正须同时满足四约束，已 PASS。
2. **Kmean/Kmin 混用不同位置的观测**：几何无意义，首版率 1.0 是**口径无效非方法失败**。
   修正为先按三角不等式归算到当前位置再平均，V8 变异证明归算前后确实不同。
3. **只试 k=3/5 必然全弃权**：3σ=0.6 > lo≈0.5，信念析取被数学关闭。
   加 k 扫描与相对口径后**才发现 Krel 这个真实改进**。

### 质量门

K0 对账六臂逐位全过；**8 项变异全过**；各口径同轨迹（认证不反馈进动作）。
**N3（取 min 不安全）未确证**——两口径率均 0、分母仅 1，无判别力，如实报未能判定。

### 下一步

①Krel 走采纳流程（须更多独立带＋默认关 flag＋契约测试＋默认分支逐位）；
②**认证携带显式置信度**（比纯保守化更本质，与 T1 和北极星一致）；
③per-resource 括号；④提高施压强度（lo≈0.5 而 r_i≥0.6，半径错配通道始终未触发）。

### 门禁

**上一轮 proc_93 跨轮仍在跑**（子进程累计 CPU 62 秒，真在算非卡死），
**结果未取得，不记为已通过**；本轮未重复发起。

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
        print("STATE_LINES_NOT_FOUND")
        return 1
    old = lines[i_docs]
    lines[i_docs] = DOCS + old[len("docs_cursor: "):]
    lines[i_run] = RUNNING
    STATE.write_text("\n".join(lines), encoding="utf-8")
    print("docs_cursor -> 1461 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())