# 254 selector 依赖闭包移植进 src + 冒烟保真 8/8

- 日期：2026-11-07 21:50
- 类型：**移植记录（docs/253 执行前置的第一步）**
- 产物：`results/al48sel_port_smoke_20261107.json`
- 脚本：`scripts/_scratch_254_stage_al48.py`、`scripts/_scratch_254_smoke_al48.py`

## 1 依赖闭包（比预想大）

selector 不是单文件臂，实际闭包 5 个文件：

| 文件 | 角色 | md5（源） |
|---|---|---|
| `al48_agent.py` | selector 臂 + run_job | — |
| `harness_al32.py` | AL32 harness（配对、族调度） | `45a582cd…` |
| `al32_agent.py` | RLS / CUSUM 真实现 | `33ae8c6b…` |
| `al42_agent.py` | AL42 复用 | `f5f6f1b6…` |
| `cur_08f2e172_raw.py` | **pinned 引擎副本** | `08f2e172…`（校验通过） |

已按 v011 的做法字节拷贝到 `src/viability_agi/al48sel/`，**只改两处路径常量**：

- `al32_agent.py` 的 `PIN_PATH` → 指向包内 `cur_pinned.py`；
- `al48_agent.py` 的 `AL32_DIR` / `AL42_DIR` → `HERE`。

其余字节不变；pinned 副本 md5 `08f2e1727093ba2790bfcf1cc0322dbd` 与 AL32 要求一致。

## 2 冒烟保真

4 个 (族, 带, 种子) × 2 臂（`selector` / `rls_nocap`）= **8/8 逐字段恒等**（lab 模块 vs 移植包）。

覆盖的族：`F1`（动态，911200）、`S14`（静态误报族，911400）——正是 AL48 判据 D1/D3 的两个关键族。

## 3 没做完的（写清，不假装）

- **560 命全量保真未跑**（docs/253 §4.2 要求 ≥560 命）；
- **S1/S2/S3 判决未跑**（要等全量保真）；
- 冒烟只 8 命，**不能替代**全量保真：8 命通过 ≠ 560 命通过。

**续跑命令**：

```
.\.venv\Scripts\python.exe scripts\_scratch_254_parity_full.py   # 待写：7族×80种子×2臂，两带
.\.venv\Scripts\python.exe scripts\selector_replication.py       # 待写：S1/S2/S3 判决
```

## 4 这不能证明什么

- 不能证明 selector 在主线带上复现：8 命只是"移植没搬坏"。
- 不能证明 S1 的位级恒等：这要在 560 命上测。
- 不改 AL48 的任何数字；本轮 0 局判决级实验（8 命属冒烟）。
