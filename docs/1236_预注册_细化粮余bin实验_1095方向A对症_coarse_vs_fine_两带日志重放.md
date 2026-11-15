# docs/1236 — 预注册：细化粮余 bin 实验（1095 方向 A 对症，coarse vs fine，两带日志重放）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 16:5x；落盘前已验 `docs/1236_*` 唯一，游标 1235）
- 线：chain（因果认证线）
- 性质：**scripts 层对照实验**（REGISTRY 运行时注入细化谓词 + 自定义 vocabulary，src/ 不改）。两带日志重放（零新世界），不改基线、不改默认值。
- 授权：owner 本会话直接确认放权生效；scripts 层实验本就在既有授权内。
- 前置：docs/1095（过拟合根因 forage 没学资源剩余）、1233（97% 反例无候选丢弃，粮余 bin 粗 99.45% 无分离力，方向 A 对症）、Stage6/6b 两带日志（2204700/2204900 global 各 100 logs）。
- 装置：`scripts/fine_grain_bin_experiment.py`（新建）；产物 `results/fine_grain_bin_20261114.json`。

## 1. 问题（1233 真根因的对症改进）

1233 证过拟合真根因＝粮余 bin 粗（仅 10/20 两档），同 bin 内资源剩余变化（75→50 都≥20）无分离力 ⇒ 97% 反例 cut=0 被丢弃 ⇒ 链固化错误区间。**1095 方向 A（细化粮余 bin）对症**：更细的 bin 让同 bin 内剩余变化被区分 ⇒ cut>0 ⇒ 分裂可学习。

**本轮验证**：细化粮余 bin 是否真降 forage errors（1233 诊断 ≠ 改进有效，须实验证明）。

## 2. 装置（两臂对照，两带日志重放）

- **数据**：Stage6（2204700）+ Stage6b（2204900）global 臂日志（各 100 logs，fit 60 + val 40），transitions_from_log 重建（零新世界，复用已消耗带）。
- **两臂**（同日志，唯一变量＝粮余词汇粒度）：
  - **coarse**：原 full 词汇（粮余低于10/20、不低于10/20，4 个粮余谓词）。
  - **fine**：full 词汇 + 细化粮余 bin。注入新谓词到 P.REGISTRY（运行时，src 不改）：粮余低于5/15/30/45/60、粮余不低于5/15/30/45/60（10 个新谓词，cut 点 5/15/30/45/60）。fine vocabulary = full + 10 新谓词。
- **协议**（stage6 同）：val 先 held-out，fit 按 anchor.log 分组 revise。
- **端点**：score_chain errors/coverage/width（val），**forage errors**（主端点，1095/1233），按臂按带。
- workers ≤ 4（内存 9.57GB）；affinity=0xFFFF、BelowNormal。

## 3. 判据（先写死，执行前落盘；完全划分）

主端点 forage errors。令 E_coarse / E_fine 为两臂 forage errors（每带），cov 为 coverage。

- **V1「细化有效」**：E_fine < E_coarse × 0.8（forage errors 降≥20%）**且** cov_fine ≥ cov_coarse × 0.8（coverage 不塌）⇒ 细化 bin 对症有效。
- **V2「细化无效」**：E_fine ≥ E_coarse × 0.95（errors 几乎不降）⇒ 细化 bin 不足以解决（可能 width 上限仍约束，或资源剩余非唯一决定因素）。
- **V3「塌缩」**：E_fine < E_coarse × 0.8 但 cov_fine < cov_coarse × 0.8 ⇒ 降 errors 靠塌缩（同相位局部化失败模式），非有效。
- **V4「中间」**：0.8 ≤ E_fine/E_coarse < 0.95 ⇒ 如实记降幅，不声称有效/无效。
- **V5「地板/装置失败」**：fine 谓词注入失败 / 重放 errors 与 stage6 偏差>10% ⇒ 不出结论。

**完全划分**：按 E_fine/E_coarse + coverage 落 V1–V4，装置失败 V5。
**跨带规则**：两带同 verdict ⇒ 确立；不同 ⇒ 带依赖方向性（硬规则 3）。
**装置自检**：coarse 臂重放 forage errors 须 ≈ stage6 报告（2164，偏差≤10%），否则重放装置有问题落 V5。

## 4. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：E_coarse forage ~2164（stage6），V1 阈降 20%（~430 errors），n=40 val 命/带足够分辨。
- **地板效应**：V5（注入失败/重放偏差）硬门 + coarse 自检。
- **先验与真值距离**：细化谓词是确定性 cut 点（5/15/30/45/60，非拟合）；score_chain 符号判据；不读世界真值喂代理。

**制度补丁六条**：
1. **确认分支可达**：V1（降 errors 不塌）/V2（无效）/V3（塌缩）均可达。✓
2. **分母非零**：E_coarse>0（过拟合存在）。✓
3. **变异集无恒保守扰动**：coarse vs fine 真实词汇粒度差异。✓
4. **口径无自加约束**：errors 用 score_chain 同口径。✓
5. **oracle 天花板先核被支配**：无 oracle 判据，不适用。✓
6. **headline 不超证据**：细化有效 ≠ 过拟合完全解决；本装置内（两带日志）；width 上限交互须另测。✓

## 5. 边界

- **不改 src/**（REGISTRY 运行时注入，ChainLearner 自定义 vocabulary）、不改基线、不改默认值。
- **不改** docs/1095/1233 原文（硬规则 4）。
- **零新世界**：复用 Stage6/6b 两带日志（已消耗带 2204700/2204900）。
- **width 上限不变**（max_width=2.5 默认）：本轮只改词汇粒度，隔离变量；若有效但 width 仍约束，后续另测 max_width。
- 资源：内存 9.57GB（workers=4）、affinity=0xFFFF、BelowNormal；外部进程未碰。