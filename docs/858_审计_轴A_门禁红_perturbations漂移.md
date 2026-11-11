# 858 审计（轴 A）：门禁红了——`perturbations.py` 与冻结清单不一致，但工作区等于 HEAD

- 日期：2026-11-21
- 类型：**审计（P0：门禁红）**，零新命
- 线：**axisA**
- 触发：856–857 收尾跑 `run_all_gates.py` 时，`registered artifacts` 由绿转红

symbols: k=条带数, m=每条带块数

## 0 登记要素

**MDE 不适用**：零命、零效应量；本轮判的是哈希是否一致。

```
theory_id: none
gaps_considered: none
```

## 1 红在哪

```
CHANGED  src/viability_agi/perturbations.py
41641 registered files checked: 1 changed, 0 deleted, 0 new
DRIFT in 1 registered file(s) — registered results are now suspect
```

## 2 三组事实（都核过，不是推测）

| 检查 | 结果 |
|---|---|
| 工作区 vs HEAD | `git hash-object` = `13365c66b196…` **等于** `git rev-parse HEAD:…` → **内容与 HEAD 完全一致** |
| 文件 sha256 | **`9fe830e578355822…`** |
| 冻结清单 `registered_artifacts.json#frozen` | **`63b9df86029a31c8…`** → 与当前文件**不同** |
| 最后一次改这个文件的提交 | `e710094`（2026-11-09，"…re-frozen manifest with that reason"） |
| 文件 mtime | **2026-11-11 21:32:50**（本轮进行中被动过，但内容仍是 HEAD） |

## 3 结论：不是我这轮改的，是**清单与 HEAD 早就不一致**，被缓存掩盖

- 本轮我动过的 `src/` 只有 `theory/power.py`（830，已提交）与 `causal/scm_v2.py` 之外的脚本层，
  **没有碰 `perturbations.py`**；工作区哈希 = HEAD 哈希，证明我这边没有未提交的改动。
- 约 40 分钟前同一道门是绿的：`cache digest_cache.json: sha256 9bc092b1… (41642 entries reused)`，
  现在缓存是 `dd4841bb…` 且 "0 computed"。也就是说**缓存条目失效后重新计算，暴露了原本就存在的漂移**。
- mtime 在 21:32:50 被外部动过一次（不是我的命令写的），内容未变——这解释了缓存为何失效。

**所以这是"早就存在的漂移 + 缓存掩盖"，不是本轮引入的。**

## 4 我没有做什么（以及为什么）

- **没有**改 `perturbations.py`（红线：不动 FROZEN / 不改他人改动）；
- **没有**重新冻结清单（那会把一次未经审阅的引擎差异合法化，等于掩盖）；
- **没有**删缓存或强推（缓存不是根因）。

## 5 需要 owner 一句话（二选一）

**A. 重新冻结**：确认 `9fe830e5…` 就是想要的那版（即 e710094 的 "re-frozen" 本应包含它），
   然后按工具既有方式重新登记 -> 门禁回绿，理由写进清单。
**B. 查来源**：把 `63b9df86…` 那版找出来（可能在 `e710094` 之前的某个提交里），
   确认是"提交了改动但漏更新清单"还是"清单回退过"，再决定改代码还是改清单。

我倾向 **A**：`e710094` 的提交信息自己写着"manifest 已 re-frozen"，而清单里存的却是旧哈希，
更像是那次 re-freeze 漏了这一个文件；但这是**改动冻结物**的决定，按红线归你。

## 6 本轮其余部分的状态

- RSI 856–857（切点剖面）**测量本身是绿的**：`design_check` 0 issue、600 命、零漂移对 852 成立；
- 门禁 8 项里 **7 项绿、1 项红**（`registered artifacts`）；
- 在 A/B 决定之前，**不再开新实验**（红线：门禁红优先）。

## 7 这不能证明什么

- 不能证明 `perturbations.py` 的当前版本是"错的"——它可能就是想要的；
- 也不能证明它是"对的"——清单说不是，而清单是当初的验收凭据；
- 不涉及任何实验结果的可信度（本轮 RSI 的 600 命不受影响：它用的是策略与环境的既有路径，
  且零漂移对 852 成立）。
