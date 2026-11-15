# 1097 结果：Stage8 方向 A 细粮余词汇 —— 判词 `stage8_fine_vocab_no_help`；两臂 errors 194 完全相同，词汇粒度非瓶颈

- 真实日期：2026-11-13（本机时钟 18:3x–18:4x）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**Stage8 方向 A 两臂对照结果**（预注册 docs/1096 先落盘，后执行；硬规则 2）
- 上游：1094/1095（过拟合根因：forage 占 98.2%，链没学到资源剩余决定增益）→ 1096（方向 A 预注册）→ 本文
- 带：**fit/val 带 2205100–2205199**（fit 60 + val 40，漂移 3 相位 × 100 步）+ 零漂移临时目录（band_chain 轴）
- 规模：200 命（两臂 × 100，每命 300 步三相位）+ C0 20 + 零漂移 5
- 判词：**`stage8_fine_vocab_no_help`**（docs/1096 §3 冻结判词树第 5 条命中）
- 产物：`results/stage8_fine_vocab_2205100_20261113.json` + `logs/stage8_2205100/{coarse,fine}/life_*.jsonl`（拒绝覆盖，只追加）
- 代码：`scripts/stage8_fine_remaining_vocab.py`（scripts 层 monkey-patch 细粮余谓词，src 字节不动）。src/、cert_ttl_agent.py 一字未改。

gaps_considered: none

本文逐条回收 docs/1096 预注册十项空隙：①根因依据——1095 forage 占 98.2%；②方向 A 假设——细粮余 bin 让链区分资源剩余降 errors；③两臂对照——粗 vs 细同种子；④判别力——**两臂 errors194/forage161 完全相同，细词汇无效**；⑤覆盖代价——C3 过（覆盖相同）；⑥C0 过；⑦可重放——C1 过；⑧动 src/ 边界——scripts monkey-patch；⑨零漂移过；⑩编号带号——1097 接续、带号已核空闲。**关键负结果**：细粮余词汇无效，词汇粒度非瓶颈；本带 coarse errors 仅 194（vs Stage6 2200），种子依赖。

---

## 0. 一句话结论

Stage8 方向 A 判词 `stage8_fine_vocab_no_help`：**细粮余词汇（5/15/30/50 bin）无效**——两臂 errors **194/194 完全相同**、forage errors 161/161、correct 8709/8709、coverage 8903/8903，细词汇只多 1 claim（9 vs 8）但无实际区分效果。**词汇粒度不是过拟合瓶颈**。注意本带 coarse errors 仅 194（远低于 Stage6 2200），说明本带种子 forage 预测本来较准，细 bin 无改进空间。这是诚实负结果：方向 A 关闭，过拟合根因虽指向资源剩余但细化词汇不解决。

---

## 1. 门

| 门 | 结果 |
|---|---|
| C0 默认分支逐位 | **PASS** |
| C1 两臂可重放 | **PASS** |
| C2 fine forage errors < coarse | **RED**：161 = 161（无改进） |
| C3 覆盖不塌 | **PASS**：8709 = 8709 |
| G-zero-drift | **PASS** |

判词树：C0/C1 过 → C2 不过 ⇒ **第 5 条 `stage8_fine_vocab_no_help`**。

## 2. 两臂对比（细词汇无效）

| 指标 | coarse（粗粮余） | fine（细粮余） |
|---|---:|---:|
| errors | 194 | 194 |
| coverage | 8903 | 8903 |
| correct | 8709 | 8709 |
| forage errors | 161 | 161 |
| forage coverage | 3367 | 3367 |
| width | 10034.5 | 10032.5 |
| claims | 8 | 9 |

**两臂几乎逐位相同**。细粮余 bin 加入后链多 1 claim，但 errors/coverage 完全不变 ⇒ 细 bin 没被有效用于区分 forage 增益。

## 3. 诊断：为什么细词汇无效

- **本带 coarse errors 仅 194**（Stage6 是 2200）：本带种子（2205100）的 forage 预测本来较准，过拟合轻，细 bin 无改进空间。**过拟合程度种子依赖**（与 1093 相位局部化种子依赖一致）。
- **细 bin 没被链有效利用**：即使有细粮余 bin，链的 split 候选在 val 上不优于现链（revise 回滚），细 bin 没进入有效 claim。可能原因：forage 增益还受油箱余量影响（min 三者），单细化粮余不够；或链的区间预测语义本身不适合 forage 连续增益。
- **词汇粒度非瓶颈**：方向 A 假设（细 bin 区分资源剩余降 errors）被否证。

## 4. 边界

1. **方向 A 关闭**（细词汇无效，单带负结果）。
2. **过拟合根因仍指向资源剩余**（1095），但细化词汇不解决；可能需方向 B（forage 增益建模为资源剩余函数）或方向 C（接受不可精确预测，改判「增益>0」）。
3. **过拟合程度种子依赖**：本带 errors194 vs Stage6 2200，跨带差异大；单带改进判决须谨慎（硬规则3）。
4. **不判存活收益**；不采纳、不改默认值、不触 src/。

## 5. 对架构的含义（owner 北极星）

- **负结果的价值**：方向 A（细词汇）关闭，排除一个假设。过拟合不是词汇粒度问题，可能是 forage 增益的区间预测语义本身不适合（连续量 min 三者）。
- **下一轮靶点**：方向 C（接受 forage 不可精确预测，改判「增益>0」即吃到/没吃到）可能更根本——forage 的具体增益值依赖隐藏资源剩余分布，但「是否吃到」是可预测的。这是判据语义调整，scripts 层可试。
- **论文素材**：方向 A 负结果 + 过拟合种子依赖是诚实科学记录；方向 b 三带确立（1089）仍是核心稳健贡献。

## 6. 产物与纪律自查

- 产物：`results/stage8_fine_vocab_2205100_20261113.json`（gates + 两臂 score + forage）+ `logs/stage8_2205100/{coarse,fine}/life_*.jsonl`（200 哈希链日志）+ 零漂移临时目录。
- 脚本：`scripts/stage8_fine_remaining_vocab.py`。本机单进程，AC922 未调用，未装依赖，耗时 168.32s。
- [x] 预注册先于执行；判词树冻结；src/ 字节不动（monkey-patch）
- [x] 两臂对照；负结果如实判 no_help；种子依赖如实记
- [x] 不采纳、不改默认值、不触 src/；不删文件
- [x] 日期真实；编号 1097 接续；gaps_considered 行首 none 格式合规