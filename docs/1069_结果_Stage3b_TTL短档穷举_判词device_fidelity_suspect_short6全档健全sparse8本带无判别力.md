# 1069 结果：Stage3b TTL 短档穷举 —— 判词 `device_fidelity_suspect`；short6 全档 0 违例（机制有效），sparse_8 本带 hyb_ref 0 违例无判别力（G-fidelity 拦下伪确立）

- 真实日期：2026-11-13（本机时钟 14:2x–14:3x）
- 线：**chain**（因果认证 / RSI 合流；两线交替，本轮 chain）
- 类型：**TTL 短档穷举结果**（预注册 docs/1068 先落盘，后执行；硬规则 2/3）
- 上游：docs/1062/1063（首带）→ 1064/1065（复现失败，机制修正）→ 1068（短档预注册）→ 本文
- 新带：**2200800–2200899**（单段 stride 100 n=100）+ T 协议子块 **2200900–2200919**（band_chain 轴）
- 规模：1400 命（7 臂 × 2 族 × 100，S）+ 160 命（4 臂 × 2 族 × 20，T）+ C0 20 + 零漂移 5
- 判词：**`device_fidelity_suspect`**（docs/1068 §4 冻结判词树第 2 条命中）
- 产物：`results/stage3b_ttlgrid_2200800_20261113.json`（拒绝覆盖，只追加）
- 代码：复用 `cert_ttl_agent.py` **一字未改**；新 `scripts/stage3b_ttlgrid_run.py`。src/、curiosity_exploration.py、registered_*、信任根一字未动。

gaps_considered: none

本文逐条回收 docs/1068 预注册十项空隙：①TTL 短档塌缩主张——**未塌缩**：各档主张比 1.0–1.03，T 协议主张保留率全 1.0（短 TTL 在静态世界不误清有效锚点，因静态锚点持续被重观测刷新）；②档位事后自由度——{3,5,10,15,25} 事前冻结，跑后未补档改档；③健全 vs 主张保留——各档既 0 违例（short6）又主张保留≥50%，无退化；④跨带稳健性——**本轮单带，不宣称确立**；⑤静界误作废——T 协议各档 instant/dual 全 0，主张保留 1.0；⑥**装置保真——G-fidelity 拦下**：sparse_8 本带 hyb_ref 0 违例（无判别力），short6 hyb_ref 88 违例（正常）⇒ 判 device_fidelity_suspect 不冒进；⑦存活只描述——各档 vs v015 全 undecided；⑧TTL 与即时作废交互——各档 instant_eid 计数相同（389/775），TTL 缩短不改变即时作废次数（两者独立）；⑨双加载——viability_agi.*；⑩编号带号——1069 接续、带号已核空闲。**新增关键诊断**：sparse_8 本带 hyb_ref 0 违例是种子运气（1065 同族 27 违例），本带 sparse_8 无判别力，不能据「全臂 0 违例」判健全（§2）。

---

## 0. 一句话结论

TTL 短档穷举 {3,5,10,15,25}+即时作废：**short6 上所有档位两族违例 0**（hyb_ref 88 违例 → 各 TTL 档 0，机制有效，主张保留 1.03，静界 0 误作废）；**但 sparse_8 本带 hyb_ref 自身 0 违例**（无判别力——这个种子带的 sparse_8 世界恰好不产生违例），G-fidelity 门（要求 hyb_ref 违例 ∈[10,200]）正确拦下，判词 `device_fidelity_suspect`。**这不是机制失败，是「sparse_8 本带无法证明机制有效」**——short6 的 88→0 是真实修复证据，sparse_8 需要换一个 hyb_ref 仍违例的带才能验证。**不冒进判健全**（预注册冻结的 G-fidelity 门正是防这种「世界太简单导致谁都 0 违例」的伪确立）。

---

## 1. 门

| 门 | 结果 |
|---|---|
| C0 默认分支逐位 | **PASS**（20 命 steps/alive 与 v015 全同） |
| G-fidelity（hyb_ref 违例 ∈[10,200]） | **RED**：sparse_8 **0**（无判别力）、short6 88（正常） |
| G-sound（各档两族 0 违例） | short6 全档 0；sparse_8 全档 0（但 hyb_ref 也 0，无判别力） |
| G-retain（防退化 ≥50%） | **全过**：主张比 1.0–1.03 |
| G-quiet（T 协议误作废 ≤5/40） | **PASS**：各档 instant/dual 全 0；T 主张保留率全 1.0 |
| G-zero-drift | **5/5 PASS** |

判词树：C0 过 → **G-fidelity 不过（sparse_8 hyb_ref 0 违例）⇒ 第 2 条 `device_fidelity_suspect`**（先查装置/世界分布，不判机制）。

## 2. 核心诊断：sparse_8 本带无判别力

### 2.1 各臂违例（S 协议）

| 臂 | sparse_8 违例/主张 | short6 违例/主张 |
|---|---:|---:|
| hyb_ref（K=3，无 TTL/即时） | **0** / 5889 | **88** / 9930 |
| ttl25_eid | 0 / 5889 | 0 / 10230 |
| ttl15_eid | 0 / 5889 | 0 / 10230 |
| ttl10_eid | 0 / 5889 | 0 / 10230 |
| ttl5_eid | 0 / 5889 | 0 / 10230 |
| ttl3_eid | 0 / 5889 | 0 / 10230 |

### 2.2 读得懂的因果链

