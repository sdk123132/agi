gaps_considered: none

> **编号**：1642（docs_cursor 现为 1641）。
> **授权**：owner 本会话直接「继续」（2026-11-17），承接 AI 上轮呈报的「把两个可选件向主线 p_body 迁移验证」。
> **性质**：预注册。**先落盘再跑**。

# 1642 — 预注册：V-A 能量守卫向 p_body 迁移（低能量不做高风险移动）——两新带 Z/A2；coverage 不迁（1641 已证不对症）

- 日期：2026-11-17（真实本机日期）
- 前序：1624/1625/1627/1630（V-A 在 InvariantChainAgent 四带证实）／1641（coverage 对 p_body 不对症）
- 授权：owner「继续」

---

## 一、迁移标的与装置差异（跑前冻结）

**V-A 核心思想**：能量低时不做「走过去会饿死」的移动。在 InvariantChainAgent 它作用于 OUT 导航；**p_body 的 CuriosityAgent 没有 OUT 导航**，其移动来自 frontier/plan 层。故迁移为：**在 act 末端，若所选 MOVE 的 projected energy ≤ margin 且当前能量已低（< max_energy×0.5）⇒ 改 rest**（保守保命）。

- `proj = energy − ceil(d/max_move)·(passive+move_cost)`，d 为该 MOVE 的步长（≤max_move ⇒ k=1）。
- **margin=10.0**（V-A 先验，跨装置，不调参）。
- **低能量窗 <50**（max_energy=100 的一半；预声明设计值，不在 Z/A2 调）。

**为什么加低能量窗**：p_body base 已会觅食保命，满罐时移动是正常探索，不应拦；只拦「低能量还冒险远走」。**这是 V-A 思想在 p_body 的最小对症表达**。

**coverage 不迁**：1641 已证 p_body 自带扫掠、覆盖反事实不对症；不重复无效迁移。

## 二、实验（两新带 × 两臂）

| 带 | 种子 | 命数 |
|---|---|---|
| Z | 7300000–7300079 | 80 |
| A2 | 7350000–7350079 | 80 |

臂：base／**VA_mig**。共 320 命。三查已过。

**判据（冻结）**：VA_mig vs base **≥2 带净 ≥+1.5/80 且无带 <−1.5/80** ∧ 两带 lost 均 ≤ base 回归水平（保命件不应增加害死）。

## 三、判词树（冻结）

```
S1_prereg_violation  预注册未先落盘 / 判词树跑后被改
S1_mig_no_dose       守卫触发 0 ⇒ 不对症，如实报（p_body 低能量冒险移动本就少）
S1_mig_fail          不过门 ⇒ 迁移不成立，V-A 限定 chain 装置，如实报
S1_mig_pass          达门 ⇒ V-A 思想跨装置成立，呈 owner 采纳
```

**判前解读**：`S1_mig_no_dose`/`S1_mig_fail` 都是达成（负结果界定适用域）。V-A 在 chain 有效不保证 p_body 有效——**迁移验证正是为界定适用域**。

## 四、可行性三件套

1. 效应量：p_body base 存活 ~25-27/80；若低能量冒险移动是死因之一，守卫可救；分辨率 1.25/80。
2. 地板：base 有分辨率。
3. 先验距离：守卫只用本体感受（energy/costs/步长），无真值。

## 五、诚实边界

只可写：两带读数、触发数、gained/lost、判 S1_*。**不得**写「V-A 全装置通用」（除非迁移过门）；在 Z/A2 调 margin/窗；把 no_dose 说成失败。