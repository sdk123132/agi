# 1070 预注册：Stage3b sparse_8 判别力探针 + TTL 短档 —— 两阶段（chain 线，硬规则3）

- 真实日期：2026-11-13（本机时钟 14:3x 落盘，先于任何执行）
- 线：**chain**（因果认证 / RSI 合流；两线交替，本轮 chain）
- 类型：预注册（硬规则 2：本文落盘后才跑实验；冷却已废除 D-2026-11-11-01）
- 上游：docs/1062/1063（首带）→ 1064/1065（复现失败：sparse_8 ttl25_eid 5 违例）→ 1068/1069（TTL 短档：short6 全档 0，sparse_8 本带 hyb_ref 0 无判别力）→ 本文
- 带：**探针带 2201100–2201399**（hyb_ref 单臂 n=300，stride 100 三相位）+ **TTL 测量带 2201400–2201499**（在探针筛出的有判别力种子上测，n≤100）+ T 子块 **2201500–2201519**（20 种子静态）。开轮前已用 Python 精确核验：results 顶层 json 对 2201100–2201299 整数种子 non-hash=0；2201300–2201519 同段空闲（避开 1010 已占 2201000–2201099）。**band_chain 轴**。
- 规模：探针 300 命（hyb_ref × sparse_8）+ TTL 测量 ≤600 命（6 臂 × sparse_8 × ≤100）+ short6 对照 600 命（6 臂 × short6 × 100，固定带 2201400）+ T 160 命 + C0 20 + 零漂移 5。
- 代码：**复用** `cert_ttl_agent.py` 逐字不改；新运行脚本 `scripts/stage3b_discrim_run.py`。src/、curiosity_exploration.py、registered_*、信任根一字不动。
- 产物：`results/stage3b_discrim_2201100_20261113.json`（拒绝覆盖，只追加）。

gaps_considered: none

本轮未引用 forward claims registry 的 claim ID（用 none）；十项空隙分析如下（硬规则2 可行性预检配套）：①sparse_8 判别力稀疏——1065 带 100 命仅 3 命违例（种子 42/74/80，1 命贡献 20），1069 带 0 命；**探针 n=300 扩大种子池筛违例种子**，若 300 命仍 0 违例则判 no_discriminative_power 不冒进；②探针筛种子的选择偏差——**探针只筛「hyb_ref 有违例」的种子，TTL 测量在这些种子上跑**，这是「在能产生违例的世界测修复」，不是挑有利种子刷健全；hyb_ref 在同批种子上的违例数作对照基线，TTL 档须把该基线降到 0；③档位冻结——{3,5,10,15,25}+hyb_ref 事前冻结，跑后不补改；④跨带稳健性——本轮单带，找到 0 违例档不宣称确立，须下一轮独立带复现；⑤short6 对照——short6 在固定带 2201400 跑全档（1069 已证 short6 全档 0，本轮重测加固，hyb_ref 须仍违例证明带有效）；⑥静界误作废——T 协议测短档主张保留与误作废；⑦装置保真——hyb_ref 在探针带与 short6 带须产生违例；⑧存活只描述；⑨双加载——viability_agi.*；⑩编号带号——1070/1071 接续 docs_cursor=1069，带号已核空闲。

---

## 1. 背景与本轮唯一问题

1069 判 `device_fidelity_suspect`：sparse_8 本带 hyb_ref 0 违例无判别力。诊断（本文 §1.1）：sparse_8 违例高度稀疏（1065 带 100 命仅 3 命违例），随机带大概率抽不到违例种子。本轮唯一问题：

> **用探针筛出 sparse_8 hyb_ref 有违例的有判别力种子，在这些种子上 TTL 短档 {3,5,10,15,25}+即时作废能否把违例降到 0 且主张保留≥50%？**

### 1.1 判别力稀疏的量化（只读 1065 产物）

1065 带（2200600）sparse_8 hyb_ref：100 命中 3 命有违例（种子 42/74/80），违例数分布 {0:97, 1:1, 6:1, 20:1}，总 27。**违例集中在极少数种子**。⇒ 随机 n=100 带约 3% 命有违例，n=300 探针预期 ~9 命有违例（足以筛出有判别力种子块）。

## 2. 两阶段设计（冻结）

**阶段 A 探针**：hyb_ref（certify=True, ttl=None, scope=none, 双信号 K=3）在 2201100 带跑 sparse_8 n=300（stride 100 三相位）。记录每命违例数。筛出 `D = {s : hyb_ref 违例数 > 0}`（有判别力种子集）。

- 若 |D| = 0（300 命全 0 违例）⇒ 判词 `no_discriminative_power`，停止（不跑阶段 B），如实记。
- 若 |D| > 0 ⇒ 进阶段 B，TTL 测量在 D 上跑（|D| 个种子，每臂）。