- **short6 是真实修复证据**：hyb_ref 88 违例（步 107–111，换世界后早期）→ 所有 TTL 档 0 违例。即时作废（K=1）+ TTL 把 short6 的过期认证清干净，主张保留 1.03（没塌缩）。这与 1063/1065 的 short6 结论一致（short6 半径 6.0 视野大，即时作废覆盖全）。
- **sparse_8 本带 hyb_ref 0 违例 ⇒ 无判别力**：1065 同族 hyb_ref 27 违例，本带却 0 ⇒ 这个种子带（2200800）的 sparse_8 世界恰好不产生违例（资源布局/换世界位移的种子运气）。**当对照臂自身 0 违例时，「实验臂 0 违例」不能证明机制有效**——可能只是世界太简单。G-fidelity 门（hyb_ref 须 ∈[10,200]）正是为此设，正确拦下。
- **各档主张量逐位相同（5889/10230）**：TTL 缩短只增加 ttl_expired 计数（10294→12072），不改变主张量与 instant_eid 计数（389/775）⇒ 在本带，TTL 长短对最终主张无影响（锚点要么被即时作废清、要么被重观测刷新，TTL 过期的是已无效锚点）。**TTL 短档的边际在本带无法区分**（sparse_8 无违例可修，short6 即时作废已全覆盖）。

### 2.3 对 1065/1068 的含义

- 1065 靶点①「TTL 短档找 0 违例档」：**short6 上任意档（含 ttl25）都 0 违例**，不需要更短 TTL；sparse_8 本带无法验证（hyb_ref 0 违例）。
- **TTL 短档未必必要**：short6 上 ttl25_eid 已 0 违例（1065 也是 0），即时作废 K=1 是 short6 健全的关键；sparse_8 的 TTL 需求（1065 ttl25_eid 5 违例）须在有判别力的带重测。
- **本轮不确立任何档**（G-fidelity 拦下 + 单带）。

## 3. 防退化与静界（均过）

- G-retain：各档主张比 1.0–1.03，无塌缩。
- G-quiet：T 协议各档 instant_eid/instant_global/dual_fires 全 0；**T 主张保留率全 1.0**（短 TTL 在静态世界不误清有效锚点——静态资源持续被重观测，锚点不断刷新，TTL 过期的是离开视野的旧锚点，不影响当前主张）。这是本轮一个正面读数：短 TTL 的静界主张保留代价为零。

## 4. 存活：零增益（只描述，不判）

| 族 | v015_S | 各档_S | Δ 范围 | 判定 |
|---|---:|---:|---|---|
| sparse_8 | 0.32 | 0.32 | 0pp | undecided |
| sparse_short6 | 0.67 | 0.67–0.72 | −5 ~ 0pp（hyb_ref −5pp，各 TTL 档 0pp） | undecided |

注：short6 hyb_ref 存活 0.67（−5pp vs v015），各 TTL 档 0.72（0pp）——TTL/即时作废把 hyb_ref 的存活损失补回，但 CI 含 0 不判。本轮端点是健全性，存活只描述。

## 5. 边界

1. **不确立任何档**（G-fidelity 拦下 + 硬规则3 单带）。判词 `device_fidelity_suspect`。
2. **不主张机制失败**。short6 88→0 是真实修复证据；sparse_8 本带无判别力是种子运气，不是机制无效。
3. **不主张 TTL 短档必要**。short6 上 ttl25 已够；sparse_8 的 TTL 需求须有判别力带重测。
4. **不触 src/、不改基线、不采纳**。机制冻结（cert_ttl_agent.py 未改），v0.11/v0.14/v0.15 一字未动。

## 6. 对 RSI 合流的含义（只建议，不决定）

- **下一轮靶点**：换一个 sparse_8 hyb_ref 仍违例的带（如 1065 的 2200600 已证 hyb_ref 27 违例，或新带先跑 hyb_ref 探针筛有判别力的种子块），重测 TTL 短档对 sparse_8 的边际。**本轮 sparse_8 无判别力，不能据全臂 0 违例判健全**。
- **short6 健全已三带一致**（1063/1065/本轮各档 0 违例），即时作废 K=1 是 short6 健全关键；sparse_8 健全仍需 TTL+即时作废互补（1065），但最佳 TTL 档位待有判别力带确定。
- **G-fidelity 门的价值**：本轮证明该门能拦下「世界太简单伪确立」，是健全性测量的必要护栏（1068 预检⑥预警的情形真实发生）。
- 健全性确立前不接 ChainLearner 闭环（Stage3 四件仍待）；动 src/ 须 owner 指定单一 owner（blocking⑭）。

## 7. 产物与纪律自查

- 产物：`results/stage3b_ttlgrid_2200800_20261113.json`（per_life 1560 行 + gates + t_claim_retention + survival_descriptive）。
- 脚本：`scripts/stage3b_ttlgrid_run.py`（复用 cert_ttl_agent.py 未改）。本机 workers=6，AC922 未调用，未装依赖，耗时 62.7s。
- [x] 预注册先于执行；判词树冻结无事后自由度；机制冻结；档位 {3,5,10,15,25} 冻结未补改
- [x] G-fidelity 门拦下 sparse_8 无判别力伪确立（不冒进判健全）
- [x] 单带不确立；不静默改基线；不触 src/；不改 1063/1065 原文
- [x] 不隐藏不利事实：sparse_8 本带无判别力、判词 suspect、TTL 短档边际本带无法区分，全部写明
- [x] 零漂移 5/5；C0 默认分支逐位；日期真实；编号 1069 接续；gaps_considered 行首 none 格式合规