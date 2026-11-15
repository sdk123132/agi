# 1081 结果：Stage4 漂移闭环 —— 判词 `hash_chain_anchor_broken`；根因是 replay 对漂移世界的限制（哈希链锚点本身健全），认证谓词仍未集成，C4 闭环被大量反例驱动

- 真实日期：2026-11-13（本机时钟 16:0x–16:1x）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**Stage4 漂移闭环结果**（预注册 docs/1080 先落盘，后执行；硬规则 2）
- 上游：1078/1079（Stage3c 静态闭环：①③④+C4 就绪，②需漂移驱动）→ 1080（Stage4 预注册）→ 本文
- 带：**fit/val 带 2203500–2203699**（fit 60 + val 40，漂移 3 相位 × 100 步）+ 零漂移临时目录（band_chain 轴）
- 规模：100 命（每命 300 步三相位）+ 打乱对照 1 链 + C0 20 + 零漂移 5
- 判词：**`hash_chain_anchor_broken`**（docs/1080 §3 冻结判词树第 2 条命中）
- 产物：`results/stage4_drift_2203500_20261113.json` + `logs/stage4_2203500/life_*.jsonl`（拒绝覆盖，只追加）
- 代码：`scripts/stage4_drift_loop.py`（复用 stage3c_predicates + CertTTLAgent ttl3_eid + ChainLearner + multitrig1039_device.switch_phase）。src/、cert_ttl_agent.py 一字未改。

gaps_considered: none

本文逐条回收 docs/1080 预注册十项空隙：①核心张力论证——换世界后认证 amb 但 ents 记忆过期，forage 落空反例确实大量产生（C4 22accept+335rollback、链 13claim、journal 357）；②漂移装置——switch_phase 复用 multitrig1039（L1–L7 已验）；③空间谓词驱动——**C2 仍不过（cert_claims=[]）**，反例虽多但认证谓词没成 separator（§2 诊断）；④链继承有效期——C7 不过（无 cert_claim 故无跨相位 span）；⑤判别力——漂移反例多（C4 大量驱动）；⑥C5 打乱对照——**异常：真链 errors 1537 > 控制 173，真链反而更差**（漂移过拟合，§3）；⑦动 src/ 边界——纯 scripts 层；⑧双加载——viability_agi.*；⑨序列化——C6 过；⑩编号带号——1081 接续、带号已核空闲。**新增关键发现**：C1 红根因是 replay.py 对漂移世界的限制（从单一 world_seed 重建静态世界，换世界步对不上），哈希链 verify+anchor 本身健全（§2）。

---

## 0. 一句话结论

Stage4 漂移闭环判词 `hash_chain_anchor_broken`，但**根因不是哈希链锚点缺陷**：anchor_bad=[]（12734 锚点全解析）、verify_bad=[]（哈希链验证全过），红在 **replay_bad**——replay.py 从 reset 的单一 world_seed 重建静态世界，换世界后的步观测对不上（漂移世界日志的已知 replay 限制）。**C4 闭环被大量反例驱动（22 accept + 335 rollback，链 13 claim，journal 357）**，证明漂移确实产生反例。但 **C2 空间谓词仍未集成（cert_claims=[]）**、**C5 打乱对照异常（真链 errors 1537 > 控制 173，真链反而更差）**。这是诚实负结果：漂移驱动了闭环但认证谓词没成 separator，且因果链在漂移下过拟合 fit 世界。

---

## 1. 门

| 门 | 结果 |
|---|---|
| C0 默认分支逐位 | **PASS** |
| C1 哈希链锚点 | **RED**：anchor_bad=[]、verify_bad=[]，但 replay_bad（换世界命无法重放） |
| C2 空间谓词集成 | **RED**：cert_claims=[] |
| C3 fit-val 切分 | **PASS** |
| C4 候选→验证→回滚 | **PASS**：22 accept + 335 rollback |
| C5 打乱对照 | **RED**：real correct 5768 < control 7418（真链反而更差） |
| C6 序列化重放 | **PASS** |
| C7 跨相位继承 | **RED**：无 cert_claim 故无 span |
| G-zero-drift | PASS |

判词树：C0 过 → **C1 不过 ⇒ 第 2 条 `hash_chain_anchor_broken`**。

## 2. C1 根因诊断：replay 限制，非锚点缺陷

