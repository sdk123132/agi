# 1078 预注册：Stage3c 认证链接回 ChainLearner 闭环最小原型 —— 四件验证（chain 线）

- 真实日期：2026-11-13（本机时钟 15:4x 落盘，先于任何执行）
- 线：**chain**（因果认证 / RSI 合流；两线交替，上轮主线，本轮 chain）
- 类型：预注册（硬规则 2：本文落盘后才写代码跑实验；冷却已废除）
- 上游：1074/1075（ttl3_eid 健全性两带确立）→ 本文（Stage3c 把已健全认证链接回 ChainLearner 候选→独立验证→回滚闭环）
- 带：**fit/val 带 2203100–2203199**（100 种子：fit 60 + val 40，静态 make_world，horizon 100）+ 零漂移重跑用同带。开轮前已用 Python 精确核验：results 顶层 json 对 2203100–2203499 整数种子 non-hash=0。**band_chain 轴**。
- 规模：100 命（fit 60 + val 40）+ 打乱对照 1 链 + C0 默认分支逐位 20 + 零漂移 5。
- 代码：**scripts 层新原型** `scripts/stage3c_loop.py` + 空间谓词扩展 `scripts/stage3c_predicates.py`（不改 src/）。复用 CertTTLAgent（cert_ttl_agent.py 不改）、ChainLearner/ChainObserver/JsonlEventLog/replay/score_chain（src/ 只读 import）。src/、curiosity_exploration.py、registered_*、信任根一字不动。
- 产物：`results/stage3c_loop_2203100_20261113.json` + `logs/stage3c_2203100/life_*.jsonl`（拒绝覆盖，只追加）。

gaps_considered: none

本轮未引用 forward claims registry 的 claim ID（用 none）；十项空隙分析如下（硬规则2 可行性预检配套）：①四件缺口现状——勘察确认①哈希链锚点（Anchor 含 record_hash，ChainObserver 已接）③fit-val 切分（ChainObserver role + chain_certify 先采 val）④序列化（learner.to_dict/chain.from_dict）基础设施已有；真缺口=②空间 IN/OUT 认证谓词（predicates.REGISTRY 无认证谓词）+ 把 CertTTLAgent 认证主张接入链；②合流点设计——ChainLearner 学「动作→能量变化」因果链，认证 IN/OUT 作为空间谓词加入条件词汇，链学「认证 IN 条件下 forage→正能量」，认证 anchor 接哈希链；③动 src/ 边界——本轮纯 scripts 层（谓词扩展用 scripts 层注册表副本，不改 src/predicates.py），动 src/ 须 owner（blocking⑭）；④判别力——静态世界 forage 因果链可能无违例（无漂移），本轮判 DEVICE 闭环跑通不判存活/健全性收益；⑤C4 接受+回滚——须 fit 世界产生反例驱动候选、val 世界裁决，静态世界反例可能少，若 C4 无 accept/rollback 如实记 device_loop_incomplete；⑥打乱对照——C5 打乱条件→ outcome 配对后链预测应变差（反恒真）；⑦零漂移——同种子重跑逐位；⑧双加载——统一 viability_agi.*（blocking⑯）；⑨序列化重放——chain JSON + 日志离线重算 judgment（D6）；⑩编号带号——1078/1079 接续 docs_cursor=1077，带号已核空闲。

---

## 1. 背景与本轮唯一问题

1075 确立 ttl3_eid 认证健全性（两带两族 0 违例）。owner 核心诉求「因果推断与自迭代合流」要求把认证链接回 ChainLearner 的候选→独立验证→回滚闭环（docs/927 C4）。勘察（docs/1057 §6.2）确认四件缺口中①③④基础设施已有，真缺口是②空间认证谓词 + 认证主张接链。本轮唯一问题：

> **能否在 scripts 层建最小原型，把 CertTTLAgent 的认证 IN/OUT 作为空间谓词接入 ChainLearner，跑通「fit 归纳→候选→val 独立验证→接受/回滚」闭环，并验证四件（哈希链锚点可回放/空间谓词/fit-val 切分/序列化重放）？**

## 2. 原型设计（冻结）

**空间谓词扩展**（scripts/stage3c_predicates.py）：复制 src/predicates.REGISTRY 到 scripts 层字典，新增认证谓词 `认证IN`/`认证OUT`（读 CertTTLAgent 当前步对最近资源的认证主张，只读代理自身认证状态，不读世界真值）。通过 ChainLearner(vocabulary=自定义谓词名列表) 注入（ChainLearner 接受 Iterable[str] 自定义词汇，predicates.holds 查 REGISTRY——**需 scripts 层 monkey-patch predicates.REGISTRY 加入认证谓词，或用自定义 holds**；本轮用 scripts 层注册表副本 + 包装 holds，不改 src/）。

