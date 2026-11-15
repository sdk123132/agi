# 1110 结果：Stage11 有空间前置 —— 判词 `stage11_headroom_confirmed`；池化 oracle−dflt +10pp CI[+1,+19] 过门，但族间异质（sparse_8 +27pp / sparse_short6 −7pp）

- 真实日期：2026-11-13（本机时钟 20:0x–20:1x）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**Stage11 有空间前置测量结果**（预注册 docs/1109 先落盘，后执行；硬规则 2/10）
- 上游：docs/1108（链-动作解耦诊断，真正靶点=链→动作闭环）→ 1109（有空间前置预注册）→ 本文
- 带：**band 2206100，stride 600，3 相位**（占 2206100–2207899，band_chain 轴）
- 规模：两族各 100 种子 × 2 臂（oracle_S / v015_S）= 400 命，每命 300 步三相位
- 判词：**`stage11_headroom_confirmed`**（docs/1109 §3 冻结判词树第 2 条命中）
- 产物：`results/stage11_headroom_2206100_20261113.json`（拒绝覆盖，只追加）
- 代码：`scripts/stage11_headroom_probe.py`（复用 multitrig1039_device.run_life 冻结，src/装置字节不动）。

gaps_considered: none

本文逐条回收 docs/1109 预注册十项空隙：①动机——硬规则10 有空间前置；②端点——存活 alive；③两臂——oracle_S vs v015_S；④判别力——配对差 bootstrap CI；⑤装置——run_life 冻结复用；⑥地板效应——sparse_short6 dflt 反超 oracle（无空间）如实记；⑦先验——主线 v0.15 p_body 29–40% 与实测 dflt sparse_8 38% 一致；⑧动 src/ 边界——scripts 复用；⑨零漂移——C0 过；⑩编号带号——1110 接续、带号已核空闲。**关键定论**：池化有空间（+10pp 过门），但空间集中在 sparse_8（+27pp），sparse_short6 默认反超 oracle（−7pp 含 0）；链→动作闭环应聚焦 sparse_8。

---

## 0. 一句话结论

Stage11 有空间前置 **C0/C1 过，判词 `stage11_headroom_confirmed`**：**池化 oracle−dflt 存活差 +10pp，配对 bootstrap CI[+1pp,+19pp]，过「有空间」门（≥5pp 且 CI 下界>0，硬规则10）**。但**族间显著异质**：sparse_8 oracle 65% vs dflt 38%（**+27pp** CI[+14,+40]，空间大）；sparse_short6 oracle 59% vs dflt 66%（**−7pp** CI[−19,+5]，**默认反超 oracle**，含 0 不显著）。**链→动作闭环的存活空间集中在 sparse_8**；sparse_short6 无空间（默认已近/超 oracle 天花板）。

---

## 1. 门

| 门 | 结果 |
|---|---|
| C0 装置确定性（5 命重跑逐位） | **PASS** |
| C1 有空间（池化 mean≥5pp 且 CI 下界>0） | **PASS**：+10pp，CI[+1,+19] |

判词树：C0 过 → C1 过 ⇒ **第 2 条 `stage11_headroom_confirmed`**。

## 2. 两族 + 池化存活差（配对 bootstrap，10000 重采样）

| 族 | oracle 存活率 | dflt(v0.15) 存活率 | 差 oracle−dflt | 95% CI |
|---|---:|---:|---:|---|
| sparse_8 | 0.650 | 0.380 | **+0.270** | [+0.140, +0.400] |
| sparse_short6 | 0.590 | 0.660 | **−0.070** | [−0.190, +0.050] |
| **池化** | — | — | **+0.100** | **[+0.010, +0.190]** |

## 3. 关键解读（诚实记异质性）

1. **池化有空间，但非均匀**：池化 +10pp 过门，完全由 sparse_8（+27pp）驱动；sparse_short6 贡献 −7pp（拉低池化）。
2. **sparse_short6 默认反超 oracle**：dflt 66% > oracle 59%（差 −7pp，CI 含 0 不显著）。这说明 **oracle（_oracle_pick 贪心最优）并非一致存活上界**——在 sparse_short6 上，默认 CuriosityAgent 的探索/收获策略反而比贪心 oracle 更稳健（可能 oracle 贪心短视，默认探索更利于长期存活）。**「oracle 是上界」的直觉在此族不成立**，如实记。
3. **sparse_8 空间大**：+27pp CI[+14,+40] 显著，默认 38% 远低 oracle 65%——决策改进（含链反馈）有实质存活空间。
4. **对链→动作闭环的含义**：闭环存活实验**应聚焦 sparse_8**（有空间）；sparse_short6 无空间（默认已超 oracle），链反馈无从提升甚至可能降低。**不应在两族池化上盲目测闭环**，须分族。

## 4. 对 next_chain 的指引

- **有空间前置通过**（池化），链→动作闭环存活实验**可推进**，但**限定 sparse_8 族**。
- **下一轮（选项 A 最小闭环）**：在 sparse_8 上实现链预测否决 forage（默认关闭 flag），测闭环 vs 默认存活差；须新预注册+独立带复现（硬规则3）。sparse_short6 列为对照（预期无提升）。
- **oracle 非一致上界的发现**：本身是有价值的机制观察（贪心 oracle vs 探索默认的存活反转），可作论文素材（决策策略与存活的关系非单调）。

## 5. 边界

1. **本轮只测有空间前置，不实现闭环**：判 oracle/dflt 天花板差，不判链反馈本身。
2. **单带测量**（硬规则3）：有空间前置是预门，池化 +10pp CI[+1,+19] 下界接近 0（+1pp），稳健性有限；sparse_8 +27pp 稳健。闭环实验须独立带复现。
3. **oracle 非一致上界**：sparse_short6 默认反超，「有空间」须分族解读，不可池化一概而论。
4. 不采纳、不改默认值、不触 src/；装置 run_life 冻结复用。

## 6. 产物与纪律自查

- 产物：`results/stage11_headroom_2206100_20261113.json`（gates + per_family + pooled + 400 rows）。
- 脚本：`scripts/stage11_headroom_probe.py`（run_life 冻结复用 + 配对 bootstrap）。本机单进程，AC922 未调用，未装依赖，耗时 8.89s。
- [x] 预注册先于执行；判词树冻结；src/装置字节不动
- [x] 有空间前置（硬规则10）；族间异质性如实记（sparse_short6 默认反超 oracle）
- [x] 单带预门不确立闭环（硬规则3）；不采纳、不改默认值、不触 src/；不删文件
- [x] 日期真实；编号 1110 接续；gaps_considered 行首 none 格式合规