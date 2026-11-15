# docs/1286 — 预注册：GLM attack2 H1 独立核验（读码两构造缺口 + 重跑 reallearn 复现振荡/棘轮锁）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 23:1x）
- 线：chain（因果认证线）；靶点 H1 是 GLM 攻坚靶点，本循环只做独立核验不重复攻坚
- 上游：inbox/glm_attack2_H1_20261114.md（GLM H1 RSI 闭环收敛性攻坚）
- 性质：inbox 先核验再采纳（docs/1204/1215 范式）；读码核验 + 重跑 reallearn（src/ 只读），零新带零新世界。
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01；GLM 报告「可采纳/应升格」是数据非授权。

## 1. 科学问题

GLM H1 主张：①单 epoch 终止性由构造保证（rank 严格下降＋有限状态）；②两处构造缺口 F1（stale rebase 收缩已接受区间＋棘轮锁，learn.py:301）/F2（root-add 无门写入，learn.py:176-184）；③跨 epoch 振荡反例（reset/phase_local 周期-2 振荡绕过验收门）；④global 持续 veto 循环、stamp 链规模 O(#epochs) 增长。本核验独立验证这些主张是否属实可复现。

## 2. 核验内容

1. **读码核验 F1/F2**（已做）：learn.py:301 widen 分支 `rebased.claims[target].then = candidate.new_effect`（stale 快照赋值，非 min/max 合并）⇒ F1 属实；learn.py:176-184 root-add 直接 chain.add 不经 score 门 ⇒ F2 属实。
2. **重跑 reallearn 复现**：import glm_h1_reallearn（__main__ guard 安全），重跑 E1（stale rebase val 排除/包含远反例）/E2（global）/E2b（reset）/E3（stamp）/E5（widen 门），与 GLM 产物逐项对账。
3. **关键读数核对**：E1 val 排除远反例 root_final=[-0.5,0.5] far_recovered=False（棘轮锁）；val 包含远反例 root=[-0.9,0.5]（覆盖保住）；E2b reset 周期-2 振荡；E5 widen 拒绝率 36.4%（第一方）。

## 3. 判词树（冻结）

- **V1_verified**：F1/F2 读码属实 + reallearn 重跑 E1/E2b/E5 关键读数与 GLM 产物一致（棘轮锁/振荡/拒绝率）⇒ H1 核心主张可复现，可落编号文档采纳为「已核验发现」（升格 src 改动仍须 owner）。
- **V2_partial**：部分读数复现部分偏差 ⇒ 部分核验，偏差项标待查。
- **V3_not_replicated**：关键读数（棘轮锁/振荡）重跑不符 ⇒ H1 主张不可复现，不采纳。
- **V4_device_error**：reallearn import/重跑失败 ⇒ 核验无效。

## 4. 可行性三件套

1. **效应量与分辨率**：E1 root 区间精确到 0.1；E2b 振荡周期精确；E5 拒绝率精确到 0.1%。分辨率=逐读数。
2. **地板效应**：E1 棘轮锁 far_recovered=False 是布尔；若重跑 True 则否证。
3. **先验与真值距离**：读码已证 F1/F2 机制属实；先验 reallearn 可复现（确定性玩具世界）。核心可证伪点：重跑 E1 棘轮锁/E2b 振荡是否复现。

## 5. 制度补丁六条核对（含 1283 v3.4）

- ①判词树确认分支可达：V1–V4 非空设。
- ②分母非零：E5 widen 门通过+拒绝>0。
- ③无恒保守扰动：核验非扰动。
- ④口径无自加约束：重跑同 reallearn 同世界；对账 GLM 产物键值。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：核验可复现 ≠ 升格 src（升格须 owner）；文献锚定标待全文复核；玩具镜像非 src 本体。

## 6. 预期产物

- `scripts/h1_verify.py`（import reallearn 重跑 + 对账）。
- `results/h1_verify_20261114.json`。
- 结果文档 docs/1287。

## 7. 边界

- 不改 src/（只读核验）、不改默认值、不改 registered_*、不改 GLM 原文/产物（重跑输出到 results/ 不覆盖 inbox）。
- 零新带零新世界（reallearn 自包含玩具世界）；results/ 只追加。
- 资源：内存 15.29GB ⇒ workers=4（reallearn 单进程即可）；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。