gaps_considered: none

> **编号**：1666（承 1665 预注册含 §八冒烟披露）。
> **性质**：结果文档。判 **S1_cross_closed**。**RSI 闭环结构跨装置成立（MechAgent→CuriosityAgent）：p_body 上宿主 4/80 → 自采纳 29/26 of 80，达外部采纳的 96.7%/89.7%。**

# 1666 — 结果：跨装置 RSI 判 **S1_cross_closed**——宿主 v0.14 4/80 → RSI-c 29/26（oracle v0.15 30/29 的 96.7%/89.7%），自采纳 319/320（step 2–51）

- 日期：2026-11-18（真实本机日期）
- 预注册：docs/1665（含 §八冒烟披露）
- 产物：`results/rsi_cross_1665.json`（两族 × 两带 × 3 臂 × 80 命 = 960 命，37s）＋`results/rsi_cross_1665_zerodrift.json`（重跑 960 命 0 mismatch）
- 授权：D-2026-11-18-01②(a)

---

## 一、判词

**`S1_cross_closed`**（两族各自两带：RSI-c ≥10/80 ∧ meals>0 ∧ ≥0.8×oracle_v015，全过）。

| 族带 | base（v0.14 宿主） | **RSI-c（自采纳）** | oracle（v0.15 外部） | RSI-c/oracle |
|---|---|---|---|---|
| p_body T2 | 4/80 | **29/80** | 30/80 | **96.7%** |
| p_body U2 | 4/80 | **26/80** | 29/80 | **89.7%** |
| clean V3 | 76/80 | 77/80 | 76/80 | 101.3% |
| clean W3 | 77/80 | 79/80 | 79/80 | 100% |

- **p_body 增益 +25/+22 命/80**（4→29/26）：宿主 v0.14 在 p_body 几乎全死（4/80），自采纳 harvest_first 后恢复到 v0.15 认证水平的 ~90–97%。
- **自采纳时点**：319/320 命触发（99.7%），首触 step 2–51（早期）——检测器在宿主「有可负担食物却外扫」第一次出现即采纳。
- **clean 无回归**（77/79 vs 宿主 76/77）：hf 在 clean 近中性（食物-外扫冲突少），闭环在不需要的装置上安静。

## 二、机制读数

闭环的时序代价＝采纳前（step 2–51）仍以 v0.14 行为运行的窗口；p_body 上该窗口约损失 1–4 命（RSI-c 29/26 vs oracle 30/29），符合 1651/1657 一贯的「自采纳 ≤ oracle、从不反超」方向。**跨装置声明限定 MechAgent＋CuriosityAgent 两装置**（1665 §七）；KBTrigger(v0.16) 不在库、留后续件。

## 三、RSI 结构跨装置总览

| 结构要素 | MechAgent 装置 | CuriosityAgent 装置 |
|---|---|---|
| 自检测器 | D2 静止 / D1 内省探针 / D3 游走 / D4 空咬 | D-hf 已知可负担食物却外扫（K=1） |
| 认证库 | {coverage, advance_sim} | {harvest_first}（docs/1022/1023 五带） |
| 自采纳判 S1 | adopted_optional×2 + transfer_closed | **cross_closed** |

**闭环四环节（自检测→认证库→因果门→存活改善）在两装置、五签名、三修复上全部成立**。这是 RSI 完整化从「单装置特例」到「可复用结构」的第一步证据。

## 四、边界

1. 宿主限定 v0.14→v0.15 增量；对 v0.16 的 KB 触发器不自采纳（另一 agent 类）。
2. p_body 三臂全低种子（T2/U2 base 4/80）与 1027 stage2 v0.15 19/80、1644 base 21–31/80 同域——带难度轴正常。
3. D-hf 签名的 affordability 判定式（min(rem,meal) − ceil(d/stride)×step_cost > 0）是宿主内部定价的简化代理；与内部链定价的偏差只会让触发偏保守（漏触发方向），不会凭空触发（无食物时签名为假）。
4. 零漂移 960 命 0 mismatch；契约（默认关逐位）在冒烟 §八已验（4 种子 50 步 SAME），正式契约测试随本件入库（tests/test_rsi_curiosity_contract.py）。
