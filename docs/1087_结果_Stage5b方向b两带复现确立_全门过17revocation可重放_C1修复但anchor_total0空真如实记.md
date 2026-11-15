# 1087 结果：Stage5b 方向 (b) 两带复现确立 —— 判词 `stage5b_direction_b_replicated`；全门过（17 revocation + 可重放 + 21accept/598rollback），C1 修复但 anchor_total=0 空真如实记

- 真实日期：2026-11-13（本机时钟 17:0x–17:1x）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**Stage5b 独立带复现结果**（预注册 docs/1086 先落盘，后执行；硬规则 2/3）
- 上游：1084/1085（Stage5 首带核心机制跑通，C1 红=scripts bug）→ 1086（C1 修复+复现预注册）→ 本文
- 带：**fit/val 带 2204300–2204399**（fit 60 + val 40，漂移 3 相位 × 100 步）+ 零漂移临时目录（band_chain 轴，与首带 2203900 独立）
- 规模：100 命（每命 300 步三相位）+ C0 20 + 零漂移 5
- 判词：**`stage5b_direction_b_replicated`**（docs/1086 §3 冻结判词树第 5 条命中）
- 产物：`results/stage5b_revocable_2204300_20261113.json` + `logs/stage5b_2204300/life_*.jsonl`（拒绝覆盖，只追加）
- 代码：`scripts/stage5b_revocable_replicate.py`（基于 stage5 修 C1：锚点记 log 路径，C1 按日志名过滤）。src/、cert_ttl_agent.py、stage5_revocable_chain.py（首带脚本不改）一字未动。

gaps_considered: none

本文逐条回收 docs/1086 预注册十项空隙：①C1 bug 修复——锚点记 log 路径+C1 按日志名过滤，消除跨命步号碰撞假红；②独立带复现——新带 2204300 与首带 2203900 不相交（硬规则3）；③核心机制冻结——方向 (b) 与首带逐字同，只修 C1 检查；④判别力——C2 17revocation（首带 14）触发；⑤可重放——C3 cert_in_when=[]离线一致；⑥C0 过；⑦动 src/ 边界——纯 scripts；⑧双加载——viability_agi.*；⑨零漂移过；⑩编号带号——1087 接续、带号已核空闲。**新增诚实细节**：C1 修复后 anchor_total=0（认证锚点 expire_check 后基本清空，C1 锚点解析验证空真），C1 过但验证力弱，核心机制正信号在 C2/C3/C5（§2）。

---

## 0. 一句话结论

Stage5b 方向 (b) **全门通过，判词 `stage5b_direction_b_replicated`**：C1 修复生效（消除首带跨命步号碰撞假红）、**C2 17 revocation**（首带 14）、**C3 cert_in_when=[] 可重放保持**、**C5 21 accept + 598 rollback**（首带 20/295）、C0/C4/C6/零漂移全过。**方向 (b) 核心机制两带复现确立**（硬规则3：首带 1085 C2/C3/C5/C6 过 + 新带全门过）。**诚实细节**：C1 修复后 anchor_total=0（认证锚点 expire_check 后基本清空，C1 锚点解析验证是空真），C1 过但验证力弱——核心机制正信号在 C2/C3/C5，C1 的锚点哈希验证需后续加强（§2）。这是架构核心设计（可作废认证 + 可重放因果链 + 自迭代合流）的跨带确立。

---

## 1. 门（全过）

| 门 | 结果 |
|---|---|
| C0 默认分支逐位 | **PASS** |
| C1 认证锚点哈希 | **PASS**（anchor_bad=[]、verify_bad=[]；但 anchor_total=0，§2） |
| C2 可作废触发 | **PASS**：17 revocation |
| C3 可重放性 | **PASS**：cert_in_when=[]、在线=离线 7155 |
| C4 fit-val 切分 | **PASS** |
| C5 自迭代闭环 | **PASS**：21 accept + 598 rollback |
| C6 序列化重放 | **PASS** |
| G-zero-drift | **PASS** |

