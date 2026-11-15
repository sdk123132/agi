# docs/1257 — 结果：regs_Z 回归命 D1 混沌固有（两带击步无旗直接触发，R4x 同性质），owner 放宽硬门有据

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 19:5x；预注册 docs/1256 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`D1_chaos_inherent`**（R5c regs_Z 命混沌固有，非 snap/guard 新 Z 通道）
- 产物：`results/regsz_diag_20261114.json`；脚本 `scripts/regsz_diag.py`
- 授权：owner 本会话直接确认放权后推进；**regs_Z 硬门是否放宽是 owner 决策项，本诊断只提供证据，未自主改判据**。

## 1. 主结果（R5c regs_Z 命逐击归因，两带）

| 带 | 命 | death@ | div@ | hits | direct | 击步性质 |
|---|---|---|---|---|---|---|
| 2260100 | ss6/42 | 282 | 46 | 5 | **False** | move/forage 走入 hazard（ihz 0.59–2.36），无 snap/guard/fb/reloc |
| 2261100 | s8/59 | 167 | 106 | 5 | **False** | move/forage 走入 hazard（ihz 1.16–1.90），无 snap/guard/fb/reloc |

- **两带 R5c regs_Z 命各 5 击，全部 direct=False**（击步不∈snap/guard/fallback/reloc 步集）。
- 分歧步 46/106（早中期），击步 265+/143+（晚期）⇒ **早期分歧级联到晚期 Z 死**，非旗直接触发。

## 2. R4x 混沌对照（同性质）

| 带 | 命 | div@ | hits | direct |
|---|---|---|---|---|
| 2260100 | s8/17 | 0 | 5 | False |
| 2260100 | s8/65 | 0 | 5 | False |
| 2260100 | ss6/66 | 0 | 4 | False |
| 2261100 | ss6/47 | 0 | 5 | False |

- R4x regs_Z 命 div@0（t=0 rest 定义），击步全 direct=False，普通 move/rest 走入 hazard。
- **R5c 与 R4x regs_Z 同性质**：早期分歧→晚期 Z 死，击步无旗直接触发。R4x 是纯混沌探针（t=0 一步 rest），其 regs_Z 必为混沌固有；R5c 与之同性质 ⇒ R5c regs_Z 亦混沌固有。

## 3. 核心结论：regs_Z 混沌固有，owner 放宽硬门有据

**R5c 的 regs_Z=1 不是 snap/guard 引入的新 Z 通道**（击步无旗直接触发），而是**混沌固有**（早期分歧级联，与 R4x 同性质）。

**对 owner 决策的证据**：
- 1253 冻结 regs_Z=0 硬门否决 R5c，但 R5c regs_Z 混沌固有（本轮证）+ R4x 混沌自身 regs_z=3/1（1253）+ R5c 回归率低于混沌基线（1253）。
- **若放宽 regs_Z 门为「regs_Z ≤ R4x 混沌 regs_Z」**，R5c 两带可采纳（增益真实净 −30/−24 CI 排 0 + Z 降 + 回归率满足 + regs_Z 混沌内）。
- **本诊断不自主改判据**（硬规则：判据变更须 owner）；提供证据供 owner 拍板。

## 4. 判词树执行核对（制度补丁①）

预注册 D1–D4。all_r5c regs_Z=2>0（非 D4）；direct=0（无旗直接触发）⇒ D1。D2（新通道）/D3（混合）分支非空设但未达到。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **样本 2 命**：逐命深度归因（定性），非统计结论；但两带一致 + R4x 对照增强可信。
2. **direct=False 是旗步集判定**：击步不∈snap/guard/fb/reloc 步集 ⇒ 无旗直接触发；不排除旗间接改变轨迹（早期分歧可能由旗引起），但 Z 死本身是级联后果非旗直接致死。
3. **混沌固有 ≠ 必然可放宽**：放宽硬门是 owner 决策（涉及「可接受混沌 Z 回归」的价值判断），本诊断只提供「非新通道」证据。
4. **本装置两新带**：不外推其他装置。

## 6. 下一步

1. **owner 决策 regs_Z 硬门**（最高价值，待 owner）：是否放宽为 regs_Z ≤ R4x 混沌 regs_Z？本轮证据支持放宽（混沌固有非新通道）。若放宽，R5c 可采纳（须新预注册冻结新判据 + 重判 1253 数据）。
2. **若维持 regs_Z=0 硬门**：R5c 不采纳；但本轮证 regs_Z 非机制缺陷 ⇒ 六旗方向无需修 Z 通道（混沌固有不可修），可考虑其他采纳路径。
3. **chain 线补推进**：seal 修复收口评估（1255 三静态条件否证）。
4. **p_body 迁移独立核验**（800 命）。

## 7. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 1253/1256 原文、**未自主改 regs_Z 判据**（owner 项）。
- 零新带（复用 2260100/2261100）；results/ 只追加。
- 资源：内存 16.01GB（workers=4）、affinity=0xFFFF（前 16 核避让 GLM v12）、BelowNormal、26.4s；外部进程（GLM/kimi）不碰。
- [x] 预注册先于执行；判词树冻结；R4x 对照增强归因
- [x] headline 不超证据：样本 2 命定性；混沌固有非新通道；放宽是 owner 决策
- [x] 日期真实；编号 1257 接续；gaps_considered 行首 none