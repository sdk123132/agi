# 203 移植第一步：`l1_loop` → `src/viability_agi/l1`（只改 import）

- 日期：2026-11-07 10:50
- 类型：代码移植（docs/202 第 1 步）
- 脚本：`scripts/_scratch_203_port_l1.py`
- 产物：`results/port_l1_20261107.json`

## 1 做了什么

把 `algo_lab/algorithms/l1_loop/` 的 8 个模块复制到 `src/viability_agi/l1/`，**唯一允许的改动**是把包路径

```
algorithms.l1_loop.   →   viability_agi.l1.
```

脚本用构造式保证这一点：逐行比对，任何**不是**这条替换造成的差异立即 abort（不写盘）。因此"只改了 import"不是一句承诺，而是脚本的不变量。

## 2 结果（`results/port_l1_20261107.json`）

| 文件 | 行数 | 改动行 |
|---|---|---|
| `__init__.py` | 18 | 0 |
| `audit.py` | 37 | 0 |
| `injectors.py` | 114 | 0 |
| `loop.py` | 209 | **4** |
| `snapshot.py` | 286 | 0 |
| `stats_util.py` | 34 | 0 |
| `verifier.py` | 331 | **2** |
| `versions.py` | 80 | **1** |
| 合计 | **1,109** | **7** |

导入验证（`sys.path` 加 `src`）：

```
from viability_agi.l1 import loop, verifier, snapshot, injectors, stats_util, versions, audit
→ import OK；loop.run_life / loop.run_verification 存在；verifier.K_DEFAULT = 5
```

依赖检查：`l1_loop` 对主树的依赖只有 `viability_agi.{environment, perturbations, event_log}`，三者主树均有。

## 3 覆盖了什么、没覆盖什么

覆盖：8 个模块的搬运、import 改写的不变量、可导入性。

没覆盖：
- **uv5 四模块未搬**（docs/202 第 2 步，下一轮）；
- **973k 保真门未跑**——这是真正的移植验收，没跑之前只能说"搬过来了"，不能说"行为一致"；
- 运行期耦合（种子、缓存、路径）未验证。

## 4 这不能证明什么

- **不能证明移植成功**。位等价没跑，现在只是"能 import"。
- **不能证明主树行为未变**。新增包默认不被任何现有 agent 引用，但这条也要靠门禁的"产物无漂移"来背书，不是靠我声明。
- **不是登记**。docs/198 仍是草案。
- **不给"可以开跑"任何许可**——保真门未过之前，uv5 复现不具备执行条件。
