# docs/1216 — 预注册：violating_anchor_age 字段补丁（锚龄不可判 → 可判，零新带装置升级）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 14:2x；落盘前已验 `docs/1216_*` 唯一，游标 1215）
- 线：chain（因果认证线，T5 装置升级）
- 性质：**scripts 层审计字段补丁 + 已消耗带重跑**。不改 src/（cert_ttl_agent / causal_cert_v06 / stage2 装置均在 scripts 层）；不改基线、不改默认值、**零新带**（复用已消耗带 2200040）。
- 授权：owner 本会话直接确认放权生效；本补丁 scripts 层本就在既有授权内。
- 前置：W4 TTL 审计 `inbox/glm_audit_ttl_inheritance_20261113.md` §2.5.2（5 例 L≤1 违例 seeds 13/38/30/32/40，ttl3 结构性不保证，锚龄不可判）、攻坚任务书 T5.3（一行装置升级规格）、`scripts/stage2_v06_survival.py` audit()、`scripts/causal_cert_v06.py`（claim.anchors 带 step）。
- 装置：`scripts/stage2_anchor_age_patch.py`（新建，复用 stage2_v06_survival 引擎 + audit 加锚龄字段）；产物 `results/stage2_anchor_age_2200040_20261114.json`。

## 1. 问题（W4 §2.5.2 的「不可判」）

W4 审计发现：stage2 D6 采样到 5 例 **L≤1 违例**（换世界后延迟 L=step−w ≤1），ttl3 对它们**结构性不保证**（锚龄可 <3，TTL 过期机制够不着）。但**现有产物 violations_sample 只记 {step, eid, claim, d_true}，无锚点步 a** ⇒ 锚龄（s−a）**无法离线重算** ⇒ 「这些违例的锚龄到底多小、ttl3 是否真的够不着」**不可判**。

**本轮唯一任务**：给 audit() 加 `violating_anchor_age` 字段（记录违例时所用锚龄），重跑已消耗带 2200040，把「不可判」变「可判」。**这是装置升级，不是新机制候选**——不改代理决策行为，只加审计测量。

## 2. 可行性核验（先核实数据，不假设）

**已只读核实**：
- `results/stage2_v06_2200040_20261113.json` per_life.violations_sample 字段 = {step, eid, claim, d_true}，**无锚点步** ⇒ 离线不可算锚龄（确认 W4「不可判」根源）。
- `scripts/causal_cert_v06.py` act()：layer C 的 claim 带 `anchors = reg_in.anchors`，每个 anchor 含 `step`（bite_landed / visibility_flip 锚点）⇒ **锚龄可算**：violating_anchor_age = c["step"] − anchor["step"]。
- 33 命有违例（n_violations>0），违例样本可取锚龄。

## 3. 装置（复用 stage2 引擎，只加审计字段）

- 世界：`multitrig1039_device.transfer_world(fam, pseed(s, phase))`，BAND=2200040（**已消耗，零新带**），STRIDE=60，N=60，FAMS=['sparse_8','sparse_short6']，STATIC_FAM='source'，TOTAL=300。
- 代理：CausalCertV06Agent（D6/D6r 臂）+ v015 对照（与 stage2 同）。
- **audit() 补丁**：违例记录增 `anchor_age_min` / `anchor_age_max` / `n_anchors`：
  - 从 claim 的 anchors（reg_in.anchors）取各 anchor["step"]；
  - anchor_age = c["step"] − anchor["step"]（≥0）；
  - 记 min/max（最年轻/最老锚点）与锚点数。无 anchors 的 claim 记 anchor_age=None（如实）。
- workers ≤ 4；按 `(arm, family, s)` 排序归约（硬规则 5）；affinity=0xFFFF、BelowNormal。

### 3.1 装置自检（硬门）

- **A1（行为不变）**：补丁只加审计字段，**不改代理决策** ⇒ 重跑 per_life 的 alive/steps/meals/n_violations 必须**逐位复现** stage2_v06_2200040 档案（同带同种子）。FAIL ⇒ 补丁污染了行为，停手。
- **A2（锚龄可得）**：有 anchors 的违例占比 ≥ 50%（否则多数违例无锚点，锚龄仍不可判，落地板分支）。
- **A3（非全零）**：anchor_age 分布非全 0（若全 0 说明锚点步=违例步，装置异常）。

## 4. 判据（先写死，执行前落盘；完全划分）

主问题：W4 的 5 例 L≤1 违例（及全部违例），锚龄分布如何？ttl3 是否够得着？

令违例锚龄 min 分布（每违例取最年轻锚点 anchor_age_min）。

- **V1「ttl3 够得着（锚龄≥3 主导）」**：≥80% 违例 anchor_age_min ≥ 3 ⇒ ttl3 过期机制可覆盖多数违例，W4「结构性不保证」收窄为「少数短锚龄违例」。
- **V2「ttl3 够不着（短锚龄主导）」**：≥50% 违例 anchor_age_min < 3 ⇒ ttl3 对多数违例结构性无效，W4 担忧实证成立，须 epoch 驱动作废（T4 Ring1）补位。
- **V3「混合/不确定」**：介于两者之间 ⇒ 如实记分布，不声称单一结论。
- **V4「地板/装置失败」**：A1/A2/A3 任一不过 ⇒ 不出锚龄结论，只记装置状态。

**完全划分**：A 门过 ⇒ 按短锚龄占比落 V1/V2/V3；A 门不过 ⇒ V4。确认分支可达（锚龄是确定性测量）。

## 5. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：本轮是**测量装置升级**（锚龄从不可判变可判），判据是锚龄分布占比，分辨率=精确计数。n=60×2 族×多臂，违例 33+ 命，足够刻画分布。
- **地板效应**：A2（有锚点违例≥50%）+ A3（非全零）硬门 + V4 分支。
- **先验与真值距离**：锚龄 = 步号差（确定性，零拟合）；truth 只用于违例判定（与 stage2 同口径），不喂代理决策。

**制度补丁六条**：
1. **确认分支可达**：V1/V2 按占比可达，V3/V4 兜底。✓
2. **分母非零**：占比分母=违例数>0（A2 保证）；无除零。✓
3. **变异集无恒保守扰动**：本轮无变异集（纯审计测量），补丁不改行为（A1 验证）。✓
4. **口径无自加约束**：锚龄用 stage2 同口径违例判定，不偷加约束。✓
5. **oracle 天花板先核被支配**：本轮无 oracle 判据（锚龄测量非 headroom），不适用。✓
6. **headline 不超证据**：锚龄可判 ≠ ttl3 有效性结论（须按分布判）；装置升级 ≠ 新机制增益；零新带复用已消耗带。✓

## 6. 边界

- **不改 src/**（装置均 scripts 层）、不改基线、不改默认值、不动 v0.11/v0.14/v0.15。
- **不改** stage2_v06_survival.py / causal_cert_v06.py / W4 原文（硬规则 4）；新建补丁脚本，原装置不动。
- **零新带**：复用已消耗带 2200040（重跑加字段，不消耗新带）。
- **A1 行为不变是硬门**：补丁若改变代理行为则停手（审计字段不得污染决策）。
- 资源：内存 9.94GB（≥8 ⇒ workers=4）、affinity=0xFFFF、BelowNormal；外部进程未碰。