**阶段 B TTL 测量**：在种子集 D 上跑 6 臂（hyb_ref/ttl25_eid/ttl15_eid/ttl10_eid/ttl5_eid/ttl3_eid）× sparse_8。hyb_ref 在 D 上违例数 = 基线（>0）。各 TTL 档违例数对照基线。

**short6 对照**：6 臂 × short6 × 100（固定带 2201400，stride 100）。hyb_ref 须仍违例（证明带有效）。

**T 协议**：ttl25/ttl10/ttl5/ttl3_eid × 2 族 × 20（带 2201500）= 160 命，测静界主张保留与误作废。

## 3. 门与端点（冻结）

**审计口径**：代理每步 act 全部非 amb 主张对照真值打分（in 要求 d_true≤r，out 要求 d_true>r），真值只用于打分不进代理。

- **C0 默认分支逐位**：certify_constraint=False vs v015，20 种子 steps/alive 全同。
- **G-discrim（判别力门）**：探针 |D| > 0（sparse_8 有违例种子）；short6 hyb_ref 违例 >0。
- **G-sound（主门）**：某 TTL 档在 D 上 sparse_8 违例 = 0 **且** short6 带违例 = 0。
- **G-retain（防退化）**：某档 sparse_8（D 上）与 short6 非 amb 主张总数 ≥ 同族 hyb_ref 主张总数 50%。
- **G-quiet（静界）**：T 协议各档 instant_eid+instant_global+dual_fires ≤ 5/40 命；T 主张保留率如实记。
- **G-zero-drift**：ttl5_eid 5 种子重跑逐位一致。

**存活端点（只描述）**：各档 vs v015（short6 带）McNemar。

## 4. 判词树（冻结，首个命中即判，无事后自由度）

1. C0 不过 ⇒ `default_branch_drift_refuted`。
2. 探针 |D| = 0 ⇒ **`no_discriminative_power`**（sparse_8 300 命无违例种子，停止，不判机制）。
3. G-discrim 不过（short6 hyb_ref 0 违例）⇒ `device_fidelity_suspect`。
4. **存在某 TTL 档 sparse_8（D 上）违例 0 且 short6 违例 0 且 G-retain 过 且 G-quiet 过** ⇒ **`sound_ttl_discriminative_found`**（在有判别力种子上找到健全档；**单带不确立**，列达标档与主张保留率，下一轮独立带复现）。
5. 有档违例 0 但 G-retain 不过 ⇒ `sound_but_degenerate`。
6. 所有档在 D 上违例 >0 ⇒ **`ttl_insufficient_discriminative`**（短档仍不健全，记最小违例档与步分布）。

**硬规则3**：判词 4 是「单带有判别力种子上找到健全档」，不是跨带确立。**档位 {3,5,10,15,25} 冻结，跑后不补改**。**探针筛种子是「在能产生违例的世界测修复」，hyb_ref 同批种子违例数作基线，不是挑有利种子刷健全**（§2 已声明）。

## 5. 可行性预检三件套（硬规则 2）

1. **效应量与分辨率**：1065 sparse_8 ttl25_eid 5 违例（步 105–124）。在 D（hyb_ref 有违例种子）上，hyb_ref 基线违例 >0，TTL 短档应降到 0。探针 n=300 预期 ~9 违例命（3% 率），|D|≥1 概率高。分辨率足够（计数端点）。
2. **地板效应**：G-discrim 要求探针 |D|>0 且 short6 hyb_ref>0，证明装置能产生违例；若 |D|=0 ⇒ 判词 2 停止，不冒进。
3. **先验与真值距离**：TTL 短档先验=1065 违例步窗 5–24 步，TTL≤5 覆盖下界；机制零新拟合参数。探针筛种子不改变机制，只改变测量世界集合（声明在 §2）。

## 6. 资源与纪律

- 本机 workers=6，AC922 永久禁用，禁装依赖；纯 CPU。
- results/ 只追加；src/ 与 registered_* 与信任根一字不动；cert_ttl_agent.py 不改；新机制默认关闭。
- 日期诚实：真实本机日期 2026-11-13，禁未来日期。
- 判词树冻结后不事后改判据；不利读数如实记。
- 不采纳基线、不改默认值、不删文件、不外发——只写建议等 owner。
- **防重叠**：本循环两线唯一写入者；开跑前 running 写上，收口清掉。

## 7. 执行清单（落盘后按序）

1. 写 `scripts/stage3b_discrim_run.py`（复用 cert_ttl_agent，两阶段：探针→筛 D→TTL 测量+short6 对照+T）。
2. 设 running；冒烟单种子跑通。
3. 全量执行（workers=6）。
4. 写结果文档 1071（判词 + 门读数 + 档位对比 + 不利事实）。
5. 更新 auto-state（docs_cursor/band_chain/next_chain/last_run/running 清）+ run_all_gates --strict + 追加当日日志。