- **anchor_total=12734，anchor_bad=[]**：每个 claim 的 support/refutations anchor 都在日志中解析到对应 record_hash。
- **verify_bad=[]**：每条命的哈希链 verify() 全过（链首 0×64 → 逐步 SHA256 链接完整）。
- **replay_bad=[2203560...]**：replay.py 从 reset 记录的 world_seed 重建世界逐步重模拟，但**换世界后 env.config 被替换**，replay 用单一 world_seed 重建的静态世界与换世界后的真实观测对不上 ⇒ mismatch。
- **结论**：哈希链锚点机制（① 缺口）本身健全；红在 replay 对漂移世界的支持缺失。**修 replay 支持换世界（记录每相位 world_seed + 分段重放）属 src/ 改动，须 owner 指定单一 owner（blocking⑭）**。本轮 scripts 层不改 src，如实记 C1 红。

## 3. C2/C5 机制诊断：漂移驱动了闭环但谓词没集成

### 3.1 为什么 C2 仍不过

- 漂移确实产生大量反例（C4 357 journal），但链 13 claim **全无条件根边**（cert_claims=[]）。
- 反例被 **widen 候选吸收**（width 7115.5 极宽）：换世界后 forage 能量变化范围极大（吃到/落空/不同资源），widen 放宽区间即可容纳，**认证谓词的区分力被宽区间淹没**。
- §1 论证的「认证 IN→成功 vs amb→落空」反例模式存在，但 ChainLearner 的 widen 优先于 split（widen 候选先被接受），区间放宽后认证谓词不再能区分（区间已容纳所有结果）⇒ split 不需要。

### 3.2 C5 异常：真链过拟合

- 真链 errors 1537（coverage 7305）、控制链 errors 173（coverage 7591）。**真链反而更差**。
- 真链在 fit 世界归纳的宽区间主张，到 val 世界（不同种子）大量出错；控制链打乱条件→outcome 后归纳的链反而更保守泛化。
- 这是**漂移世界因果链学习的真实困难**：fit/val 都是漂移世界但种子不同，链学到的「动作→能量区间」跨种子不稳定。认证谓词若能集成（区分认证状态）本应改善泛化，但被 widen 淹没。

## 4. 边界

1. **C1 红是 replay 限制非锚点缺陷**（anchor+verify 健全）；修 replay 属 src/，owner 边界。
2. **认证谓词未集成**（widen 优先吸收反例）；需调整候选优先级或区间宽度上限（属机制设计，新预注册）。
3. **不判存活收益**；不采纳、不改默认值、不触 src/。
4. **C5 真链过拟合是漂移学习真实困难**，如实记。

## 5. 对 RSI 合流与架构的含义（只建议，不决定）

- **闭环装置在漂移下被反例驱动**（C4 22accept+335rollback）：自迭代闭环机制本身工作，这是架构「自迭代」部分的实证。
- **两个真问题暴露**：①replay 不支持漂移世界（哈希链可审计性在漂移下断裂，须修 src/replay.py，owner 边界）；②widen 优先吸收反例导致空间谓词无法集成（须调整候选机制，如限制 max_width 或 split 优先，新预注册）。
- **架构新颖性定位**：可作废认证因果链 + 非平稳自迭代的合流方向正确，但当前 ChainLearner 的 widen/split 机制与认证谓词的集成有张力——这是「没人做过」的路上必须解决的真问题，不是铺量。
- **下一轮靶点**：①scripts 层试 max_width 收紧（迫使 split 而非 widen）看认证谓词能否集成（新预注册，不改 src）；②replay 漂移支持建议写文档供 owner（src 边界）。

## 6. 产物与纪律自查

- 产物：`results/stage4_drift_2203500_20261113.json`（gates + chain_summary + lives 100）+ `logs/stage4_2203500/life_*.jsonl`（100 哈希链日志）+ 零漂移临时目录。
- 脚本：`scripts/stage4_drift_loop.py`。本机单进程，AC922 未调用，未装依赖，耗时 76.39s。
- [x] 预注册先于执行；判词树冻结；src/ 字节不动
- [x] 不利读数（C1/C2/C5/C7 红、真链过拟合）如实记；C1 根因诊断清楚（replay 限制非锚点缺陷）
- [x] 不采纳、不改默认值、不触 src/；不删文件
- [x] 日期真实；编号 1081 接续；gaps_considered 行首 none 格式合规