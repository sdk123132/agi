# 1079 结果：Stage3c 闭环原型 —— 判词 `spatial_predicate_not_integrated`；四件①③④验证通过、C4 闭环跑通（1 accept+2 rollback），空间谓词需漂移世界驱动

- 真实日期：2026-11-13（本机时钟 15:4x–15:5x）
- 线：**chain**（因果认证 / RSI 合流；两线交替，本轮 chain）
- 类型：**Stage3c 最小原型结果**（预注册 docs/1078 先落盘，后执行；硬规则 2）
- 上游：1074/1075（ttl3_eid 健全性两带确立）→ 1078（Stage3c 预注册）→ 本文
- 带：**fit/val 带 2203100–2203199**（fit 60 + val 40，静态 make_world，horizon 100）+ 零漂移临时目录（band_chain 轴）
- 规模：100 命（fit 60 + val 40）+ 打乱对照 1 链 + C0 20 + 零漂移 5
- 判词：**`spatial_predicate_not_integrated`**（docs/1078 §3 冻结判词树第 5 条命中）
- 产物：`results/stage3c_loop_2203100_20261113.json` + `logs/stage3c_2203100/life_*.jsonl`（拒绝覆盖，只追加）
- 代码：`scripts/stage3c_loop.py` + `scripts/stage3c_predicates.py`（scripts 层，src/ 只读 import，运行时 monkey-patch predicates.REGISTRY 注入认证谓词，src 文件字节不动）。cert_ttl_agent.py 不改。

gaps_considered: none

本文逐条回收 docs/1078 预注册十项空隙：①四件缺口现状——①哈希链锚点（C1 过）③fit-val 切分（C3 过）④序列化（C6 过）基础设施验证通过；真缺口②空间谓词（C2 不过）；②合流点设计——认证 IN/OUT 作空间谓词注入 ChainLearner 词汇，但静态世界反例被 widen 吸收无需 split，认证谓词没进 when；③动 src/ 边界——纯 scripts 层 monkey-patch，src 字节不动；④判别力——静态世界判 DEVICE 不判存活；⑤C4——**有 1 accept+2 rollback（闭环被反例驱动）**；⑥打乱对照——C5 不过（链全无条件根边，打乱不影响）；⑦零漂移——5/5 过；⑧双加载——viability_agi.*；⑨序列化重放——C6 过（在线=离线 2528）；⑩编号带号——1079 接续、带号已核空闲。**新增机制发现**：静态世界 forage 反例被 widen 候选吸收（区间放宽到 width 1083.5），无需空间条件分裂；认证谓词要进入链需「同动作不同认证状态结果不同」的漂移世界（Stage4）（§2）。

---

## 0. 一句话结论

Stage3c 最小原型在 scripts 层跑通「CertTTLAgent 认证 → ChainLearner 候选→独立验证→回滚」闭环：**四件中①哈希链锚点（C1）③fit-val 切分（C3）④序列化重放（C6）验证通过，C4 闭环被反例驱动（1 accept + 2 rollback）**。但 **②空间认证谓词未进入链条件（C2 不过）**：静态世界 forage 反例被 widen 候选吸收（区间放宽即可容纳，无需加条件分裂），认证 IN/OUT 没机会成为 separator。判词 `spatial_predicate_not_integrated`。**这是建设性负结果**：闭环装置就绪（①③④+C4），空间谓词集成需要「同一动作在不同认证状态下结果不同」的**漂移世界**驱动（Stage4 非平稳世界链继承的意义）。

---

## 1. 门

| 门 | 结果 |
|---|---|
| C0 默认分支逐位 | **PASS**（20 命 CertTTLAgent off ≡ v015） |
| C1 哈希链锚点 | **PASS**：anchor 全解析、log.verify 过、replay 过 |
| C2 空间谓词集成 | **RED**：cert_claims=[]（链无认证谓词条件） |
| C3 fit-val 切分 | **PASS**：fit/val anchor 零交集（无泄漏） |
| C4 候选→验证→回滚 | **PASS**：1 accept + 2 rollback |
| C5 打乱对照 | **RED**：real correct 2528 = control correct 2528（链全无条件根边） |
| C6 序列化重放 | **PASS**：在线 2528 = 离线重建 2528 |
| G-zero-drift | **5/5 PASS** |

判词树：C0 过 → C1 过 → C3 过 → C6 过 → **C2 不过 ⇒ 第 5 条 `spatial_predicate_not_integrated`**。

## 2. 核心机制：为什么空间谓词没进入链

### 2.1 链结构

