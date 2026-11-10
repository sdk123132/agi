# 688 预注册（轴 A）：复现 v14 的两个条目，并把 `sparse_mid` 判死

- 日期：2026-11-19
- 类型：**预注册**（先写死，再跑；按结果改配置）
- 线：轴 A（RSI 短期停）
- 上游：687（v14：`sparse_8` +0.104 两带、`sparse_short` +0.073 48 块；`sparse_mid` +0.055 跨 0）

## 1 要判什么

1. v14 的两条是不是单带侥幸——各用一条**新带** 24 块复现；
2. `sparse_mid`（0.63 基线，卡在中间）用 **96 块**判一次，把它从"跨 0"里救出来或判死。

## 2 设计（写死）

- **复现部分**：带 `1538200`（24 块，`1538200–1540599`），族 `sparse_8`、`sparse_short`，各 2 臂（基线 `cells`｜候选 `nearest:0.2+h1.5`）。
- **判死部分**：带 `1545000`（96 块，`1545000–1554599`），族 `sparse_mid`，2 臂（基线 `nearest:0.1`｜候选同上）。
- 并发 6；合计 2,304 命，约 20 秒。

## 3 判据（写死）

每族 `Δ = 存活(候选) − 存活(基线)`，块级配对；**过门** = 区间下界 > 0 且 `Δ ≥ MDE`（24 块用 t=2.069；96 块用 t=1.985）。

## 4 按结果改配置（写死）

- 两个复现都过 → `policy_axisA_v15`：两条目 `combo_status` 改 `confirmed`，其余不变；
- 某个复现不过 → v15 删该族的 `pick_margin`/`frontier_horizon_mult`（回到 v13 行为），并在 `combo_evidence` 写"复现失败"；
- `sparse_mid` 过门 → v15 加上它（status `provisional`）；不过 → 文档记"96 块仍不过，判死"，配置不动。

## 5 这不能证明什么

- 复现各一条带；`sparse_8` 变成三带、`sparse_short` 两带，仍不算多族稳健。
- 96 块下 `sparse_mid` 的 MDE 约 0.03，若仍跨 0 才叫判死。
- 机制仍未识别。
- `sense_long` 不在本轮（已封板）。

## 6 资源与续跑

- 命令：`.venv\Scripts\python.exe scripts/axisA_replicate_v14.py`
- 产物：`results/axisA_replicate_v14_20261119.json`（含逐命 `seed_rows`）