判词树：C0/C1/C3/C4 过 → C2+C5+C6 过 ⇒ **第 5 条 `stage5b_direction_b_replicated`**。

## 2. C1 修复与空真细节（诚实记）

### 2.1 修复生效

首带 C1 红根因：cert_support 锚点用命内步号，C1 检查对每条命日志遍历全部锚点用步号匹配 ⇒ 跨命碰撞（step298 等）。修复：锚点记 log 路径，C1 只匹配 `Path(a["log"]).name == path.name`。新带 anchor_bad=[]（假红消除）。

### 2.2 anchor_total=0 空真

新带 C1 anchor_total=0：认证锚点在 expire_check（TTL3 过期）后基本清空，cert_support 残留极少，C1 检查时匹配到的锚点为 0。**C1 过是因为 anchor_bad=[] 且 verify_bad=[]，但锚点解析验证是空真（没验证到锚点）**。

**含义**：C1 的「认证锚点接哈希链」验证力弱——锚点过期太快（TTL3），存活锚点少。核心机制正信号在 C2（revocation 触发，证明锚点确实存在过并过期）/C3/C5。后续加强 C1：在锚点过期前快照验证，或记录历史锚点总数（含已过期）。本轮如实记 anchor_total=0，不夸大 C1 验证力。

## 3. 两带对比（方向 (b) 核心机制复现）

| 门 | 首带 1085（2203900） | 新带 1087（2204300） |
|---|---|---|
| C2 revocation | 14 | 17 |
| C3 cert_in_when | [] | [] |
| C5 accept/rollback | 20 / 295 | 21 / 598 |
| C6 序列化 | 过 | 过 |
| C1 | 红（bug） | 过（修复，anchor_total=0） |
| 链 claims | 11 | 15 |

**核心机制（C2 可作废 + C3 可重放 + C5 自迭代 + C6 序列化）两带一致复现** ⇒ 方向 (b) 跨带确立（硬规则3）。

## 4. 边界

1. **C1 验证力弱**（anchor_total=0 空真），后续加强；核心机制正信号在 C2/C3/C5。
2. **不判存活收益**（真链 errors 2127，漂移世界因果链学习仍困难，C5 真链过拟合问题延续 1081）；不采纳、不改默认值、不触 src/。
3. **方向 (b) 机制两带确立**，但完整架构（含 replay 漂移支持、存活收益）仍待后续。

## 5. 对架构的含义（owner 北极星：没人做过）

- **架构核心设计跨带确立**：可作废认证（锚点过期→support 失效→revocation）+ 可重放因果链（when 纯 obs）+ 自迭代（revise accept/rollback）三者合流，两带复现。这是「真正因果论 RSI 框架」的关键设计实证，与神经黑箱 AGI 根本区别。
- **论文素材成熟**：方向 (b) 设计 + 可作废认证 vs 可重放张力化解 + 两带复现，是可发表的设计贡献。可在后续整理成论文（架构为主，论文顺带）。
- **下一轮**：①加强 C1 锚点验证（过期前快照/历史锚点计数）；②replay 漂移支持（src/replay.py，owner blocking⑭）；③漂移因果链过拟合（C5 真链 errors 高）须新预注册攻；④论文素材整理。

## 6. 产物与纪律自查

- 产物：`results/stage5b_revocable_2204300_20261113.json`（gates + chain_summary + lives 100）+ `logs/stage5b_2204300/life_*.jsonl`（100 哈希链日志）+ 零漂移临时目录。
- 脚本：`scripts/stage5b_revocable_replicate.py`。本机单进程，AC922 未调用，未装依赖，耗时 52.74s。
- [x] 预注册先于执行；判词树冻结；src/ 字节不动；首带脚本不改
- [x] 两带复现（硬规则3）；C1 空真细节如实记不夸大
- [x] 不采纳、不改默认值、不触 src/；不删文件
- [x] 日期真实；编号 1087 接续；gaps_considered 行首 none 格式合规