**闭环运行**（scripts/stage3c_loop.py，参照 chain_certify.py）：
- val 世界先采（40 种子，role=validation），fit 世界后跑（60 种子，role=fit，每世界后 revise）。
- 每命用 CertTTLAgent（ttl3_eid 健全配置）跑 make_world，JsonlEventLog 记录，ChainObserver 把带 record_hash 的 Transition 喂 learner。
- 认证谓词在每步读代理认证状态注入 Transition.pre 的可观测条件。

**四件验证门**：
- **C1 哈希链锚点**：每 claim 的 support/refutations anchor 在日志中解析、log.verify() 过、replay() 过。
- **C2 空间谓词**：链中至少 1 个 claim 的 when 含认证谓词（认证IN/OUT），且该谓词只读代理认证状态。
- **C3 fit-val 切分**：val 世界 transition 只入 validation 不入 evidence；fit 只入 evidence。
- **C4 候选→验证→回滚**：revise journal 含 ≥1 accept 且 ≥1 rollback（若静态世界无反例则如实记 incomplete）。
- **C5 打乱对照**：打乱条件→outcome 配对的控制链预测正确率 < 真链（反恒真）。
- **C6 序列化重放**：learner.to_dict() → JSON → chain.from_dict 重建 → 离线 score_chain 与在线一致（D6）。
- **C0 默认分支逐位**：CertTTLAgent certify_constraint=False vs v015，20 种子。
- **零漂移**：5 种子重跑逐位。

## 3. 判词树（冻结，首个命中即判，无事后自由度）

1. C0 不过 ⇒ `default_branch_drift_refuted`。
2. C1 不过（锚点/verify/replay 失败）⇒ `hash_chain_anchor_broken`。
3. C3 不过（fit/val 泄漏）⇒ `fit_val_split_leak`。
4. C6 不过（序列化重放不一致）⇒ `serialization_replay_broken`。
5. C2 不过（链无认证谓词）⇒ `spatial_predicate_not_integrated`。
6. **C1/C2/C3/C6 全过 + C4 有 accept+rollback + C5 打乱对照成立** ⇒ **`stage3c_loop_closed`**（四件齐备，闭环跑通）。
7. C1/C2/C3/C6 全过但 C4 无 accept/rollback（静态世界无反例）⇒ **`stage3c_device_ready_loop_unexercised`**（装置就绪但闭环未被反例驱动，如实记；须漂移世界驱动 C4，下一轮）。
8. C5 不过（打乱对照不成立）⇒ `control_not_discriminative`。

**边界**：本轮判 DEVICE 闭环，不判存活/健全性收益（静态世界）；不采纳、不改默认值、不触 src/。判词 7 是建设性负结果（装置就绪但需漂移世界驱动闭环）。

## 4. 可行性预检三件套（硬规则 2）

1. **效应量与分辨率**：端点是 DEVICE 门（C1–C6 通过/失败），非均值差。100 命（fit 60 + val 40）足以产生因果链与反例（chain_certify 先例 fit/val 各几十世界即跑通 C4）。
2. **地板效应**：静态世界 forage 因果链可能反例少（C4 风险），判词树第 7 条覆盖此情形（device_ready_loop_unexercised），不冒进判闭环跑通。
3. **先验与真值距离**：四件基础设施已有（勘察确认），本轮增量是空间谓词 + 认证接链；CertTTLAgent 健全配置已确立（1075），认证主张可信。

## 5. 资源与纪律

- 本机 workers=6（闭环单进程顺序跑 fit/val，参照 chain_certify），AC922 永久禁用，禁装依赖；纯 CPU。
- results/ 只追加；logs/ 新建子目录；src/ 与 registered_* 与信任根一字不动；cert_ttl_agent.py 不改；新机制默认关闭。
- 日期诚实：真实本机日期 2026-11-13，禁未来日期。
- 不采纳基线、不改默认值、不删文件、不外发；动 src/ 须 owner（blocking⑭），本轮纯 scripts 层。
- **防重叠**：本循环两线唯一写入者；开跑前 running 写上，收口清掉。

## 6. 执行清单（落盘后按序）

1. 写 `scripts/stage3c_predicates.py`（scripts 层谓词注册表副本 + 认证 IN/OUT 谓词 + 包装 holds）。
2. 写 `scripts/stage3c_loop.py`（闭环运行 + 四件门 + 判词树 + 序列化）。
3. 设 running；冒烟单种子跑通。
4. 全量执行。
5. 写结果文档 1079（判词 + 四件门读数 + 不利事实）。
6. 更新 auto-state（docs_cursor/band_chain/next_chain/last_run/running 清）+ run_all_gates --strict + 追加当日日志。