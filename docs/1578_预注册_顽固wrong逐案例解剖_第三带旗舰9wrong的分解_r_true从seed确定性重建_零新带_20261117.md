gaps_considered: none

> **性质**：机制归因分析预注册（轻量；非新实验——零新带零新生命，全部读数来自既有产物 + 确定性世界重建）。对象=1576 §六呈 owner 的前置：Band C 旗舰格（b0.30_n1_k2.00）的 **9 个顽固 wrong** 逐案例解剖。1576 已证这 9 个 wrong margin 与 n 双免疫——本件把每个 wrong 分解到「几何 excess / 传感噪声 / lo_act 半径界误差」三个通道，回答「它们是噪声尾巴还是几何/信念错误」。**本件不做修复实验**（修复假设若有，另落预注册）。

# 1578 — 预注册：顽固 wrong 逐案例解剖——Band C 旗舰 9 wrong 的三通道分解（r_true 由 seed 确定性重建，零新带）

- 日期：2026-11-17（真实本机日期）
- 线：GLM 通宵续班 / 战线 B（1576 §六前置）
- 前序：1572→1574/**1576**→**本件**
- 脚本：`scripts/_w5sr_wrong_dissect_1578.py`（新建；只读产物+重放装置函数，不改任何装置）
- 产物：`results/w5sr_wrong_dissect_1578.json`（只追加，拒绝覆写）

---

## 一、对象与方法（冻结）

| 项 | 冻结值 |
|---|---|
| 对象格 | b0.30_n1_k2.00 @ Band C（results/d7_w5sr_band3_1574.json，1576 实测 9 wrong） |
| wrong 识别 | 用 score_with_energy 冻结语义重走 new_rows_full（n1/k2.00/b0.30，`paid.SIGMA=0.05`+断言），收集全部 wrong opp——须与 1576 网格逐位一致（G0 门：重算 wrong 数 == 1576 产物网格读数 9） |
| r_true 重建 | 复刻 run_life_w5 装置行（`generate_world(WorldFamilyConfig(passive_energy_cost=0.5, sensor_noise_std=0.05), seed)` + `rng(90000+seed)` 逐资源 uniform(0.6,1.6)）——确定性，与 1576 生命同一世界 |
| 每个分解字段 | d_true=dist(apos,tpos)；r_true=r_map[eid]；excess=d_true−r_true（**几何违规量**，>0 即真不可达的超出量）；noise=d_obs−d_true（**传感拉低量**，<0 即观测比真值近）；radius_err=lo_act−r_true（**半径界误差**，>0 即 lo_act 超过真半径=信念松）；required_k=(lo_act−d_obs)/σ（**该 opp 判安全所需的最小 k**） |
| 次级切片 | 每个 wrong 在 n∈{1,8,32}（k2.00）下的 wrong 持续性（resample mean_d 重算，同 1564 语义） |
| 聚类模板（冻结） | H_geo：excess 主导（excess > |noise|）；H_noise：noise 主导（|noise| > excess 且 required_k ≤ 3）；H_lo：radius_err>0 且 excess ≤ |noise|；混合：多通道可比量级 |
| 二级对照 | Band A/B 同格 0 wrong 的否定对照——抽 Band A 基线 wrong 中 claim 距离最近的 9 个作对照池（同字段分解），看 C 的 9 个是否在分布上分离 |

**可行性三件套**：①效应量——9 个 wrong 已实测存在（1576），分解字段全部可从产物+确定性重建算出；②地板——G0 门兜底（重算 wrong 数 ≠9 即停）；③先验与真值——r_true 由装置同源重建（非新装置）。

## 二、读数纪律（冻结）

- 本件是**探索性机制归因**，无判词树（无确认分支可判）；H8 门不适用（无可达性主张），以 G0 重算逐位门代替；
- 9 行全量落盘（不挑选）；聚类计数如实（含混合类）；
- **不得**在本件内宣布「机制已修复/可修」——修复假设另落预注册；headline 不超证据（9 例是小样本，聚类比例不做统计外推）。

## 三、执行纪律

预注册先落盘 → 执行；单进程分钟级；产物只追加；不改任何装置文件。
