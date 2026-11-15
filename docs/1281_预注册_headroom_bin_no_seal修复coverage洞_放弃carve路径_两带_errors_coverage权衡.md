# docs/1281 — 预注册：headroom bin + no_seal 修复 coverage 洞（放弃 carve 路径，两带，errors/coverage 权衡）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 22:4x）
- 线：chain（因果认证线）
- 上游：docs/1271（headroom bin errors 降 94% 但 coverage 塌）、docs/1278（coverage 洞 100% seal carve）、docs/1255（seal 修复三静态 guard 否证，no_seal 恢复 coverage 但 errors 带依赖）
- 性质：scripts 层实验（NoSealChain subclass + headroom 词汇，src/ 未改），零新带（复用 Stage6/6b）。
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01。

## 1. 科学问题

1278 证 headroom coverage 洞 100% seal carve；1255 证三静态 guard 修 seal 均否证，no_seal（放弃 carve）恢复 coverage 但 errors 带依赖（fine 粮余 no_seal errors 升）。**但 headroom bin 已降 errors 94%**——若 headroom bin + no_seal 恢复 coverage 后 errors 仍低（headroom 谓词本身足够精确，不依赖 carve 保 accuracy），则「放弃 carve」是 headroom coverage 洞的可行修复。本轮测此路径。

## 2. 装置（复用 1271 headroom + 1255 NoSealChain）

- 复用 headroom_bin_experiment（HEAD_VOCAB 注入油不低于 90/95/99）+ seal_repair_experiment（NoSealChain/_copy_as）。
- 两带：stage6（2204700）/ stage6b（2204900），fit 60 / val 40。
- **三臂**：
  - **headroom_seal**：headroom 词汇 + 标准 seal（1271 基线，errors 降 94% 但 coverage 塌）。
  - **headroom_noseal**（修复臂）：headroom 词汇 + NoSealChain（seal→[]，放弃 carve）。
  - **full_noseal**（对照）：full 词汇 + NoSealChain（1255 对照，无 headroom 的 no_seal）。
- 端点：forage_errors / forage_coverage / width / n_claims。

## 3. 判词树（冻结，主判据 headroom_noseal vs headroom_seal，两带）

- **R1_noseal_repairs**：headroom_noseal cov_ratio（vs headroom_seal）≥ 1.2（coverage 显著恢复）且 err_ratio ≤ 1.5（errors 不大幅回升，仍远低于 full baseline）⇒ 放弃 carve 修复成立（headroom 谓词足够精确）。两带一致 ⇒ 可采纳评估。
- **R2_coverage_up_errors_up**：cov_ratio ≥ 1.2 但 err_ratio > 1.5 ⇒ coverage 恢复但 errors 大幅回升（carve 仍必要）。
- **R3_noseal_no_coverage_gain**：cov_ratio < 1.2 ⇒ no_seal 未显著恢复 coverage（headroom 洞非纯 carve）。
- **R4_mixed**：两带不一致 ⇒ 带依赖。
- **R5_device_drift**：headroom_seal forage_err 偏离 1271 >10% ⇒ 装置漂移。

**对照 full_noseal**：若 headroom_noseal errors 远低于 full_noseal，证 headroom 谓词使 no_seal 可行（无 headroom 时 no_seal errors 高）。

## 4. 可行性三件套

1. **效应量与分辨率**：1271 headroom_seal stage6 cov 2352/err 117；no_seal 预期 cov 恢复至 ~3364（full baseline cov）。分辨率=逐转移。
2. **地板效应**：headroom_seal cov>0；若 no_seal cov 不增则 R3。
3. **先验与真值距离**：1255 fine 粮余 no_seal errors 升（stage6 457→617）；但 headroom bin errors 基数极低（117），no_seal 即使 errors 翻倍（234）仍远低于 full baseline（2164）⇒ 先验 headroom_noseal 可能 R1（errors 仍低）。核心可证伪点：headroom_noseal err_ratio 是否 ≤1.5。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：R1–R5 非空设。
- ②分母非零：cov_ratio/err_ratio 分母=headroom_seal>0。
- ③无恒保守扰动：no_seal 是机制修复。
- ④口径无自加约束：复用 1271/1255 同口径同日志。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：两带本装置；no_seal 放弃 carve 是权衡（coverage 换 accuracy）；修复 ≠ 采纳。

## 6. 预期产物

- `scripts/headroom_noseal_experiment.py`（headroom + NoSealChain）。
- `results/headroom_noseal_20261114.json`。
- 结果文档 docs/1282。

## 7. 边界

- 不改 src/（NoSealChain subclass）、不改默认值、不改 registered_*、不改 1271/1278/1255 原文。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 15.54GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。