- 3 个 claim，全 active，errors=0，coverage=2528，width=1083.5（区间很宽）。
- journal 3 条：1 accept + 2 rollback（C4 闭环跑通）。
- **cert_claims=[]**：没有 claim 的 when 含认证IN/认证OUT。

### 2.2 读得懂的因果链

- ChainLearner 遇到反例（forage 能量变化超出当前区间）时提两类候选：**widen**（放宽区间容纳反例）和 **split**（加条件谓词长子边）。
- **静态世界 forage 反例的本质是「资源剩余不同导致能量增益不同」**——这是连续量差异，widen 放宽区间就能容纳，**不需要空间条件分裂**。所以 widen 候选被接受（1 accept），split 候选不需要（认证谓词没被选为 separator）。
- 认证 IN/OUT 谓词要成为 separator，需要「**同一 forage 动作，认证 IN 时成功、认证 OUT 时失败**」的反例模式——即认证状态与结果相关。静态世界认证 IN 几乎恒等于 forage 成功（几何一致），认证状态不提供额外区分力。
- **C5 打乱对照不过**的根因相同：链全是无条件根边（when=()），打乱条件→outcome 配对不影响无条件链的预测（条件本来就没用）。

### 2.3 建设性出路（Stage4）

- **漂移世界**（换世界后资源位置变）：认证 IN 的旧主张在换世界后变 OUT，但代理若仍按旧认证 forage 会失败 ⇒ 「认证 IN（旧）→ forage 失败」反例 ⇒ 认证谓词成为区分成功/失败的 separator ⇒ 进入链条件。
- 这正是 **Stage4 非平稳世界链继承**的意义：认证链的有效期（1075 健全性）+ 漂移驱动的空间条件分裂（本轮缺口）合流，才是「因果推断与自迭代合流」的完整闭环。
- 本轮证明：**闭环装置（①③④+C4）已就绪，缺的是驱动空间谓词集成的漂移世界**（不是装置缺陷）。

## 3. 四件缺口状态（docs/1057 §6.2）

| 缺口 | 本轮状态 |
|---|---|
| ①哈希链锚点 | **验证通过**（C1：anchor 接 record_hash，verify+replay 过） |
| ②空间谓词 | **装置就绪未集成**（C2：谓词已注入词汇，但静态世界无驱动；需漂移世界） |
| ③fit-validation 切分 | **验证通过**（C3：fit/val 零泄漏） |
| ④序列化 | **验证通过**（C6：to_dict→from_dict→离线重判一致） |

## 4. 边界

1. **不判存活/健全性收益**（静态世界，本轮判 DEVICE 闭环）。
2. **空间谓词未集成是静态世界局限**，不是装置缺陷；需 Stage4 漂移世界驱动。
3. **不采纳、不改默认值、不触 src/**（纯 scripts 层 monkey-patch，src 字节不动）。
4. **C5 打乱对照不过是链全无条件根边的后果**，与 C2 同根因。

## 5. 对 RSI 合流的含义（只建议，不决定）

- **闭环装置已就绪**：CertTTLAgent 认证 → 哈希链锚点 → ChainLearner fit 归纳 → 候选 → val 独立验证 → accept/rollback → 序列化重放，全链路在 scripts 层跑通（①③④+C4）。这是 owner「因果推断与自迭代合流」的装置基础。
- **下一轮靶点（Stage4）**：在漂移世界（换世界）跑同一闭环，让认证 IN/OUT 成为区分 forage 成功/失败的空间条件，驱动 split 候选把认证谓词写入链条件（C2 过），并验证链继承的有效期（换世界截断重认）。
- **动 src/ 须 owner 指定单一 owner（blocking⑭）**：本轮纯 scripts 层 monkey-patch 验证了可行性，正式集成（把认证谓词写入 src/predicates.py、CertTTLAgent 接 JsonlEventLog）须 owner 拍板。

## 6. 产物与纪律自查

- 产物：`results/stage3c_loop_2203100_20261113.json`（gates + chain_summary + lives 100）+ `logs/stage3c_2203100/life_*.jsonl`（100 哈希链日志）+ 零漂移临时目录。
- 脚本：`scripts/stage3c_loop.py`、`scripts/stage3c_predicates.py`。本机单进程，AC922 未调用，未装依赖，耗时 12.16s。
- [x] 预注册先于执行；判词树冻结；src/ 字节不动（scripts 层 monkey-patch）
- [x] 四件门 + C4/C5/C0/零漂移；不利读数（C2/C5 不过）如实记
- [x] 不采纳、不改默认值、不触 src/；不删文件（日志只追加）
- [x] 日期真实；编号 1079 接续；gaps_considered 行首 none 格式合规