# 1111 预注册：Stage12 选项 A 最小闭环 —— 链预测否决 forage（sparse_8 存活，chain 线）

- 真实日期：2026-11-13（本机时钟 20:1x 落盘，先于任何执行）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：预注册（硬规则 2：本文落盘后才写代码跑实验；冷却已废除）
- 上游：docs/1108（链旁路诊断，靶点=链→动作闭环）+ docs/1110（有空间前置通过，sparse_8 +27pp）→ 本文（选项 A 最小闭环）
- 带：**band 2208100，stride 600，3 相位**（phase_seed=2208100+phase*600+seed，占 2208100–2209899）。开轮前已用 Python 精确核验：results 顶层 json 对 2208100–2209899 整数种子 non-hash=0。**band_chain 轴**。
- 规模：sparse_8 100 种子 × 2 臂（dflt / chain_veto）= 200 命 + sparse_short6 100 种子 × 2 臂对照 = 200 命，共 400 命，每命 300 步三相位。
- 代码：**scripts 层新脚本** `scripts/stage12_chain_veto_loop.py`（新代理子类 ChainVetoAgent 继承 CertTTLAgent，默认关闭 flag chain_veto=False；开启时 forage 前查在线链 predict，预测没吃到 energy_hi<=0 则否决改 rest；在线 ChainLearner observe_fit 学链+周期 revise）。复用 multitrig1039_device.transfer_world/switch_phase。src/、registered_*、信任根一字不动。
- 产物：`results/stage12_chain_veto_2208100_20261113.json`（拒绝覆盖，只追加）。

gaps_considered: none

本轮未引用 forward claims registry 的 claim ID（用 none）；十项空隙分析如下（硬规则2 可行性预检配套）：①动机——把已确立因果链接入动作决策（架构能用从推断层走向行动层）；②有空间前置——1110 sparse_8 +27pp 已过门；③机制——ChainVetoAgent 在线学链+forage 前查链否决（默认关闭 flag）；④判别力——sparse_8 chain_veto vs dflt 存活差，配对 bootstrap CI；⑤对照——sparse_short6 预期无提升（1110 无空间）；⑥C0 默认分支逐位（chain_veto=False 复现 dflt）；⑦地板效应——若链否决误杀有效 forage 可能降存活（判词覆盖）；⑧动 src/ 边界——scripts 子类；⑨零漂移；⑩编号带号——1111/1112 接续 docs_cursor=1110，带号已核空闲。

---

## 1. 背景与本轮唯一问题

docs/1108 诊断链旁路不反馈动作；docs/1110 有空间前置通过（sparse_8 +27pp）。本轮实现**选项 A 最小闭环**：代理 forage 前查在线链 predict，若预测「没吃到」（energy_hi<=0）则否决 forage 改 rest。唯一问题：

> **链预测否决 forage 能否在 sparse_8 上提升存活？（链→动作闭环，架构能用从推断层走向行动层）**

## 2. 设计（冻结）

**ChainVetoAgent(CertTTLAgent)**（scripts 层，默认关闭）：
- `chain_veto: bool = False`（默认关闭，硬规则1 不静默改基线）。
- 内置在线 ChainLearner(vocabulary="full")；learn_step 时 observe_fit 学链，每 10 步 revise 一次。
- act：先 super().act(obs)（CertTTLAgent=CuriosityAgent+认证几何否决）；若 chain_veto 且动作是 forage：查 chain.predict(obs, FORAGE)，若 Prediction 非空且 effect.energy_hi<=0（预测没吃到）→否决改 Action.rest()；否则执行原动作。
- chain_veto=False 时 act 逐位等于 CertTTLAgent（C0）。

**两臂同种子配对**（band 2208100，stride 600，协议 S 漂移 3 相位×100 步）：
- dflt：ChainVetoAgent(chain_veto=False)（=CertTTLAgent ttl3_eid，与 1110 v015 同机制）。
- chain_veto：ChainVetoAgent(chain_veto=True)。

**两族**：sparse_8（主，有空间）+ sparse_short6（对照，预期无提升），各 100 种子。

**端点**：alive（steps≥300 且 alive）。配对差 d_i = alive_veto_i − alive_dflt_i。

**门**：
- C0 默认分支逐位（chain_veto=False 复现 dflt，20 种子）。
- C1 sparse_8 提升：mean(veto−dflt) > 0 且 bootstrap CI 下界 > 0。
- C2 对照sparse_short6：如实记（预期 CI 含 0 或负）。
- 零漂移（同种子重跑 5 命逐位）。

## 3. 判词树（冻结，首个命中即判）

1. C0 不过 ⇒ `default_branch_drift_refuted`。
2. **C1 过（sparse_8 veto−dflt>0 且 CI 下界>0）** ⇒ **`stage12_chain_veto_helps_sparse8`**（闭环有效，单带；须独立带复现硬规则3）。
3. C1 不过但 mean>0（CI 含 0）⇒ `stage12_chain_veto_thin`（趋势正但不显著，须更多种子/独立带）。
4. C1 不过且 mean<=0 ⇒ **`stage12_chain_veto_no_help`**（闭环无效或有害，如实记；链否决误杀有效 forage 或链精度不足）。

**边界**：判闭环存活单带，不采纳、不改默认值（chain_veto 默认 False）、不触 src/。

## 4. 可行性预检三件套（硬规则 2）

1. **效应量与分辨率**：端点存活率差。1110 sparse_8 oracle−dflt +27pp 是空间上界；链否决是决策改进的一种，效应≤27pp。100 种子配对 bootstrap 分辨率约 3–5pp。
2. **地板效应**：dflt sparse_8 存活 38%（1110），有上升空间；但若链否决误杀有效 forage（链预测没吃到但实际吃到），可能降存活（判词 4 覆盖）。
3. **先验与真值距离**：符号判据 forage 精度 99.7%（1099/1101）提示链预测「没吃到」较准；但在线链学习（边行动边学）早期链不成熟，否决可能误杀。须实测。

## 5. 资源与纪律

- 本机 workers=6（单进程顺序，400 命），AC922 永久禁用，禁装依赖；纯 CPU。
- results/ 只追加；src/ 与 registered_* 与信任根一字不动；装置 transfer_world/switch_phase 冻结复用。
- 日期诚实：真实本机日期 2026-11-13，禁未来日期。
- 不采纳、不改默认值（chain_veto 默认 False）、不删文件、不外发；动 src/ 须 owner（blocking⑭）。
- **防重叠**：本循环两线唯一写入者；开跑前 running 写上，收口清掉。

## 6. 执行清单（落盘后按序）

1. 写 `scripts/stage12_chain_veto_loop.py`（ChainVetoAgent 默认关闭 + 两臂配对 + bootstrap + C0/C1/C2 + 判词树）。
2. 设 running；冒烟单种子；全量 400 命。
3. 写结果文档 1112（判词 + 两族存活差 + CI + 否决统计）。
4. 更新 auto-state + run_all_gates --strict + 追加当日日志。